"""Sauvegarde sur un autre disque et alertes de fin de garantie, dans des dossiers temporaires."""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import date, datetime, timedelta

import pytest

from inventaire import achats, alerte_garantie as alerte
from inventaire import chemins, copie_disque as copie, echanges, regles, securite

JOUR = date(2027, 1, 10)
MDP = "Mot de passe d'essai 42 !"
SUR_WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="demande Windows")


@pytest.fixture
def disque(tmp_path):
    d = tmp_path / "autre disque é"
    d.mkdir()
    return d


@pytest.fixture
def protegee(db, dossier):
    """Appli protégée par un mot de passe, déverrouillée."""
    from inventaire import migration_securite
    from inventaire.base import Base
    achats.enregistrer(db, {"nom": "Objet secret", "prix_ttc": 10, "date_achat": "2026-12-01"})
    (dossier / "photos" / "a.jpg").write_bytes(b"photo secrete")
    db.fermer()
    config, cle, _ = securite.preparer(MDP)
    securite.ecrire_config(dossier, config)
    migration_securite.migrer(dossier, securite.Coffre(cle))
    coffre = securite.deverrouiller(dossier, MDP)
    securite.activer(coffre)
    base = Base(chemins.chemin_base(), coffre=coffre)
    yield base
    base.fermer()
    securite.verrouiller()


# --- sauvegarde -----------------------------------------------------------------------------

def test_sauvegarde_chiffree_puis_restauree(protegee, disque):
    fichier = copie.sauvegarder(disque, *copie.base_actuelle(protegee))
    assert os.listdir(disque) == [f"PurchaseKeeper_{datetime.now():%Y-%m-%d}.zip"]
    contenu = fichier.read_bytes()
    assert echanges.est_sauvegarde_chiffree(fichier) and b"secret" not in contenu
    echanges.verifier_zip(fichier, MDP)
    with pytest.raises(securite.MotDePasseIncorrect):
        echanges.verifier_zip(fichier, "faux mot de passe")


def test_jamais_en_clair_si_verrouillee(protegee, disque):
    """Verrouillage pendant la copie : rien n'est écrit, surtout pas une sauvegarde lisible par tous."""
    base, coffre = copie.base_actuelle(protegee)
    protegee.fermer()
    securite.verrouiller()
    with pytest.raises(securite.Verrouille):
        echanges.sauvegarde_zip(disque / "x.zip")
    with pytest.raises(Exception):
        copie.sauvegarder(disque, base, coffre)
    with pytest.raises(securite.Verrouille):
        copie.base_actuelle(protegee)
    assert os.listdir(disque) == []


def test_sauvegarde_ratee_les_anciennes_restent(db, disque, monkeypatch):
    ancienne = disque / "PurchaseKeeper_2020-01-01.zip"
    ancienne.write_bytes(b"ancienne")
    monkeypatch.setattr(echanges, "_base_valide", lambda _: (_ for _ in ()).throw(echanges.SauvegardeInvalide("abimee")))
    with pytest.raises(echanges.SauvegardeInvalide):
        copie.sauvegarder(disque, None, None)
    assert os.listdir(disque) == [ancienne.name] and ancienne.read_bytes() == b"ancienne"


def test_garde_huit_copies_et_ne_touche_a_rien_d_autre(db, disque):
    for j in range(1, 13):
        (disque / f"PurchaseKeeper_2020-01-{j:02}.zip").write_bytes(b"x")
    autres = ["PurchaseKeeper_vacances.zip", "photo.jpg", "inventaire_sauvegarde_2020-01-01.zip"]
    for nom in autres:
        (disque / nom).write_bytes(b"a moi")
    neuve = copie.sauvegarder(disque, None, None)
    restants = [f for f in os.listdir(disque) if copie.NOM.fullmatch(f)]
    assert len(restants) == copie.GARDEES and neuve.name in restants and "PurchaseKeeper_2020-01-12.zip" in restants
    assert "PurchaseKeeper_2020-01-05.zip" not in restants and all((disque / a).read_bytes() == b"a moi" for a in autres)


