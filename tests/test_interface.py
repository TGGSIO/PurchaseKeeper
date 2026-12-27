"""Interface : fenêtre et pages, écran de vérification, rappels, suivi des colis de bout en bout.

L'interface tourne sans écran (QT_QPA_PLATFORM=offscreen) et dans un dossier de données temporaire.
"""

import gc
import json
import os
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QThreadPool  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from conftest import creer_achat  # noqa: E402
from test_factures import creer_pdf  # noqa: E402

from inventaire import achats, chemins, colis, demo, rappels  # noqa: E402
from inventaire.colis import Evenement, Resultat  # noqa: E402
from inventaire.factures import enregistrement  # noqa: E402
from inventaire.ui import theme  # noqa: E402
from inventaire.ui.composants import Champ, Formulaire  # noqa: E402
from inventaire.ui.contexte import BandeauRappel, Contexte  # noqa: E402
from inventaire.ui.dialogues import DialogueAchat, DialoguePanne  # noqa: E402
from inventaire.ui.fenetre import MENU, Fenetre  # noqa: E402
from inventaire.ui.pages.factures import DialogueVerification, analyser  # noqa: E402
from inventaire.ui.ia import ServiceIA  # noqa: E402
from inventaire.ui.traitement import TraitementFactures  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def appli(tmp_path_factory):
    application = QApplication.instance() or QApplication([])
    # Le thème range deux petites images dans le dossier de l'appli : on lui donne un dossier de test.
    ancien = os.environ.get(chemins.VAR_DOSSIER_TEST)
    os.environ[chemins.VAR_DOSSIER_TEST] = str(tmp_path_factory.mktemp("theme"))
    theme.appliquer(application, "sombre")
    if ancien is None:
        del os.environ[chemins.VAR_DOSSIER_TEST]
    else:
        os.environ[chemins.VAR_DOSSIER_TEST] = ancien
    return application


@pytest.fixture
def ctx(appli, db):
    contexte = Contexte(db)
    contexte.suivi = contexte.calendrier = contexte.estimateur = None     # services retirés (simplification 2026-12)
    contexte.ia = ServiceIA(contexte)
    contexte.traitement = TraitementFactures(contexte)
    db.definir_param("ollama_url", "http://127.0.0.1:9")      # jamais un vrai Ollama pendant les tests
    contexte.notifications = []
    contexte.notifier = lambda titre, message, niveau="info": contexte.notifications.append((titre, message, niveau))
    yield contexte
    # Les objets Qt du test devenus inutiles sont libérés ICI, à un moment sûr : laissés au ramasse-miettes de
    # Python, ils pouvaient être détruits au milieu du traitement d'un événement Qt (plantage de Python).
    gc.collect()
    appli.processEvents()
    # Toutes les tâches de fond (lecture, IA locale…) doivent être finies ET leur réponse livrée avant de détruire
    # les fenêtres : sous Windows, joindre un port local fermé prend ~2 s par essai (IA « injoignable » des tests),
    # et une réponse livrée à une fenêtre déjà détruite fait planter Python.
    fin_attente = time.time() + 30
    while time.time() < fin_attente and (QThreadPool.globalInstance().activeThreadCount() or contexte._taches
                                         or (contexte.ia is not None and contexte.ia.en_cours())):
        QThreadPool.globalInstance().waitForDone(50)
        appli.processEvents()
    QThreadPool.globalInstance().waitForDone(3000)
    appli.processEvents()
    # Les fenêtres du test sont détruites pour de bon avant le test suivant.
    for fenetre in QApplication.topLevelWidgets():
        if getattr(fenetre, "inactivite", None) is not None:
            fenetre.inactivite.arreter()
        fenetre.hide()
        fenetre.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    appli.processEvents()


def attendre(appli, condition, delai: float = 8.0) -> bool:
    """Fait tourner l'appli jusqu'à ce que la condition soit vraie (tâches de fond comprises)."""
    fin = time.time() + delai
    while time.time() < fin:
        QThreadPool.globalInstance().waitForDone(20)
        appli.processEvents()
        if condition():
            return True
    return False


# --- Fenêtre et pages ---------------------------------------------------------------------


def test_fiche_achat_ajout_puis_modification(appli, ctx):
    dialogue = DialogueAchat(None, ctx)
    dialogue._enregistrer()                                     # sans nom : refusé
    assert dialogue.achat_id is None and "obligatoire" in dialogue.message.text()
    dialogue.nom.setText("Écran Dell")
    dialogue.prix.setText("249,95")
    dialogue.magasin.setEditText("Magasin tout neuf")          # magasin tapé à la main : créé
    dialogue.en_ligne.setChecked(True)
    dialogue.date_reception.definir(date.today())
    assert "Retour possible encore 14 jours" in dialogue.info_retour.text()
    assert "Garantie jusqu'au" in dialogue.info_garantie.text()
    dialogue._enregistrer()
    achat = achats.lire(ctx.db, dialogue.achat_id)
    assert achat["nom"] == "Écran Dell" and achat["prix_ttc"] == 249.95 and achat["magasin"] == "Magasin tout neuf"
    assert achat["en_ligne"] == 1 and achat["date_achat"] == date.today().isoformat()

    modification = DialogueAchat(None, ctx, achat["id"])
    assert modification.nom.text() == "Écran Dell" and modification.prix.valeur() == 249.95
    modification.etat.definir("en panne")
    modification.garantie_mois.setText("36")
    modification._enregistrer()
    achat = achats.lire(ctx.db, achat["id"])
    assert achat["etat"] == "en panne" and achat["garantie_commerciale_mois"] == 36
    assert ctx.db.valeur("SELECT COUNT(*) FROM achats") == 1

    panne = DialoguePanne(None, ctx, achat["id"])
    assert "Écran Dell" in panne.message.toPlainText()


