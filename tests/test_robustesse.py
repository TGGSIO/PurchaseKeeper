"""Bugs trouvés en malmenant l'appli (décembre 2026) : chacun a son test pour ne jamais revenir."""

from __future__ import annotations

import os
import sys
import time
import zipfile
from datetime import date
from pathlib import Path

import pytest

from inventaire import achats, base, chemins, echanges, outils, regles, securite
from inventaire.base import Base

from conftest import creer_achat
from test_interface import appli, ctx  # noqa: F401 - fixtures partagées
from test_interface_1_4 import fenetre  # noqa: F401
from test_securite_1_6 import coffre_actif, fenetre_securisee  # noqa: F401

SUR_WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="un fichier ouvert ne bloque son dossier que sous Windows")


# --- écriture sur le disque -------------------------------------------------------------------

def test_ecriture_attend_le_disque_avant_de_remplacer(tmp_path, monkeypatch):
    """Sans fsync, une coupure de courant pouvait laisser une base vide."""
    ordre = []
    vrai_fsync, vrai_replace = os.fsync, os.replace
    monkeypatch.setattr(os, "fsync", lambda f: (ordre.append("disque"), vrai_fsync(f)))
    monkeypatch.setattr(os, "replace", lambda a, b: (ordre.append("remplace"), vrai_replace(a, b)))
    chemins.ecrire_fichier(tmp_path / "f", b"abc")
    assert ordre == ["disque", "remplace"] and (tmp_path / "f").read_bytes() == b"abc"
    assert [f.name for f in tmp_path.iterdir()] == ["f"]


def test_fichier_tenu_un_instant_par_un_autre_programme(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda _: None)
    essais = []

    def action():
        essais.append(1)
        if len(essais) < 4:
            raise PermissionError
        return "fait"
    assert chemins.patienter(action) == "fait"

    def toujours():
        raise PermissionError
    with pytest.raises(PermissionError):
        chemins.patienter(toujours)


def test_echec_d_enregistrement_un_seul_message_puis_nouvel_essai(monkeypatch):
    from PySide6.QtWidgets import QApplication
    from inventaire.ui.contexte import Contexte
    QApplication.instance() or QApplication([])

    class FausseBase:
        ouverte, pleine, sauvees = True, True, 0

        def sauver(self):
            if self.pleine:
                raise OSError(28, "No space left on device")
            self.sauvees += 1
    fausse = FausseBase()
    ctx = Contexte(fausse)
    ctx._ecriture_reguliere.stop()
    messages = []
    monkeypatch.setattr(ctx, "_message", lambda texte, niveau: messages.append(niveau))
    ctx._sauver(), ctx._sauver(), ctx._sauver()
    assert messages == ["urgent"]
    fausse.pleine = False
    ctx._sauver()
    assert fausse.sauvees == 1
    fausse.pleine = True
    ctx._sauver()
    assert len(messages) == 2                                        # une nouvelle panne est signalée à nouveau


def test_image_coupee_en_cours_de_telechargement(tmp_path):
    from PySide6.QtGui import QImage
    from inventaire.factures import lecture
    fichier = tmp_path / "coupee.png"
    image = QImage(600, 400, QImage.Format.Format_RGB32)
    image.fill(0xFF336699)
    image.save(str(fichier))
    fichier.write_bytes(fichier.read_bytes()[:300])
    lu = lecture.lire_fichier(fichier)
    assert lu.texte == "" and lu.avertissement


# --- sauvegarde et restauration ---------------------------------------------------------------

def test_sauvegarde_avec_les_factures_a_verifier(dossier, db, tmp_path):
    (dossier / chemins.ATTENTE).mkdir()
    (dossier / chemins.ATTENTE / "f.pdf").write_bytes(b"en attente")
    zip_ = echanges.sauvegarde_zip(tmp_path / "s.zip", db)
    assert "attente/f.pdf" in zipfile.ZipFile(zip_).namelist()
    db.fermer()
    (dossier / chemins.ATTENTE / "f.pdf").unlink()
    echanges.restaurer_zip(zip_)
    assert (dossier / chemins.ATTENTE / "f.pdf").read_bytes() == b"en attente"


def test_ancienne_sauvegarde_ne_touche_pas_aux_factures_a_verifier(dossier, db, tmp_path):
    zip_ = echanges.sauvegarde_zip(tmp_path / "s.zip", db)
    db.fermer()
    (dossier / chemins.ATTENTE).mkdir()
    (dossier / chemins.ATTENTE / "f.pdf").write_bytes(b"en attente")
    echanges.restaurer_zip(zip_)
    assert (dossier / chemins.ATTENTE / "f.pdf").is_file()


