"""Version 1.6 : mot de passe principal, clé de secours, chiffrement au repos (base, fichiers, caches,
sauvegardes), verrouillage dans la fenêtre, migration sûre des données existantes. Tout se passe dans un
dossier de test."""

import io
import os
import sqlite3
import sys
import time
import zipfile
from pathlib import Path

import pymupdf
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QThreadPool  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from conftest import creer_achat  # noqa: E402
from test_interface import appli, attendre  # noqa: E402, F401 - fixtures partagées

from inventaire import achats, chemins, echanges, migration_securite, securite  # noqa: E402
from inventaire.base import Base, sauvegarde_auto, verifier_sauvegarde  # noqa: E402
from inventaire.factures import lecture  # noqa: E402

MDP = "Mon vélo bleu dort au garage"
SECRET_SHIP24 = "cle-ship24-tres-secrete-123"
WEBHOOK = "https://discord.com/api/webhooks/42/jeton-tres-secret"


@pytest.fixture(autouse=True)
def argon_rapide(monkeypatch):
    """Paramètres Argon2id allégés (les vrais : 128 Mo, voir test_argon2id_reel)."""
    monkeypatch.setattr(securite, "ARGON2", {"iterations": 1, "lanes": 1, "memory_cost": 8192})
    yield
    securite.verrouiller()


def pdf(chemin: Path, texte: str = "Facture Boulanger total 424,00") -> Path:
    document = pymupdf.open()
    document.new_page().insert_text((50, 60), texte, fontsize=14)
    document.save(str(chemin))
    document.close()
    return chemin


def donnees_en_clair(dossier: Path, tmp_path: Path) -> tuple[int, str]:
    """Une installation d'avant la 1.6 : base en clair, une facture et une photo en clair."""
    db = Base(chemins.chemin_base())
    ident = creer_achat(db, "Perceuse Bosch secrète", 129.99)
    db.definir_param("cle_ship24", SECRET_SHIP24)
    db.definir_param("webhook_discord", WEBHOOK)
    rel = achats.copier_fichier(pdf(tmp_path / "facture.pdf"), "factures", "2024")
    db.inserer("photos", {"achat_id": ident, "fichier": achats.copier_fichier(pdf(tmp_path / "photo.pdf"),
                                                                            "photos", "p")})
    db.fermer()
    return ident, rel


@pytest.fixture
def coffre_actif(dossier, tmp_path):
    """Données existantes migrées, appli déverrouillée : (base ouverte chiffrée, id de l'achat, facture)."""
    ident, rel = donnees_en_clair(dossier, tmp_path)
    config, cle, secours = securite.preparer(MDP)
    securite.ecrire_config(dossier, config)
    migration_securite.migrer(dossier, securite.Coffre(cle))
    c = securite.deverrouiller(dossier, MDP)
    securite.activer(c)
    db = Base(chemins.chemin_base(), coffre=c)
    db.secours = secours
    yield db, ident, rel
    db.fermer()
    securite.verrouiller()


# --- Mot de passe, clé de secours -------------------------------------------------------

def test_creation_du_mot_de_passe_rien_de_secret_sur_le_disque(dossier):
    config, cle, secours = securite.preparer(MDP)
    securite.ecrire_config(dossier, config)
    brut = securite.chemin_config(dossier).read_bytes()
    assert MDP.encode() not in brut and secours.encode() not in brut
    assert cle not in brut and securite._b64(cle).encode() not in brut
    assert securite.deverrouiller(dossier, MDP).cle_brute() == cle
    assert len(secours.replace("-", "")) == 28 and secours.count("-") == 6


def test_argon2id_reel_et_cle_seulement_en_memoire(dossier, monkeypatch):
    monkeypatch.setattr(securite, "ARGON2", {"iterations": 3, "lanes": 4, "memory_cost": 131072})
    config, _, _ = securite.preparer(MDP)
    assert config["parametres"]["kdf"] == "argon2id" and config["parametres"]["memory_cost"] == 131072
    securite.ecrire_config(dossier, config)
    c = securite.deverrouiller(dossier, MDP)
    c.oublier()
    with pytest.raises(securite.Verrouille):
        c.sous_cle("base")