def test_formulaire_refuse_un_champ_obligatoire_vide(appli):
    formulaire = Formulaire(None, "Essai", [Champ("nom", "Nom", obligatoire=True), Champ("prix", "Prix", "montant"),
                                            Champ("jour", "Jour", "date"), Champ("ok", "D'accord", "case")],
                            {"prix": 12.5, "jour": "2024-03-12", "ok": True})
    formulaire._valider()
    assert formulaire.result() == 0 and "Nom" in formulaire.message.text()
    formulaire.widgets["nom"].setText("Abonnement")
    formulaire._valider()
    assert formulaire.result() == 1
    assert formulaire.valeurs() == {"nom": "Abonnement", "prix": 12.5, "jour": "2024-03-12", "ok": True}


# --- Factures -----------------------------------------------------------------------------

def test_ecran_de_verification_rien_n_est_enregistre_avant_la_validation(appli, ctx, tmp_path):
    chemin, lu, extraction, empreinte = analyser(creer_pdf(tmp_path / "boulanger.pdf"))
    dialogue = DialogueVerification(None, ctx, chemin, lu, extraction, empreinte)

    # Les champs détectés sont proposés, rien n'est encore dans la base.
    assert dialogue.magasin.currentText() == "Boulanger" and dialogue.total.valeur() == 424.0
    assert dialogue.numero_facture.text() == "BL-2024-88771" and dialogue.date.valeur() == "2024-06-21"
    assert dialogue.articles.rowCount() == 2 and dialogue.par_ligne.isChecked()
    assert ctx.db.valeur("SELECT COUNT(*) FROM factures") == 0 and ctx.db.valeur("SELECT COUNT(*) FROM achats") == 0

    # Je corrige un nom et un total, puis je valide.
    dialogue.articles.item(1, 0).setText("Filtres Dyson (lot de 2)")
    dialogue.total.setText("429,00")                            # 5 € de port en plus
    dialogue._actualiser_ecart()
    assert "écart : 5,00" in dialogue.ecart.text()
    dialogue._valider()
    assert dialogue.resultat is not None and len(dialogue.resultat.achat_ids) == 2
    noms = {a["nom"]: a["prix_ttc"] for a in achats.lister(ctx.db)}
    assert set(noms) == {"Aspirateur Dyson V11", "2 × Filtres Dyson (lot de 2)"}
    assert round(sum(noms.values()), 2) == 429.0                # l'écart est réparti sur les articles
    assert ctx.db.valeur("SELECT nom FROM magasins") == "Boulanger"
    facture = enregistrement.lister(ctx.db)[0]
    assert facture["total_ttc"] == 429.0 and facture["nb_achats"] == 2

    # La même facture déposée une seconde fois est signalée comme doublon.
    doublon = DialogueVerification(None, ctx, chemin, lu, extraction, empreinte)
    assert doublon._doublons and "déjà été enregistré" in doublon.bandeau_doublon.text()


def test_un_seul_achat_pour_toute_la_facture(appli, ctx, tmp_path):
    chemin, lu, extraction, empreinte = analyser(creer_pdf(tmp_path / "boulanger.pdf"))
    dialogue = DialogueVerification(None, ctx, chemin, lu, extraction, empreinte)
    dialogue.un_seul.setChecked(True)
    dialogue.nom_unique.setText("Ménage")
    dialogue._valider()
    liste = achats.lister(ctx.db)
    assert [a["nom"] for a in liste] == ["Ménage"] and liste[0]["prix_ttc"] == 424.0


# --- Rappels ------------------------------------------------------------------------------


# --- Suivi des colis de bout en bout ------------------------------------------------------

class FauxShip24:
    """Remplace le client Ship24 : renvoie le statut du scénario en cours."""
    statut = "in_transit"
    suivis_crees = 0

    def __init__(self, cle):
        self.cle = cle

    def creer_suivi(self, numero):
        FauxShip24.suivis_crees += 1
        return f"trk-{numero}"

    def resultats(self, tracker_id):
        textes = {"in_transit": "Pris en charge", "out_for_delivery": "En cours de livraison", "delivered": "Livré"}
        return Resultat(FauxShip24.statut, "colissimo", None,
                        [Evenement(textes[FauxShip24.statut], "2024-03-14T10:00:00", "Lyon", FauxShip24.statut)])


# --- Essai complet, comme pour le .exe ----------------------------------------------------

def test_essai_automatique_de_toute_l_appli(tmp_path):
    environnement = {**os.environ, "INVENTAIRE_DOSSIER": str(tmp_path / "donnees"), "QT_QPA_PLATFORM": "offscreen",
                     "INVENTAIRE_LANGUE": "fr"}
    sortie = tmp_path / "captures"
    essai = subprocess.run([sys.executable, str(RACINE / "main.py"), "--demo", "--autotest", str(sortie)],
                           env=environnement, capture_output=True, timeout=240)
    rapport = json.loads((sortie / "rapport.json").read_text(encoding="utf-8"))
    assert essai.returncode == 0 and rapport["reussi"], rapport["erreurs"]
    assert len(rapport["pages"]) == len(MENU)
    assert rapport["facture_pdf"]["methode"] == "texte" and rapport["facture_image"]["methode"] == "ocr"
    assert (sortie / "01_accueil.png").stat().st_size > 10_000