@SUR_WINDOWS
def test_restauration_bloquee_tout_revient_comme_avant(dossier, db, tmp_path, monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda _: None)
    zip_ = echanges.sauvegarde_zip(tmp_path / "s.zip", db)
    creer_achat(db, "Ajouté après la sauvegarde")
    (dossier / "photos" / "p.jpg").write_bytes(b"photo")
    db.fermer()
    with open(dossier / "photos" / "p.jpg", "rb"):                   # la photo est ouverte dans un autre programme
        with pytest.raises(OSError):
            echanges.restaurer_zip(zip_)
    assert (dossier / "photos" / "p.jpg").read_bytes() == b"photo"
    assert not list(dossier.glob("avant_restauration_*"))
    apres = Base(chemins.chemin_base())
    assert apres.valeur("SELECT nom FROM achats") == "Ajouté après la sauvegarde"
    apres.fermer()


def test_quinze_ouvertures_le_meme_jour_gardent_les_jours_d_avant(tmp_path):
    source, dossier = tmp_path / "inventaire.db", tmp_path / "sauvegardes"
    Base(source).fermer()
    dossier.mkdir()
    for jour in range(1, 6):
        (dossier / f"inventaire_2026-01-0{jour}_120000.db").write_bytes(b"x")
    for n in range(20):
        (dossier / f"inventaire_2026-02-01_12{n:02}00.db").write_bytes(b"x")
    base.sauvegarde_auto(source, dossier)
    noms = [f.name for f in sorted(dossier.iterdir())]
    assert [n for n in noms if "2026-01" in n] == [f"inventaire_2026-01-0{j}_120000.db" for j in range(1, 6)]
    assert len(noms) == 5 + 13 + 1                                   # les 14 dernières, plus une par jour d'avant


def test_base_videe_par_une_coupure_jamais_remplacee_par_une_base_neuve(dossier):
    coffre = securite.Coffre(bytes(32))
    Base(chemins.chemin_base(), coffre=coffre).fermer()              # première ouverture : rien d'anormal
    base.sauvegarde_auto(chemins.chemin_base(), dossier / "sauvegardes")
    chemins.chemin_base().write_bytes(b"")
    with pytest.raises(RuntimeError):
        Base(chemins.chemin_base(), coffre=coffre)
    assert chemins.chemin_base().read_bytes() == b""


# --- démarrage ----------------------------------------------------------------------------------

def test_deux_lancements_rapproches_une_seule_appli(dossier):
    from PySide6.QtCore import QCoreApplication
    from inventaire.lancement import InstanceUnique
    QCoreApplication.instance() or QCoreApplication([])
    premiere, seconde = InstanceUnique(), InstanceUnique()
    assert not premiere.deja_lancee()
    assert not seconde.verrou.tryLock(0)                             # la première n'écoute pas encore
    premiere.fermer()
    assert not seconde.deja_lancee()
    seconde.fermer()


def test_disque_des_donnees_debranche(dossier, tmp_path):
    assert chemins.dossier_absent() is None
    ailleurs = tmp_path / "autre disque"
    chemins.definir_dossier_donnees(ailleurs)
    assert chemins.dossier_absent() == ailleurs
    ailleurs.mkdir()
    assert chemins.dossier_absent() is None


@pytest.mark.parametrize("contenu", ["[1]", "3", "null", '{"dossier_donnees": 5}', "", "\x00\x00\x00"])
def test_reglages_abimes(dossier, contenu):
    (chemins.dossier_base() / "config.json").write_text(contenu, encoding="utf-8")
    assert chemins.dossier_donnees() == dossier


def test_horloge_reculee_apres_des_erreurs_de_mot_de_passe():
    config = {"echecs": 5, "dernier_echec": 1_000_000}
    assert securite.attente_restante(config, 1_000_001) == 7
    assert securite.attente_restante(config, 900_000) == 0


# --- valeurs absurdes -------------------------------------------------------------------------

def importer(db, tmp_path, texte: str):
    fichier = tmp_path / "import.csv"
    fichier.write_bytes(texte.encode("utf-8"))
    return echanges.importer_achats(db, fichier)


def test_import_csv_valeurs_absurdes(db, tmp_path):
    rapport = importer(db, tmp_path, "Nom;Date;Garantie;Prix\nA;01/02/2026;-99999;5\nB;01/02/2026;" + "9" * 30 + ";5\n"
                       f"C;01/02/2026;36;{'9' * 400}\nD;01/02/2026;0;5\n")
    assert rapport.importes == 4 and len(rapport.erreurs) == 3
    lignes = {a["nom"]: a for a in achats.lister(db)}
    assert lignes["C"]["garantie_commerciale_mois"] == 36 and lignes["C"]["prix_ttc"] is None
    assert all(achats.garantie(a, date(2026, 3, 1)).active for a in lignes.values())


def test_import_csv_note_sur_plusieurs_lignes(db, tmp_path):
    importer(db, tmp_path, 'Nom;Notes\r\nTélé;"ligne 1\r\nligne 2"\r\nLampe;ok\r\n')
    assert [a["notes"] for a in db.tous("SELECT notes FROM achats ORDER BY id")] == ["ligne 1\nligne 2", "ok"]