def test_mauvais_mot_de_passe_delai_croissant(dossier):
    config, _, _ = securite.preparer(MDP)
    securite.ecrire_config(dossier, config)
    for _ in range(2):
        with pytest.raises(securite.MotDePasseIncorrect) as exc:
            securite.deverrouiller(dossier, "pas le bon mot de passe")
        assert exc.value.attente == 0
    with pytest.raises(securite.MotDePasseIncorrect) as exc:
        securite.deverrouiller(dossier, "pas le bon mot de passe")
    assert exc.value.attente >= 1                      # 3e erreur : il faut attendre
    with pytest.raises(securite.TropDEssais):
        securite.deverrouiller(dossier, MDP)           # même le bon est refusé pendant l'attente
    # Les délais grandissent avec les erreurs, sans dépasser 5 minutes.
    assert [securite.attente_restante({"echecs": n, "dernier_echec": 1000}, 1000) for n in (3, 4, 5, 20)] == \
        [2, 4, 8, 300]
    reglages = securite.lire_config(dossier)
    reglages["dernier_echec"] = time.time() - 600
    securite.ecrire_config(dossier, reglages)
    securite.deverrouiller(dossier, MDP)
    assert securite.lire_config(dossier)["echecs"] == 0


def test_cle_de_secours_redonne_acces_et_change_le_mot_de_passe(dossier):
    config, cle, secours = securite.preparer(MDP)
    securite.ecrire_config(dossier, config)
    saisie = secours.lower().replace("-", " ")          # tirets et majuscules sans importance
    c = securite.deverrouiller_secours(dossier, saisie)
    assert c.cle_brute() == cle
    securite.changer_mot_de_passe(dossier, c, "Nouveau mot de passe 2025")
    with pytest.raises(securite.MotDePasseIncorrect):
        securite.deverrouiller(dossier, MDP)
    assert securite.deverrouiller(dossier, "Nouveau mot de passe 2025").cle_brute() == cle
    with pytest.raises(securite.MotDePasseIncorrect):
        securite.deverrouiller_secours(dossier, "AAAA-BBBB-CCCC-DDDD-EEEE-FFFF-GGGG")


def test_changement_de_mot_de_passe_sans_perte_de_donnees(coffre_actif, dossier):
    db, ident, _ = coffre_actif
    securite.changer_mot_de_passe(dossier, securite.coffre(), "Autre phrase de passe !")
    db.fermer()
    with pytest.raises(securite.MotDePasseIncorrect):
        securite.deverrouiller(dossier, MDP)
    c = securite.deverrouiller(dossier, "Autre phrase de passe !")
    db.ouvrir(c)
    assert db.lire("achats", ident)["nom"] == "Perceuse Bosch secrète"
    assert securite.deverrouiller_secours(dossier, db.secours).cle_brute() == c.cle_brute()   # secours toujours bon


def test_solidite_et_longueur_minimum():
    assert securite.solidite("court")[0] == 0
    assert securite.solidite("aaaaaaaaaaaa")[0] == 1
    assert securite.solidite("Mon vélo bleu dort au garage !")[0] >= 3


# --- Migration ------------------------------------------------------------------------------