def test_une_fois_par_semaine(dossier, disque):
    assert not copie.a_faire()
    copie.definir(disque)
    maintenant = datetime(2027, 1, 10, 12)
    assert copie.a_faire(maintenant)
    copie.noter_reussie(maintenant)
    assert not copie.a_faire(maintenant + timedelta(days=6)) and copie.a_faire(maintenant + timedelta(days=7))
    assert copie.a_faire(maintenant - timedelta(days=30))                    # horloge du PC reculée
    assert not copie.en_retard(maintenant + timedelta(days=20)) and copie.en_retard(maintenant + timedelta(days=21))
    copie.definir(None)
    assert not copie.a_faire() and "copie_dossier" not in chemins.lire_config()


@SUR_WINDOWS
def test_disque_reconnu_a_son_numero(dossier, disque, monkeypatch):
    copie.definir(disque)
    assert copie.trouver() == disque
    vrai = copie.numero_volume(disque)
    monkeypatch.setattr(copie, "numero_volume", lambda d: 1)                 # un autre disque a pris sa lettre
    assert copie.trouver() is None
    monkeypatch.setattr(copie, "_racines", lambda: ["Q:\\", disque.anchor])   # le bon est revenu sous une autre lettre
    monkeypatch.setattr(copie, "numero_volume", lambda d: vrai if d.anchor == disque.anchor else None)
    chemins.ecrire_config({**chemins.lire_config(), "copie_dossier": "R:\\" + str(disque.relative_to(disque.anchor))})
    assert copie.trouver() == disque
    disque.rmdir()
    assert copie.trouver() is None and not disque.exists()                   # jamais recréé


def test_meme_disque(dossier, disque):
    assert copie.meme_disque(disque)


def test_reglages_gardes_si_l_ecriture_est_coupee(dossier, monkeypatch):
    chemins.ecrire_config({"theme": "clair"})
    monkeypatch.setattr(os, "replace", lambda *_: (_ for _ in ()).throw(OSError("coupure")))
    with pytest.raises(OSError):
        chemins.ecrire_config({"theme": "sombre"})
    assert chemins.lire_config() == {"theme": "clair"}


# --- alertes --------------------------------------------------------------------------------

def _fins(*jours):
    return [JOUR + timedelta(days=j) for j in jours]


def test_prevenir_au_delai_puis_une_semaine_avant(dossier):
    alerte.definir_delai(30, _fins(-1, 0, 7, 8, 30, 31, 400))
    assert alerte.a_prevenir(JOUR) == _fins(0, 7, 8, 30)
    alerte.noter_faites(_fins(0, 7, 8, 30), JOUR)
    assert alerte.a_prevenir(JOUR) == []
    assert alerte.a_prevenir(JOUR + timedelta(days=1)) == _fins(8, 31)       # 8 : dernière semaine ; 31 : entre au délai
    alerte.definir_delai(0, [])
    assert alerte.a_prevenir(JOUR) == [] and "garanties_fins" not in chemins.lire_config()


def test_seulement_des_dates_hors_du_chiffrement(dossier):
    chemins.ecrire_config({"theme": "clair"})
    alerte.definir_delai(90, _fins(5, 5))
    assert chemins.lire_config() == {"theme": "clair", "alerte_garantie": 90, "garanties_fins": ["2027-01-15"] * 2}


def test_dates_a_jour_apres_une_suppression(dossier):
    alerte.definir_delai(30, _fins(5, 9))
    alerte.noter_faites(_fins(5, 9), JOUR)
    alerte.noter_fins(_fins(9))
    assert chemins.lire_config()["alertes_faites"] == {"2027-01-19": 30}
    alerte.noter_fins(_fins(5, 9))
    assert alerte.a_prevenir(JOUR) == _fins(5)