def test_excel_nom_qui_ressemble_a_une_formule(db, tmp_path):
    import openpyxl
    creer_achat(db, "=1+1 câble", date_achat="2026-02-03")
    creer_achat(db, "bip\x07", date_achat="2026-02-04")
    echanges.exporter_excel(db, 2026, tmp_path / "e.xlsx")
    cellules = openpyxl.load_workbook(tmp_path / "e.xlsx").worksheets[0]["B"][1:]
    assert [(c.data_type, c.value) for c in cellules] == [("s", "=1+1 câble"), ("s", "bip")]


def test_dates_et_montants_aux_limites():
    assert regles.ajouter_mois(date(2026, 1, 1), -10**6) == date.min
    assert regles.ajouter_mois(date(2026, 1, 1), 10**6) == date.max
    assert "-" not in outils.euro(-0.001) and "−" not in outils.euro(-0.001)
    assert outils.pourcent(-0.2).startswith("+0")
    assert outils.lire_montant("9" * 400) is None and outils.lire_montant("1 234,56 €") == 1234.56


def test_nom_de_fichier_tres_long_garde_son_extension():
    nom = outils.nom_fichier_sur("facture_" + "a" * 200 + ".pdf")
    assert len(nom) == 80 and nom.endswith("a.pdf")
    assert outils.nom_fichier_sur("a" * 200) == "a" * 80


# --- fenêtres ---------------------------------------------------------------------------------

def test_aucune_petite_fenetre_parasite(dossier, tmp_path):
    """Un élément montré avant d'être placé devient une vraie petite fenêtre, qui clignote à l'écran."""
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtWidgets import QApplication
    from inventaire.ui import choix_fichier, dialogues, verrou
    from inventaire.ui.contexte import Contexte
    appli = QApplication.instance() or QApplication([])
    vues = []

    class Espion(QObject):
        def eventFilter(self, objet, evenement):
            if evenement.type() == QEvent.Type.Show and objet.isWidgetType() and objet.isWindow():
                vues.append(type(objet).__name__)
            return False
    espion = Espion()
    db_ = Base(chemins.chemin_base())
    ctx = Contexte(db_)
    ctx._ecriture_reguliere.stop()
    ident = creer_achat(db_, "Lampe")
    appli.installEventFilter(espion)
    try:
        gardes = [dialogues.DialogueAchat(None, ctx), dialogues.DialogueAchat(None, ctx, ident),
                  verrou.EcranCreation(dossier), verrou.EcranVerrou(dossier)]
        for mode in ("ouvrir", "enregistrer", "dossier"):
            gardes.append(choix_fichier.PanneauChoixFichier("Choisir", (".pdf",), mode))
    finally:
        appli.removeEventFilter(espion)
        db_.fermer()
    assert vues == [] and gardes


# --- tout ou rien -----------------------------------------------------------------------------

def _compter(db) -> dict:
    tables = ("achats", "factures", "commandes", "magasins", "colis", "creations_auto", "photos", "factures_attente")
    return {t: db.valeur(f"SELECT COUNT(*) FROM {t}") for t in tables}


def _fichiers(dossier) -> list[str]:
    return sorted(f.relative_to(dossier).as_posix() for f in dossier.rglob("*")
                  if f.is_file() and not f.name.startswith("inventaire.db"))


def _panne(monkeypatch, apres: int = 0) -> None:
    """La copie des fichiers tombe en panne après `apres` copies réussies."""
    vraie, faites = securite.copier, []

    def copier(source, cible):
        if len(faites) >= apres:
            raise OSError(28, "No space left on device")
        faites.append(1)
        vraie(source, cible)
    monkeypatch.setattr(securite, "copier", copier)


def test_import_interrompu_ne_laisse_rien(db, dossier, tmp_path, monkeypatch):
    from inventaire.factures import automatique, decoupage, enregistrement
    from inventaire.simulateurs import factures_exemples as fe
    fichier, joint = tmp_path / "a.txt", tmp_path / "b.txt"
    fichier.write_text("x"), joint.write_text("y")
    documents = decoupage.decouper(fe.AMAZON_TROIS_ARTICLES).documents
    saisie = enregistrement.Saisie(fichier, magasin="Truc", date="2026-01-02", numero_facture="Z1", total=5.0)
    avant, fichiers = _compter(db), _fichiers(dossier)
    _panne(monkeypatch, apres=1)                    # le premier fichier est copié, pas le second
    with pytest.raises(achats.CopieImpossible, match="place sur le disque"):
        automatique.creer_documents(db, fichier, documents, "a.txt", pieces_jointes=[joint])
    assert _compter(db) == avant and _fichiers(dossier) == fichiers
    with pytest.raises(achats.CopieImpossible, match="a.txt"):
        enregistrement.enregistrer(db, saisie)
    assert _compter(db) == avant and _fichiers(dossier) == fichiers
    monkeypatch.undo()
    monkeypatch.setenv(chemins.VAR_DOSSIER_TEST, str(dossier))
    enregistrement.enregistrer(db, saisie)          # la même facture passe ensuite normalement
    assert _compter(db)["achats"] == avant["achats"] + 1