def test_migration_chiffre_tout_verifie_et_garde_une_copie(dossier, tmp_path):
    ident, rel = donnees_en_clair(dossier, tmp_path)
    original = (dossier / rel).read_bytes()
    config, cle, _ = securite.preparer(MDP)
    securite.ecrire_config(dossier, config)
    rapport = migration_securite.migrer(dossier, securite.Coffre(cle))
    assert rapport.base and rapport.fichiers == 2 and rapport.copie.is_dir()
    assert securite.est_chiffre(chemins.chemin_base()) and securite.est_chiffre(dossier / rel)
    assert migration_securite.a_chiffrer(dossier) == (False, [])
    # La copie de sécurité est en clair et identique à l'original.
    assert (rapport.copie / rel).read_bytes() == original
    # Tout se relit à l'identique avec la clé.
    c = securite.deverrouiller(dossier, MDP)
    securite.activer(c)
    assert securite.lire_octets(dossier / rel) == original
    db = Base(chemins.chemin_base(), coffre=c)
    assert db.lire("achats", ident)["nom"] == "Perceuse Bosch secrète"
    db.fermer()
    # Les copies en clair sont listées (pas supprimées sans accord).
    copies = [p for p, _, _ in migration_securite.anciennes_copies(dossier)]
    assert rapport.copie in copies
    assert migration_securite.supprimer(copies) == len(copies)
    assert not rapport.copie.exists()


def test_migration_ratee_ne_change_rien(dossier, tmp_path, monkeypatch):
    _, rel = donnees_en_clair(dossier, tmp_path)
    avant = {p: p.read_bytes() for p in dossier.rglob("*") if p.is_file()}
    config, cle, _ = securite.preparer(MDP)
    reel = securite.Chiffreur.dechiffrer
    # La relecture d'un fichier donne autre chose : la vérification doit l'attraper.
    monkeypatch.setattr(securite.Chiffreur, "dechiffrer",
                        lambda self, d, contexte=securite.MAGIC: reel(self, d, contexte) + b"!")
    with pytest.raises(migration_securite.MigrationEchouee):
        migration_securite.migrer(dossier, securite.Coffre(cle))
    apres = {p: p.read_bytes() for p in dossier.rglob("*") if p.is_file()}
    assert apres == avant                                # rien n'a bougé, pas de copie laissée
    assert not list(dossier.glob("copie_avant_chiffrement_*")) and not (dossier / "chiffrement_en_cours").exists()


def test_ecran_de_creation_puis_chiffrement(appli, dossier, tmp_path):  # noqa: F811
    from inventaire.ui.verrou import EcranCreation
    donnees_en_clair(dossier, tmp_path)
    ecran = EcranCreation(dossier)
    recu = []
    ecran.pret.connect(lambda c, r: recu.append((c, r)))
    ecran.nouveau.mdp.setText("court")
    ecran.nouveau.confirmation.setText("court")
    ecran._etape_cle()
    assert ecran.currentIndex() == 0 and "10 caractères" in ecran.erreur1.text()
    ecran.nouveau.mdp.setText(MDP)
    ecran.nouveau.confirmation.setText(MDP + "x")
    ecran._etape_cle()
    assert ecran.currentIndex() == 0 and "identiques" in ecran.erreur1.text()
    ecran.nouveau.confirmation.setText(MDP)
    ecran._etape_cle()
    assert ecran.currentIndex() == 1 and ecran.cle_secours.cle.text().count("-") == 6
    assert not ecran.b_terminer.isEnabled()            # « J'ai noté ma clé » obligatoire
    ecran.cle_secours.case.setChecked(True)
    assert ecran.b_terminer.isEnabled()
    ecran._terminer()
    assert recu and securite.configure(dossier) and securite.est_chiffre(chemins.chemin_base())
    ecran.deleteLater()


# --- Fichiers, caches, journaux -----------------------------------------------------------

def test_fichiers_chiffres_lus_en_memoire(coffre_actif, dossier, tmp_path):
    db, _, rel = coffre_actif
    nouveau = achats.copier_fichier(pdf(tmp_path / "f2.pdf", "Darty total 59,90"), "factures", "x")
    assert securite.est_chiffre(dossier / nouveau)
    assert b"Darty" not in (dossier / nouveau).read_bytes()
    lu = lecture.lire_fichier(dossier / nouveau)          # PDF chiffré lu directement en mémoire
    assert "Darty" in lu.texte
    assert lecture.apercu_png(dossier / rel)
    from inventaire.factures.enregistrement import empreinte
    assert empreinte(dossier / nouveau) == empreinte(tmp_path / "f2.pdf")   # doublons toujours détectés