def test_reglage_abime_ignore(dossier):
    for valeur in ("oui", True, 12, None):
        chemins.ecrire_config({"alerte_garantie": valeur, "garanties_fins": ["x", None, 3], "alertes_faites": 4})
        assert alerte.delai() == 0
    chemins.ecrire_config({"alerte_garantie": 30, "garanties_fins": ["x", None, 3], "alertes_faites": 4})
    assert alerte.a_prevenir(JOUR) == []


def test_textes():
    assert alerte.texte(_fins(14), JOUR) == ("Une garantie se termine dans 14 jours",
                                             "Le 24/01/2027. Ouvrez PurchaseKeeper pour voir laquelle.")
    assert alerte.texte(_fins(1), JOUR)[0].endswith("demain") and alerte.texte(_fins(0), JOUR)[0].endswith("aujourd'hui")
    assert alerte.texte(_fins(3, 9), JOUR)[0] == "2 garanties se terminent bientôt"


@SUR_WINDOWS
def test_les_essais_ne_touchent_pas_au_demarrage_de_windows(dossier, monkeypatch):
    import winreg
    monkeypatch.setattr(winreg, "CreateKey", lambda *_: pytest.fail("registre modifié"))
    alerte.definir_delai(30, [])
    alerte.definir_delai(0, [])
    assert alerte.commande().endswith('" --alerte')


def test_l_appli_redit_ce_que_windows_a_annonce(dossier):
    alerte.definir_delai(30, _fins(14))
    alerte.noter_faites(_fins(14), JOUR)                                     # notification Windows, peut-être ratée
    assert alerte.a_prevenir(JOUR) == [] and alerte.a_prevenir(JOUR, dans_appli=True) == _fins(14)
    alerte.noter_faites(_fins(14), JOUR, dans_appli=True)
    assert alerte.a_prevenir(JOUR, dans_appli=True) == []
    alerte.definir_delai(30, _fins(14))
    alerte.noter_faites(_fins(14), JOUR, dans_appli=True)                    # dit dans l'appli : Windows se tait
    assert alerte.a_prevenir(JOUR) == []