def test_operation_interrompue_remet_les_fichiers_effaces(db, dossier, tmp_path):
    photo = tmp_path / "p.jpg"
    photo.write_bytes(b"image")
    ident = creer_achat(db, "Vélo")
    achats.ajouter_photo(db, ident, photo)
    avant = _fichiers(dossier)
    with pytest.raises(RuntimeError):
        with db.ensemble():
            achats.supprimer(db, ident)
            assert db.lire("achats", ident) is None
            raise RuntimeError
    assert db.lire("achats", ident)["nom"] == "Vélo" and _fichiers(dossier) == avant
    achats.supprimer(db, ident)
    assert db.lire("achats", ident) is None and _fichiers(dossier) == []


def test_suppression_annulable_garde_les_fichiers(db, dossier, tmp_path):
    from inventaire import corbeille
    photo = tmp_path / "p.jpg"
    photo.write_bytes(b"image")
    ident = creer_achat(db, "Vélo")
    achats.ajouter_photo(db, ident, photo)
    avant = _fichiers(dossier)
    corbeille.commencer()
    achats.supprimer(db, ident)
    corbeille.restaurer(corbeille.terminer())
    assert _fichiers(dossier) == avant


def test_operation_en_cours_jamais_ecrite_a_moitie(coffre_actif):  # noqa: F811
    db_ = coffre_actif[0]
    avant = chemins.chemin_base().read_bytes()
    with db_.ensemble():
        creer_achat(db_, "Un")
        db_.sauver()                                 # la minuterie de l'appli peut tomber à ce moment
        assert chemins.chemin_base().read_bytes() == avant
    assert chemins.chemin_base().read_bytes() != avant


def test_fiche_avec_photo_disparue_rien_n_est_enregistre(appli, ctx, dossier, tmp_path):  # noqa: F811
    from inventaire.ui.dialogues import DialogueAchat
    fiche = DialogueAchat(None, ctx)
    fiche.nom.setText("Lampe")
    fiche._photos_en_attente = [tmp_path / "cle_usb_retiree.jpg"]
    with pytest.raises(achats.CopieImpossible, match="fichier introuvable"):
        fiche._enregistrer()
    assert _compter(ctx.db)["achats"] == 0 and fiche.achat_id is None
    fiche._photos_en_attente = []
    fiche._enregistrer()
    assert [a["nom"] for a in achats.lister(ctx.db)] == ["Lampe"]


# --- lectures en cours ------------------------------------------------------------------------

def test_fichier_ajoute_pendant_la_relecture_d_une_capture(appli, ctx, fenetre, tmp_path, monkeypatch):  # noqa: F811
    """Le fichier déposé pendant la relecture d'une capture n'était jamais lu."""
    from inventaire.simulateurs.factures_exemples import CAPTURE_ALIEXPRESS_RESUME
    from test_interface_1_4 import boulanger, fin
    from inventaire.factures import lecture
    from inventaire.ui.pages import factures as page
    capture, resultats = tmp_path / "capture.png", []
    capture.write_bytes(b"png")
    vraie = page.analyser
    monkeypatch.setattr(page, "analyser", lambda c: (c, lecture.Lecture(CAPTURE_ALIEXPRESS_RESUME, "ocr", 1), None, "e1")
                        if c == capture else vraie(c))
    monkeypatch.setattr(lecture, "relire_capture", lambda f, montants=False: (_ for _ in ()).throw(OSError("x")))
    service = ctx.traitement
    autre = [boulanger(tmp_path / "b.pdf")]
    vraie_relecture = service._lire_par_ia

    def pendant(*args):
        if autre:
            service.deposer([autre.pop()])
        vraie_relecture(*args)
    monkeypatch.setattr(service, "_lire_par_ia", pendant)
    monkeypatch.setattr(service, "annoncer", resultats.extend)
    service.deposer([capture])
    assert fin(appli, ctx)
    assert {r["fichier"]: r["statut"] for r in resultats} == {"capture.png": "à vérifier", "b.pdf": "créé"}


def test_verrouillage_pendant_une_lecture(appli, fenetre_securisee, tmp_path, monkeypatch):  # noqa: F811
    """Verrouillée pendant une lecture : la suite attend le mot de passe, aucune facture n'est perdue."""
    from test_interface import attendre
    from test_interface_1_4 import boulanger
    from test_securite_1_6 import MDP
    f, ctx_ = fenetre_securisee
    service, resultats = ctx_.traitement, []
    monkeypatch.setattr(service, "annoncer", resultats.extend)
    avant = len(achats.lister(ctx_.db))
    service.deposer([boulanger(tmp_path / "a.pdf"), boulanger(tmp_path / "b.pdf", numero="BL-2", jour="22/06/2024")])
    f.verrouiller()
    attendre(appli, lambda: False, 2)
    assert resultats == [] and service.en_cours()
    f.ecran_verrou.mdp.setText(MDP)
    f.ecran_verrou._essayer()
    assert attendre(appli, lambda: not service.en_cours(), 30)
    assert [r["statut"] for r in resultats] == ["créé", "créé"] and len(achats.lister(ctx_.db)) == avant + 4