def test_copie_temporaire_supprimee_au_verrouillage(coffre_actif, dossier):
    _, _, rel = coffre_actif
    clair = securite.fichier_clair(dossier / rel)
    assert clair.is_file() and clair.read_bytes().startswith(b"%PDF")
    assert clair.parent.name.startswith(securite.PREFIXE_TEMPORAIRE)
    securite.verrouiller()
    assert not clair.exists() and not clair.parent.exists()
    with pytest.raises(securite.Verrouille):
        securite.lire_octets(dossier / rel)


def test_secrets_absents_en_clair_de_la_base_et_des_journaux(coffre_actif, dossier, monkeypatch):
    db, _, _ = coffre_actif
    db.sauver()
    brut = chemins.chemin_base().read_bytes()
    for secret in (SECRET_SHIP24, WEBHOOK, "Perceuse Bosch"):
        assert secret.encode() not in brut
    assert db.param("cle_ship24") == SECRET_SHIP24          # lisible une fois déverrouillé
    # Sauvegarde automatique : copie chiffrée, vérifiée.
    sauvegarde = sauvegarde_auto(chemins.chemin_base(), dossier / "sauvegardes")
    assert SECRET_SHIP24.encode() not in sauvegarde.read_bytes()
    assert verifier_sauvegarde(sauvegarde, securite.coffre())
    # Journal des erreurs : ni le message de l'erreur ni les valeurs.
    from inventaire import lancement
    monkeypatch.setattr("inventaire.ui.hote.message", lambda *a, **k: None)
    try:
        raise ValueError(f"échec avec {SECRET_SHIP24} pour « Perceuse Bosch »")
    except ValueError:
        lancement._erreur_imprevue(*sys.exc_info())
    journal = (chemins.dossier_base() / "journal.log").read_text(encoding="utf-8")
    assert "ValueError" in journal and SECRET_SHIP24 not in journal and "Perceuse" not in journal
    # Cache et journal de l'IA locale : contenus chiffrés.
    from inventaire.ia import client
    assert client._proteger("texte de facture Perceuse").startswith(securite.PREFIXE_TEXTE)
    assert client._lire_protege(client._proteger("abc")) == "abc"


# --- Sauvegardes et exports -----------------------------------------------------------------

def test_sauvegarde_chiffree_et_restauration(coffre_actif, dossier, tmp_path):
    db, ident, rel = coffre_actif
    original = securite.lire_octets(dossier / rel)
    zip_ = tmp_path / "sauvegarde.zip"
    echanges.sauvegarde_zip(zip_, db)
    brut = zip_.read_bytes()
    assert echanges.est_sauvegarde_chiffree(zip_) and b"Perceuse" not in brut and b"factures/" not in brut
    echanges.verifier_zip(zip_, coffre_=securite.coffre())          # contrôle d'intégrité après sauvegarde
    with pytest.raises(echanges.SecretRequis):
        echanges.verifier_zip(zip_)
    with pytest.raises(securite.MotDePasseIncorrect):
        echanges.verifier_zip(zip_, "pas le bon")
    echanges.verifier_zip(zip_, db.secours)                          # la clé de secours marche aussi
    # Une sauvegarde modifiée est refusée.
    abime = tmp_path / "abime.zip"
    abime.write_bytes(brut[:-40] + bytes(40))
    with pytest.raises(echanges.SauvegardeInvalide):
        echanges.verifier_zip(abime, MDP)
    # Les données changent, puis le mot de passe ; la restauration demande l'ANCIEN mot de passe de la sauvegarde.
    db.modifier("achats", ident, {"nom": "Modifié après la sauvegarde"})
    securite.changer_mot_de_passe(dossier, securite.coffre(), "Mot de passe de maintenant")
    db.fermer()
    ancien = echanges.restaurer_zip(zip_, MDP)
    assert ancien.is_dir()
    assert securite.est_chiffre(chemins.chemin_base()) and securite.est_chiffre(dossier / rel)
    assert securite.lire_octets(dossier / rel) == original
    c = securite.deverrouiller(dossier, "Mot de passe de maintenant")   # le mot de passe actuel ouvre tout
    db.ouvrir(c)
    assert db.lire("achats", ident)["nom"] == "Perceuse Bosch secrète"