@pytest.fixture
def barre(dossier, monkeypatch, comme_windows):
    """Fausse zone de notification : (messages montrés, suite des états « visible », lancements de l'appli)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6 import QtCore, QtWidgets
    _app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    montres, etats, lances = [], [], []

    class Icone(QtCore.QObject):
        messageClicked, activated = QtCore.Signal(), QtCore.Signal()
        clic = False

        def __init__(self, _image):
            super().__init__()

        isSystemTrayAvailable = staticmethod(lambda: True)
        setToolTip = show = hide = lambda *_: None

        def showMessage(self, titre, *_):         # noqa: N802
            montres.append(titre)
            if Icone.clic:
                QtCore.QTimer.singleShot(0, self.messageClicked.emit)
    monkeypatch.setattr(QtWidgets, "QSystemTrayIcon", Icone)
    monkeypatch.setattr(QtCore.QProcess, "startDetached", lambda *a: lances.append(a))
    monkeypatch.setattr(alerte, "notifications_visibles", lambda: etats.pop(0) if etats else True)
    alerte.definir_delai(30, [date.today() + timedelta(days=14)])
    return montres, etats, lances, Icone


def test_attend_la_fin_du_plein_ecran(barre):
    montres, etats, _, _ = barre
    etats += [False] * 5 + [True, True, False]                               # un jeu, une pause, puis encore le jeu
    alerte.executer(10, 1)
    assert montres == ["Une garantie se termine dans 14 jours"] and not etats and alerte.a_prevenir() == []


def test_recommence_si_un_jeu_efface_la_notification(barre):
    montres, etats, _, _ = barre
    etats += [True, True, True, False]
    alerte.executer(10, 1)
    assert len(montres) == 2 and alerte.a_prevenir() == []


def test_jamais_montree_jamais_notee(barre):
    montres, etats, _, _ = barre
    etats += [False] * 100_000
    alerte.executer(10, 1, attente_max=0.2)
    assert montres == [] and len(alerte.a_prevenir()) == 1


def test_un_clic_ouvre_l_appli(barre):
    montres, _, lances, icone = barre
    icone.clic = True
    alerte.executer(10, 1)
    assert len(montres) == 1 and len(lances) == 1


# --- appli ----------------------------------------------------------------------------------

@pytest.fixture
def ecran(db):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    from inventaire.ui import theme
    from inventaire.ui.contexte import Contexte
    from inventaire.ui.fenetre import Fenetre
    from inventaire.ui.ia import ServiceIA
    from inventaire.ui.traitement import TraitementFactures
    from inventaire.ui.veille import Veille
    theme.appliquer(app, "clair")
    ctx = Contexte(db)
    ctx.ia, ctx.traitement = ServiceIA(ctx), TraitementFactures(ctx)
    ctx.veille = Veille(ctx)
    fenetre = Fenetre(ctx)
    ctx.fenetre = fenetre
    fenetre.show()

    def attendre(condition, delai=8):
        fin = time.time() + delai
        while not condition() and time.time() < fin:
            app.processEvents()
            time.sleep(0.01)
        assert condition()
    yield ctx, fenetre, attendre
    ctx.veille._reguliere.stop()
    fenetre.hote.tout_effacer()
    fenetre.hide()
    fenetre.deleteLater()
    app.processEvents()


def _achat_bientot_fini(db, nom, jours):
    fin = date.today() + timedelta(days=jours)
    debut = regles.ajouter_mois(fin, -24)
    return achats.enregistrer(db, {"nom": nom, "prix_ttc": 50, "date_achat": debut.isoformat(),
                                   "date_reception": debut.isoformat()})


def test_copie_automatique_et_reglages(ecran, disque):
    from inventaire.ui.pages.parametres import PageParametres
    ctx, fenetre, attendre = ecran
    page = PageParametres(ctx)
    page.rafraichir()
    assert page.copie_arreter.isHidden()
    ctx.veille.choisir(disque)
    attendre(lambda: not ctx.veille.en_cours)
    assert len(os.listdir(disque)) == 1 and copie.derniere() is not None and not copie.a_faire()
    assert str(disque) in page.copie_etat.text() and not page.copie_arreter.isHidden()
    chemins.ecrire_config({**chemins.lire_config(), "copie_derniere": "2020-01-01 10:00:00"})
    ctx.veille.verifier()
    attendre(lambda: not ctx.veille.en_cours)
    assert copie.derniere().year > 2020


def test_disque_debranche_ou_plein(ecran, disque, monkeypatch):
    ctx, fenetre, attendre = ecran
    ctx.veille.choisir(disque)
    attendre(lambda: not ctx.veille.en_cours)
    chemins.ecrire_config({**chemins.lire_config(), "copie_derniere": "2020-01-01 10:00:00"})
    absent = disque.with_name("absent")
    disque.rename(absent)
    ctx.veille.verifier()
    ctx.veille.verifier()
    assert sum("Branchez" in h[2] for h in fenetre.hote.historique) == 1 and not disque.exists()
    absent.rename(disque)
    monkeypatch.setattr(copie, "sauvegarder", lambda *_: (_ for _ in ()).throw(OSError("disque plein")))
    ctx.veille.verifier()
    attendre(lambda: not ctx.veille.en_cours)
    ctx.veille.verifier()
    attendre(lambda: not ctx.veille.en_cours)
    assert ctx.veille.erreur and sum("échoué" in h[2] for h in fenetre.hote.historique) == 1
    assert copie.derniere().year == 2020


def test_message_dans_l_appli_une_seule_fois(ecran, db):
    ctx, fenetre, attendre = ecran
    _achat_bientot_fini(db, "Aspirateur", 5)
    _achat_bientot_fini(db, "Lampe", 300)
    ctx.veille.verifier()
    assert not fenetre.hote.historique                                       # éteint par défaut
    alerte.definir_delai(30, ctx.veille.fins())
    ctx.veille.verifier()
    ctx.veille.verifier()
    assert [h[2] for h in fenetre.hote.historique] == ["La garantie de « Aspirateur » se termine dans 5 jours."]
    assert "Aspirateur" not in json.dumps(chemins.lire_config())