# --- fiches ouvertes pendant qu'autre chose change ----------------------------------------------

def _photo(ctx, dossier, ident) -> None:
    from PySide6.QtGui import QImage
    image = QImage(8, 8, QImage.Format.Format_RGB32)
    image.fill(0)
    image.save(str(dossier / "p.png"))
    achats.ajouter_photo(ctx.db, ident, dossier / "p.png")


def test_fiche_n_ecrase_pas_ce_qui_a_change_ailleurs(appli, ctx, fenetre):  # noqa: F811
    """« Si ça tombe en panne » puis « Ouvrir un dossier SAV » depuis la fiche : l'objet redevenait « en service »."""
    from inventaire import sav
    from inventaire.ui.dialogues import DialogueAchat
    ident = creer_achat(ctx.db, "Télé")
    fiche = DialogueAchat(None, ctx, ident)
    sav.creer(ctx.db, ident, "2026-01-01", "")
    ctx.db.modifier("achats", ident, {"etat": "en panne", "marque": "Sony"})       # SAV, puis l'IA en fond
    fiche.nom.setText("Télé du salon")
    fiche._enregistrer()
    achat = ctx.db.lire("achats", ident)
    assert (achat["nom"], achat["etat"], achat["marque"]) == ("Télé du salon", "en panne", "Sony")


def test_fiche_d_un_achat_supprime_entre_temps(appli, ctx, fenetre):  # noqa: F811
    from inventaire.ui.dialogues import DialogueAchat
    ident = creer_achat(ctx.db, "Télé", prix=300.0)
    fiche = DialogueAchat(None, ctx, ident)
    achats.supprimer(ctx.db, ident)
    fiche.marque.setText("Sony")
    fiche._enregistrer()
    assert [(a["nom"], a["marque"], a["prix_ttc"]) for a in achats.lister(ctx.db)] == [("Télé", "Sony", 300.0)]


def test_annuler_le_retrait_d_une_photo_fiche_fermee(appli, ctx, fenetre, dossier):  # noqa: F811
    from inventaire.ui.dialogues import modifier_achat
    from test_interface import attendre
    from test_interface_1_4 import quand_page, toasts
    from inventaire.ui.dialogues import DialogueAchat
    ident = creer_achat(ctx.db, "Télé")
    _photo(ctx, dossier, ident)

    def retirer(fiche):
        fiche.liste_photos.setCurrentRow(0)
        fiche._retirer_photo()
        fiche.reject()
    minuteur = quand_page(retirer, DialogueAchat)  # noqa: F841
    modifier_achat(fenetre, ctx, ident)
    attendre(appli, lambda: False, 0.5)
    assert achats.photos(ctx.db, ident) == []
    toasts(fenetre)[-1].actions["Annuler"].click()
    assert len(achats.photos(ctx.db, ident)) == 1
    assert "Suppression annulée" in toasts(fenetre)[-1].texte.text()


def test_joints_et_nom_d_une_facture_verifiee(db, dossier, tmp_path):
    """Une facture passée par la file « À vérifier » gardait le nom interne « attente_… »."""
    from inventaire.factures import automatique, enregistrement
    fichier = tmp_path / "boulanger.pdf"
    fichier.write_bytes(b"x")
    from inventaire.factures.lecture import Lecture
    ident = automatique.mettre_en_attente(db, fichier, Lecture("texte", "texte", 1), "e", [])
    range_ = chemins.absolu(db.lire("factures_attente", ident)["fichier"])
    enregistrement.enregistrer(db, enregistrement.Saisie(range_, magasin="M", total=5.0, nom_achat="A",
                                                         un_achat_par_ligne=False))
    facture = db.un("SELECT nom_original, fichier FROM factures")
    assert facture["nom_original"] == "boulanger.pdf" and "attente" not in facture["fichier"]


def test_date_ancienne_gardee(appli, ctx, fenetre):  # noqa: F811
    """Un objet de 1985 : la date tapée était enregistrée, puis affichée comme inconnue."""
    from inventaire.ui.dialogues import DialogueAchat
    ident = creer_achat(ctx.db, "Platine", date_achat="1985-06-01")
    assert outils.en_date("1985-06-01") == date(1985, 6, 1) and outils.date_fr("1985-06-01") == "01/06/1985"
    fiche = DialogueAchat(None, ctx, ident)
    assert fiche.date_achat.valeur() == "1985-06-01"
    assert regles.info_garantie("1985-06-01", None, False).niveau == "rouge"


def test_magasin_et_categorie_sans_tenir_compte_des_majuscules(db, tmp_path):
    fnac = db.id_magasin("Fnac")
    assert db.id_magasin("FNAC") == fnac == db.completer_magasin("fnac", telephone="0102030405")
    categories = len(db.categories())
    importer(db, tmp_path, "Nom;Catégorie;Magasin\nCâble;informatique;fnac\n")
    assert len(db.categories()) == categories and db.valeur("SELECT COUNT(*) FROM magasins") == 1