def test_ancienne_sauvegarde_zip_en_clair_toujours_restaurable(dossier, tmp_path):
    db = Base(chemins.chemin_base())
    creer_achat(db, "Ancien achat")
    db.fermer()
    zip_ = tmp_path / "ancienne.zip"
    echanges.sauvegarde_zip(zip_)                                     # sans sécurité : ZIP ordinaire
    assert zipfile.is_zipfile(zip_)
    config, cle, _ = securite.preparer(MDP)
    securite.ecrire_config(dossier, config)
    migration_securite.migrer(dossier, securite.Coffre(cle))
    securite.activer(securite.Coffre(cle))
    echanges.restaurer_zip(zip_)
    assert securite.est_chiffre(chemins.chemin_base())                # rechiffrée à la restauration
    db = Base(chemins.chemin_base(), coffre=securite.coffre())
    assert db.valeur("SELECT nom FROM achats") == "Ancien achat"
    db.fermer()


def test_exports_proteges_par_mot_de_passe(coffre_actif, tmp_path):
    import msoffcrypto
    import openpyxl
    import pyzipper
    db, _, _ = coffre_actif
    annee = int(db.valeur("SELECT substr(date_achat, 1, 4) FROM achats"))
    echanges.exporter_csv(db, annee, tmp_path / "e.zip", "Export protégé 2024")
    assert b"Perceuse" not in (tmp_path / "e.zip").read_bytes()
    with pyzipper.AESZipFile(tmp_path / "e.zip") as z:
        z.setpassword("Export protégé 2024".encode())
        assert "Perceuse" in z.read(z.namelist()[0]).decode("utf-8-sig")
    echanges.exporter_excel(db, annee, tmp_path / "e.xlsx", "Export protégé 2024")
    fichier = msoffcrypto.OfficeFile(open(tmp_path / "e.xlsx", "rb"))
    assert fichier.is_encrypted()
    fichier.load_key(password="Export protégé 2024")
    clair = io.BytesIO()
    fichier.decrypt(clair)
    assert openpyxl.load_workbook(clair).worksheets[0]["B2"].value == "Perceuse Bosch secrète"
    # Sans mot de passe : comme avant.
    echanges.exporter_csv(db, annee, tmp_path / "e.csv")
    assert "Perceuse" in (tmp_path / "e.csv").read_text(encoding="utf-8-sig")


# --- Verrouillage dans la fenêtre ---------------------------------------------------------

@pytest.fixture
def fenetre_securisee(appli, coffre_actif):  # noqa: F811
    from inventaire.ui.contexte import Contexte
    from inventaire.ui.fenetre import Fenetre
    from inventaire.ui.ia import ServiceIA
    from inventaire.ui.traitement import TraitementFactures
    db, _, _ = coffre_actif
    ctx = Contexte(db)
    ctx.suivi = ctx.calendrier = ctx.estimateur = None          # services retirés (simplification 2026-12)
    ctx.ia, ctx.traitement = ServiceIA(ctx), TraitementFactures(ctx)
    f = Fenetre(ctx)
    f.show()
    yield f, ctx
    QThreadPool.globalInstance().waitForDone(3000)
    f._quitter_vraiment = True
    f.hide()
    for w in QApplication.topLevelWidgets():
        w.hide()


def textes_visibles(widget) -> str:
    """Tout le texte réellement visible : étiquettes, champs et cases des tableaux."""
    from PySide6.QtWidgets import QLabel, QLineEdit, QTableWidget

    from inventaire.ui.etiquettes import Etiquette
    textes = [w.text() for classe in (QLabel, QLineEdit) for w in widget.findChildren(classe) if w.isVisible()]
    for t in widget.findChildren(QTableWidget):
        if t.isVisible():
            textes += [t.item(r, c).text() for r in range(t.rowCount()) for c in range(t.columnCount())
                       if t.item(r, c) is not None]
    textes += [e.accessibleName() for e in widget.findChildren(Etiquette) if e.isVisible()]
    return " ".join(textes)


def test_verrouillage_automatique_rien_n_est_affiche(appli, fenetre_securisee, dossier):  # noqa: F811
    f, ctx = fenetre_securisee
    f.aller("achats")
    attendre(appli, lambda: False, 0.2)
    assert "Perceuse" in textes_visibles(f)
    ctx.db.definir_param("verrou_minutes", 5)
    f.inactivite.derniere = time.monotonic() - 4 * 60
    f.inactivite.verifier()
    assert not f.verrouillee                               # 4 minutes : pas encore
    f.inactivite.derniere = time.monotonic() - 5 * 60 - 1
    f.inactivite.verifier()
    assert f.verrouillee and securite.coffre() is None
    attendre(appli, lambda: False, 0.2)
    visibles = textes_visibles(f)
    assert "Perceuse" not in visibles and "verrouillée" in visibles
    assert f.coque.currentWidget() is f.ecran_verrou
    # Mauvais mot de passe, puis le bon.
    f.ecran_verrou.mdp.setText("faux mot de passe")
    f.ecran_verrou._essayer()
    assert f.verrouillee and "Incorrect" in f.ecran_verrou.etat.text()
    f.ecran_verrou.mdp.setText(MDP)
    f.ecran_verrou._essayer()
    assert not f.verrouillee and f.coque.currentWidget() is f.contenu
    assert ctx.db.lire("achats", 1)["nom"] == "Perceuse Bosch secrète"


def test_jamais_et_verrouiller_maintenant(appli, fenetre_securisee):  # noqa: F811
    f, ctx = fenetre_securisee
    ctx.db.definir_param("verrou_minutes", 0)                 # « Jamais »
    f.inactivite.derniere = time.monotonic() - 10 * 3600
    f.inactivite.verifier()
    assert not f.verrouillee
    assert f.b_verrouiller.isVisible()
    from inventaire.ui.hote import message
    message("Achat « Perceuse Bosch secrète » enregistré", "ok")
    f.b_verrouiller.click()
    assert f.verrouillee and not f.hote.historique             # messages effacés (ils contenaient des données)
    ctx.notifier("Colis", "Perceuse livrée")                    # verrouillée : aucune notification avec des données
    assert not f.hote.historique


def test_parametres_securite_changer_mot_de_passe(appli, fenetre_securisee, dossier):  # noqa: F811
    f, ctx = fenetre_securisee
    f.aller("parametres")
    carte = f.pages["parametres"].carte_securite
    carte.rafraichir()
    assert "chiffrés" in carte.etat_general.text()
    carte.ancien.setText("pas le bon")
    carte.nouveau.mdp.setText("Nouvelle phrase secrète")
    carte.nouveau.confirmation.setText("Nouvelle phrase secrète")
    carte._changer_mot_de_passe()
    assert "incorrect" in carte.etat_mdp.text()
    carte.ancien.setText(MDP)
    carte.nouveau.mdp.setText("Nouvelle phrase secrète")
    carte.nouveau.confirmation.setText("Nouvelle phrase secrète")
    carte._changer_mot_de_passe()
    assert "changé" in carte.etat_mdp.text()
    assert securite.deverrouiller(dossier, "Nouvelle phrase secrète")
    # Simplification 2026-12 : le bouton qui supprimait les copies en clair n'est plus affiché (rien n'est supprimé).
    assert not carte.bloc_copies.isVisible() and not carte.b_supprimer.isVisible()