def test_decoupage_article_nomme_apres_un_refus(appli, ctx, fenetre, tmp_path):  # noqa: F811
    """Valider avec une ligne sans nom la retirait en cachette : le nom tapé ensuite n'était jamais enregistré."""
    from inventaire.factures import decoupage
    from inventaire.factures.lecture import Lecture
    from inventaire.simulateurs import factures_exemples as fe
    from inventaire.ui.decoupage import NOM, PageDecoupage
    fichier = tmp_path / "a.pdf"
    fichier.write_bytes(b"x")
    lu = Lecture(fe.AMAZON_TROIS_ARTICLES, "texte", 1)
    page = PageDecoupage(None, ctx, fichier, lu, decoupage.decouper(lu.texte), "e")
    while page.tableau.rowCount():
        page.tableau.selectRow(0)
        page._retirer()
    page._ajouter()
    page._valider()
    assert page.resultat is None and "Aucun article" in page.message.text()
    page.tableau.item(0, NOM).setText("Ma lampe")
    page._valider_documents = lambda documents: [a.nom for d in documents for a in d.articles]
    assert [a.nom for d in page._documents_choisis() for a in d.articles] == ["Ma lampe"]


# --- choix d'un dossier, déménagement des données, déverrouillage ---------------------------------

def test_choisir_le_dossier_affiche(appli, tmp_path):
    """Un dossier ouvert puis « Dossier parent » : c'est le dossier affiché qui est choisi, pas le précédent."""
    from inventaire.ui.choix_fichier import PanneauChoixFichier
    from test_interface import attendre
    (tmp_path / "un").mkdir()
    (tmp_path / "deux").mkdir()
    panneau = PanneauChoixFichier("t", (), "dossier", depart=tmp_path)
    attendre(appli, lambda: panneau.modele.rowCount(panneau.arbre.rootIndex()) == 2, 5)
    panneau.arbre.setCurrentIndex(panneau.modele.index(str(tmp_path / "un")))
    panneau.aller(tmp_path / "deux")
    panneau._valider()
    assert panneau.choix == [tmp_path / "deux"]


def test_nom_de_sauvegarde_avec_deux_points(appli, tmp_path):
    """« copie 10:30.zip » : Windows en ferait un fichier vide nommé « copie 10 »."""
    from inventaire.ui.choix_fichier import PanneauChoixFichier
    panneau = PanneauChoixFichier("t", (".zip",), "enregistrer", depart=tmp_path, nom_defaut="copie 10:30.zip")
    panneau._valider()
    assert panneau.choix == [tmp_path / "copie 10_30.zip"]


def test_demenagement_interrompu(appli, ctx, fenetre, tmp_path, monkeypatch):  # noqa: F811
    """Disque plein pendant la copie : le nouveau dossier ne doit pas avoir l'air complet au second essai."""
    import shutil
    from inventaire.ui import choix_fichier
    from inventaire.ui.pages import parametres
    cible = tmp_path / "ailleurs"
    cible.mkdir()
    (chemins.dossier_donnees() / "photos").mkdir(exist_ok=True)
    monkeypatch.setattr(choix_fichier, "choisir_dossier", lambda *a: str(cible))
    monkeypatch.setattr(parametres, "confirmer", lambda *a, **k: True)
    monkeypatch.setattr(parametres, "informer", lambda *a, **k: None)

    def plein(*a, **k):
        raise OSError(28, "plus de place")
    monkeypatch.setattr(shutil, "copytree", plein)
    avant = chemins.dossier_donnees()
    page = parametres.PageParametres(ctx)
    page._changer_dossier()
    assert chemins.dossier_donnees() == avant and not (cible / chemins.NOM_BASE).exists()


def test_entree_deux_fois_au_deverrouillage(appli, dossier, monkeypatch):
    """Entrée appuyée deux fois : une seule vérification, pas un « Incorrect » de trop."""
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from inventaire import securite
    from inventaire.ui.verrou import EcranVerrou
    essais, ouverts = [], []
    monkeypatch.setattr(securite, "deverrouiller", lambda d, m: essais.append(m) or "coffre")
    ecran = EcranVerrou(dossier)
    ecran.deverrouille.connect(ouverts.append)
    ecran.show()
    ecran.mdp.setText("un bon mot de passe")
    for _ in range(2):
        appli.postEvent(ecran.mdp, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
    for _ in range(5):
        appli.processEvents()
    ecran.hide()
    assert essais == ["un bon mot de passe"] and len(ouverts) == 1


# --- sauvegardes et sécurité quand le disque va mal ------------------------------------------------

def _abimer(fichier) -> bytes:
    brut = bytearray(fichier.read_bytes())
    brut[-5] ^= 0xFF
    fichier.write_bytes(bytes(brut))
    return bytes(brut)


def test_un_fichier_abime_n_empeche_pas_les_sauvegardes(coffre_actif, dossier, tmp_path):  # noqa: F811
    """Une photo devenue illisible : les sauvegardes échouaient toutes, à la main comme sur l'autre disque."""
    db_, _, rel = coffre_actif
    brut = _abimer(dossier / rel)
    zip_ = echanges.sauvegarde_zip(tmp_path / "s.zip", db_)
    echanges.controler_sauvegarde(zip_, securite.coffre())
    db_.fermer()
    from test_securite_1_6 import MDP
    echanges.restaurer_zip(zip_, MDP)
    assert (dossier / rel).read_bytes() == brut                  # gardé tel quel, jamais rechiffré par-dessus
    assert base.Base(chemins.chemin_base(), coffre=securite.coffre()).valeur("SELECT COUNT(*) FROM achats") == 1


def test_fichier_retire_pendant_la_sauvegarde(coffre_actif, dossier, tmp_path, monkeypatch):  # noqa: F811
    db_, _, rel = coffre_actif
    vrai = securite.lire_octets

    def lire(chemin):
        if Path(chemin) == dossier / rel:
            raise FileNotFoundError(2, "retiré entre-temps")
        return vrai(chemin)
    monkeypatch.setattr(securite, "lire_octets", lire)
    echanges.controler_sauvegarde(echanges.sauvegarde_zip(tmp_path / "s.zip", db_), securite.coffre())


def test_sauvegarde_ratee_garde_la_precedente(db, dossier, tmp_path, monkeypatch):
    cible = tmp_path / "s.zip"
    echanges.sauvegarde_zip(cible, db)
    avant = cible.read_bytes()
    (dossier / "photos" / "a.jpg").write_bytes(b"x")

    def plein(*a, **k):
        raise OSError(28, "plus de place")
    monkeypatch.setattr(zipfile.ZipFile, "write", plein)
    with pytest.raises(OSError):
        echanges.sauvegarde_zip(cible, db)
    assert cible.read_bytes() == avant


def test_bon_mot_de_passe_meme_si_le_disque_est_plein(coffre_actif, dossier, monkeypatch):  # noqa: F811
    from test_securite_1_6 import MDP
    with pytest.raises(securite.MotDePasseIncorrect):
        securite.deverrouiller(dossier, "pas le bon mot")

    def plein(*a, **k):
        raise OSError(28, "plus de place")
    monkeypatch.setattr(securite, "ecrire_config", plein)
    with pytest.raises(securite.MotDePasseIncorrect):
        securite.deverrouiller(dossier, "pas le bon mot")
    assert securite.deverrouiller(dossier, MDP).cle_brute() == securite.coffre().cle_brute()


def test_ouvrir_deux_fois_dans_windows(coffre_actif, dossier):  # noqa: F811
    """Un PDF déjà ouvert dans un autre programme, qui le bloque : on le montre encore, sans erreur."""
    _, _, rel = coffre_actif
    clair = securite.fichier_clair(dossier / rel)
    clair.chmod(0o444)
    try:
        assert securite.fichier_clair(dossier / rel) == clair
    finally:
        clair.chmod(0o666)


def test_cache_de_l_ia_abime_pendant_le_chiffrement(dossier):
    from inventaire import migration_securite
    (dossier / "ia.db").write_bytes(b"pas une base" * 100)
    migration_securite.vider_caches_en_clair(dossier)


def test_occasion_seulement_si_c_est_ecrit():
    from inventaire.ia.enrichissement import _RE_OCCASION
    from inventaire.outils import sans_accents
    oui = ("iPhone 12 reconditionné", "Vélo d'occasion", "Occasion - Très bon état", "PS4 (occasion)", "Livre seconde main")
    non = ("Carte cadeau pour toute occasion", "Robe pour une occasion spéciale", "Bougies occasion spéciale")
    assert all(_RE_OCCASION.search(sans_accents(t)) for t in oui)
    assert not any(_RE_OCCASION.search(sans_accents(t)) for t in non)


def test_separer_une_quantite_absurde():
    from inventaire.factures.decoupage import Article, separer
    assert len(separer(Article("Vis", 99_999, 10.0))) == 1 and len(separer(Article("Vis", 3, 10.0))) == 3


def test_calendrier_ferme_avec_sa_fiche(appli, ctx, fenetre):  # noqa: F811
    from inventaire.ui.controles import Flottant
    from inventaire.ui.dialogues import DialogueAchat
    fiche = DialogueAchat(None, ctx, creer_achat(ctx.db, "Télé"))
    fiche.ouvrir()
    fiche.date_achat.ouvrir_calendrier()
    assert Flottant.en_cours is not None
    fiche.reject()
    assert Flottant.en_cours is None


def test_menu_ferme_au_verrouillage(appli, fenetre_securisee):  # noqa: F811
    """Un menu ouvert (la liste des magasins par exemple) ne reste pas affiché par-dessus l'écran verrouillé."""
    from inventaire.ui.controles import Flottant, MenuFlou
    f, _ = fenetre_securisee
    from inventaire.ui.controles import Entree
    MenuFlou.montrer(f.pages["achats"], [Entree("Boulanger", lambda: None, False)])
    assert Flottant.en_cours is not None
    f.verrouiller()
    assert Flottant.en_cours is None


def test_fond_des_messages_suit_ce_qui_est_derriere(appli, ctx, fenetre):  # noqa: F811
    """Un message arrivé devant une facture blanche gardait un fond clair une fois la facture fermée."""
    from inventaire.ui.hote import Panneau
    toast = fenetre.hote.message("Bonjour, ceci est un message assez long pour tenir sur plusieurs lignes, à droite.")
    avant = toast._derriere.toImage()
    blanc = Panneau(None)
    blanc.setMinimumSize(2000, 2000)
    blanc.paintEvent = lambda _: None
    blanc.setStyleSheet("background: white")
    blanc.ouvrir()
    pendant = toast._derriere.toImage()
    blanc.reject()
    assert pendant != avant and toast._derriere.toImage().pixelColor(5, 5) == avant.pixelColor(5, 5)


def test_bloc_replie_puis_rouvert_vite(appli):      # noqa: F811
    """Deux clics rapides : le bloc clignotait (la première animation finissait par-dessus la seconde)."""
    import time

    from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

    from inventaire.ui import mouvement
    from inventaire.ui.controles import Repli
    page, contenu = QWidget(), QLabel("a\nb\nc")
    contenu.setMinimumHeight(90)
    bloc = Repli("Plus", contenu, ouvert=True)
    pile = QVBoxLayout(page)
    pile.addWidget(bloc)
    pile.addStretch()
    page.resize(400, 400)
    page.show()
    appli.processEvents()

    def suivre(secondes):
        vues, fin = [], time.monotonic() + secondes
        while time.monotonic() < fin:
            appli.processEvents()
            vues.append((contenu.isVisible(), contenu.height()))
            time.sleep(0.005)
        return vues
    avant, mouvement.force = mouvement.force, True
    try:
        bloc.ouvrir(False)
        suivre(0.15)
        bloc.ouvrir(True)
        vues = suivre(0.8)
        assert all(visible for visible, _ in vues) and vues[-1] == (True, 90)
        hauteurs = [h for _, h in vues]
        assert hauteurs == sorted(hauteurs)            # il se rouvre d'une traite, sans saut
        assert contenu.minimumHeight() == 90
        bloc.ouvrir(False)
        suivre(0.8)
        assert not contenu.isVisible() and contenu.minimumHeight() == 90
    finally:
        mouvement.force = avant
        page.deleteLater()


# --- fermeture brutale de l'appli ----------------------------------------------------------------

def _places_tenues() -> int:
    """Places de mise en page dont Python garde l'adresse : Qt les détruit sans le prévenir."""
    import gc

    import shiboken6
    from PySide6.QtWidgets import QSpacerItem, QWidgetItem
    gc.collect()
    return sum(isinstance(o, (QWidgetItem, QSpacerItem)) for o in shiboken6.getAllValidWrappers())


def test_aucune_place_detruite_ne_reste_connue_de_python(fenetre):  # noqa: F811
    """L'appli se fermait d'un coup, rarement : un nouvel élément était créé à l'adresse d'une place détruite
    (messages, groupes de réglages), et PySide le confondait avec elle."""
    from PySide6.QtWidgets import QLabel, QWidget

    from inventaire.ui.controles import Groupe, elements
    from inventaire.ui.hote import hote
    fenetre.show()
    avant = _places_tenues()
    for nom in fenetre.pages:
        fenetre.aller(nom)
        fenetre.grab()                                 # dessine les traits des groupes
    for i in range(6):
        hote().message(f"message {i}", "info")
    hote().placer()
    groupe = Groupe("Essai")
    groupe.addRow("Nom", QLabel("valeur"))
    assert [type(w).__name__ for w in elements(groupe.corps)].count("_LigneGroupe") == 1
    groupe.grab()
    hote().tout_effacer()
    groupe.vider()
    assert elements(groupe.corps) == [] and isinstance(groupe, QWidget)
    assert _places_tenues() <= avant


def test_les_mises_en_page_se_lisent_avec_elements():
    """`itemAt` ailleurs que dans `elements` ramènerait la fermeture brutale."""
    dossier = Path(base.__file__).parent
    trouves = [f"{f.name}:{n}" for f in dossier.rglob("*.py")
               for n, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1)
               if "itemAt(" in ligne or "itemAtPosition(" in ligne]
    assert len(trouves) == 1 and trouves[0].startswith("controles.py"), trouves


def test_le_style_est_porte_par_la_fenetre_jamais_par_l_appli(fenetre):  # noqa: F811
    """Sur Mac, retirer la feuille de style de l'appli quand des éléments avaient déjà été affichés l'arrêtait net."""
    from PySide6.QtWidgets import QApplication

    from inventaire.ui import theme
    application = QApplication.instance()
    assert application.styleSheet() == "" and fenetre.styleSheet()
    sombre = fenetre.styleSheet()
    theme.appliquer(application, "clair")
    assert application.styleSheet() == "" and fenetre.styleSheet() not in ("", sombre)
    theme.appliquer(application, "sombre")
    assert application.styleSheet() == "" and fenetre.styleSheet() == sombre
