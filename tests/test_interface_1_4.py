"""Version 1.4 : « je glisse une facture et l'appli fait tout toute seule ».

Facture parfaite (création automatique puis annulation), champ douteux (file « À vérifier »), doublon,
plusieurs fichiers (résumé), mode automatique désactivé, dépôt n'importe où dans la fenêtre, date de
réception « à confirmer ». Tout dans un dossier de test."""

import copy
import json
import os
from datetime import date
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QMimeData, QPointF, Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QDragEnterEvent, QDropEvent  # noqa: E402

import fausses_factures as ff  # noqa: E402
from PySide6.QtWidgets import QPushButton  # noqa: E402

from test_factures import creer_pdf  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées

from inventaire import achats, chemins, colis  # noqa: E402
from inventaire.factures import automatique, lecture  # noqa: E402
from inventaire.factures.extraction import extraire  # noqa: E402
from inventaire.ui.fenetre import Fenetre  # noqa: E402
from inventaire.ui.hote import hote  # noqa: E402
from inventaire.ui.pages.factures import DialogueVerification  # noqa: E402
from inventaire.ui.traitement import PanneauResume  # noqa: E402


@pytest.fixture
def fenetre(appli, ctx):  # noqa: F811
    f = Fenetre(ctx)
    f.resize(1320, 840)
    f.show()
    yield f
    for p in list(f.hote.panneaux):
        p.reject()
    f._quitter_vraiment = True
    f.hide()


def boulanger(chemin: Path, total: str = "424,00", numero: str = "BL-2024-88771", jour: str = "21/06/2024") -> Path:
    rangees = copy.deepcopy(ff.PDF_BOULANGER)
    rangees[0][1] = (330, f"FACTURE N° {numero}")
    rangees[1][1] = (330, f"Date de facture : {jour}")
    rangees[10][1] = (480, total)
    return creer_pdf(chemin, rangees)


def fin(appli, ctx, delai=60):  # noqa: F811
    return attendre(appli, lambda: not ctx.traitement.en_cours(), delai)


def quand_page(action, classe=DialogueVerification):
    """Dès que la page attendue est affichée, lance `action(page)` — sans jamais bloquer l'appli
    (la page attend elle-même une réponse : il ne faut pas l'attendre depuis une autre attente)."""
    minuteur = QTimer()
    minuteur.setInterval(100)

    def verifier():
        h = hote()
        page = h.dessus() if h else None
        if isinstance(page, classe):
            minuteur.stop()
            action(page)

    minuteur.timeout.connect(verifier)
    minuteur.start()
    return minuteur


def toasts(fenetre):
    return [t for t in fenetre.zone.toasts.children() if hasattr(t, "actions") and t.isVisible()]


# --- contrôles (sans interface) -----------------------------------------------------------

def test_controles_d_une_facture(db, tmp_path):
    chemin = boulanger(tmp_path / "ok.pdf")
    lu = lecture.lire_fichier(chemin)
    e = extraire(lu.texte)
    evaluation = automatique.evaluer(db, lu, e, "empreinte", date(2026, 11, 17))
    assert evaluation.vert, evaluation.raisons
    faux = extraire(lu.texte.replace("424,00", "430,00"))
    evaluation = automatique.evaluer(db, lu, faux, "empreinte", date(2026, 11, 17))
    assert evaluation.douteux == {"total"} and "ne correspond pas" in evaluation.raisons[0][1]
    sans_date = extraire(lu.texte.replace("21/06/2024", "??/??/????"))
    assert "date" in automatique.evaluer(db, lu, sans_date, "x", date(2026, 11, 17)).douteux
    futur = extraire(lu.texte.replace("21/06/2024", "21/06/2031"))
    assert "date" in automatique.evaluer(db, lu, futur, "x", date(2026, 11, 17)).douteux
    inconnu = extraire("Merci de votre visite\nArticle 12,00\nTotal 12,00\nle 03/11/2026")
    assert "magasin" in automatique.evaluer(db, lu, inconnu, "x", date(2026, 11, 17)).douteux


# --- facture parfaite : création automatique, puis annulation ------------------------------

def test_facture_parfaite_creee_automatiquement_puis_annulee(appli, ctx, fenetre, tmp_path):  # noqa: F811
    chemin = boulanger(tmp_path / "boulanger.pdf")
    assert ctx.traitement.deposer([chemin]) == 1
    assert fin(appli, ctx)
    liste = achats.lister(ctx.db)
    assert sorted(a["nom"] for a in liste) == ["2 × Lot de filtres", "Aspirateur Dyson V11"]
    assert all(a["magasin"] == "Boulanger" and a["date_achat"] == "2024-06-21" for a in liste)
    facture = ctx.db.un("SELECT * FROM factures")
    assert facture["total_ttc"] == 424.0 and chemins.absolu(facture["fichier"]).is_file()      # facture copiée
    creation = automatique.historique(ctx.db)[0]
    assert creation["statut"] == "créé" and creation["fichier"] == "boulanger.pdf" and creation["magasin_cree"] == 1
    # Garantie et délai de retour : réception = date de la facture, « à confirmer » pour un achat à distance.
    aspirateur = next(a for a in liste if a["nom"] == "Aspirateur Dyson V11")
    assert aspirateur["date_reception"] == "2024-06-21" and aspirateur["en_ligne"] == 1
    assert aspirateur["reception_a_confirmer"] == 1 and achats.garantie(aspirateur).debut == date(2024, 6, 21)
    # Bandeau « Achat créé : Boulanger, 424,00 € » avec Voir, Corriger, Annuler.
    toast = toasts(fenetre)[-1]
    assert toast.texte.text() == "Achat créé : Boulanger, 424,00\xa0€"
    assert list(toast.actions) == ["Voir", "Corriger", "Annuler"]
    toast.actions["Annuler"].click()
    assert achats.lister(ctx.db) == [] and ctx.db.valeur("SELECT COUNT(*) FROM factures") == 0
    assert ctx.db.valeur("SELECT COUNT(*) FROM magasins") == 0                   # magasin créé pour l'occasion
    assert automatique.historique(ctx.db)[0]["statut"] == "annulé" and not chemins.absolu(facture["fichier"]).exists()


def test_annulation_plus_tard_depuis_l_historique_ou_la_fiche(appli, ctx, fenetre, tmp_path):  # noqa: F811
    ctx.traitement.deposer([boulanger(tmp_path / "a.pdf")])
    assert fin(appli, ctx)
    achat_id = achats.lister(ctx.db)[0]["id"]
    assert automatique.creation_de_l_achat(ctx.db, achat_id) is not None
    from inventaire.ui.dialogues import DialogueAchat
    fiche = DialogueAchat(fenetre, ctx, achat_id)
    fiche.ouvrir()
    boutons = [b.text() for b in fiche.findChildren(QPushButton)]
    assert "Annuler la création automatique" in boutons
    QTimer.singleShot(0, lambda: hote().barre.b_oui.click())                    # « Annuler la création » confirmé
    fiche._annuler_creation()
    assert achats.lister(ctx.db) == [] and automatique.annuler(ctx.db, automatique.historique(ctx.db)[0]["id"]) is False


def test_corriger_rouvre_la_verification(appli, ctx, fenetre, tmp_path):  # noqa: F811
    ctx.traitement.deposer([boulanger(tmp_path / "b.pdf")])
    assert fin(appli, ctx)
    vu = {}
    minuteur = quand_page(lambda page: (vu.update(page=page), page.reject()))  # noqa: F841
    toasts(fenetre)[-1].actions["Corriger"].click()
    assert isinstance(vu["page"], DialogueVerification) and achats.lister(ctx.db) == []


# --- champ douteux, doublon, mode désactivé -----------------------------------------------

def test_champ_douteux_va_dans_la_file_a_verifier(appli, ctx, fenetre, tmp_path):  # noqa: F811
    vu = {}

    def regarder(page):
        vu["page"] = page
        vu["douteux"] = page.total.property("douteux")
        vu["bandeau"] = page.raisons
        page.b_retour.click()                                       # « ← Retour » : elle reste dans la file

    minuteur = quand_page(regarder)  # noqa: F841 - gardé en vie jusqu'à la fin du test
    ctx.traitement.deposer([boulanger(tmp_path / "douteuse.pdf", total="430,00")])
    assert fin(appli, ctx) and attendre(appli, lambda: "page" in vu, 30)
    assert achats.lister(ctx.db) == [] and ctx.db.valeur("SELECT COUNT(*) FROM factures") == 0
    assert vu["douteux"] is True and vu["bandeau"][0][0] == "total"
    attente = automatique.en_attente(ctx.db)
    assert len(attente) == 1 and chemins.absolu(attente[0]["fichier"]).is_file()
    fenetre.aller("factures")
    page = fenetre.pages["factures"]
    page.rafraichir()
    assert page.onglets.tabText(1) == "À vérifier (1)" and page.attente.rowCount() == 1
    fenetre.aller("accueil")
    accueil = fenetre.pages["accueil"]
    accueil.rafraichir()
    assert accueil.carte_attente.isVisible() and accueil.carte_attente.titre.text() == "1 facture à vérifier"
    # Vérifier depuis la file puis valider : la facture quitte la file et l'achat est créé.
    minuteur = quand_page(lambda page: (page.total.definir(424.0), page._valider()))  # noqa: F841
    assert ctx.traitement.verifier(attente[0]["id"])
    assert automatique.nombre_en_attente(ctx.db) == 0 and len(achats.lister(ctx.db)) == 2


def test_doublon_et_mode_automatique_desactive(appli, ctx, fenetre, tmp_path):  # noqa: F811
    chemin = boulanger(tmp_path / "x.pdf")
    ctx.traitement.deposer([chemin])
    assert fin(appli, ctx) and len(achats.lister(ctx.db)) == 2
    resultats = []
    ctx.traitement.termine.connect(resultats.extend)
    ctx.traitement.deposer([chemin])                                # la même facture une seconde fois
    assert fin(appli, ctx)
    # Version 1.7 : un doublon n'est ni recréé ni mis « À vérifier » ; l'appli le dit dans la fenêtre.
    assert len(achats.lister(ctx.db)) == 2 and automatique.nombre_en_attente(ctx.db) == 0
    assert resultats[-1]["statut"] == "doublon" and "déjà été importé" in resultats[-1]["resume"]
    assert "rien n'a été créé en double" in hote().historique[-1][2]
    ctx.db.definir_param("factures_auto", False)                    # réglage des Paramètres
    minuteur = quand_page(lambda page: page.reject())  # noqa: F841 - « Ignorer cette facture »
    ctx.traitement.deposer([boulanger(tmp_path / "y.pdf", numero="BL-2024-99999", total="424,00")])
    assert fin(appli, ctx) and attendre(appli, lambda: not minuteur.isActive(), 30)
    assert len(achats.lister(ctx.db)) == 2 and automatique.nombre_en_attente(ctx.db) == 0   # ignorée : retirée


# --- plusieurs factures d'un coup ---------------------------------------------------------

def test_plusieurs_factures_resume(appli, ctx, fenetre, tmp_path):  # noqa: F811
    fichiers = [boulanger(tmp_path / "f1.pdf", numero="BL-1"),
                boulanger(tmp_path / "f2.pdf", numero="BL-2", jour="22/06/2024"),       # même montant, autre jour
                boulanger(tmp_path / "f3.pdf", numero="BL-3", total="999,00"), tmp_path / "notes.txt"]
    fichiers[3].write_text("pas une facture", encoding="utf-8")
    progression = []
    ctx.traitement.progression.connect(lambda f, t, x: progression.append((f, t)))
    assert ctx.traitement.deposer(fichiers) == 3                     # le .txt est refusé
    assert fin(appli, ctx, 90)
    assert progression and progression[-1][1] == 3
    resume = hote().dessus()
    assert isinstance(resume, PanneauResume) and resume.tableau.rowCount() == 3
    assert [r["statut"] for r in resume.resultats] == ["créé", "créé", "à vérifier"]
    assert "2 factures créées automatiquement, 1 à vérifier" in hote().historique[-1][2]
    assert len(achats.lister(ctx.db)) == 4 and automatique.nombre_en_attente(ctx.db) == 1
    resume.tableau.selectRow(0)
    resume._annuler()
    assert len(achats.lister(ctx.db)) == 2 and resume.resultats[0]["statut"] == "annulé"
    resume.reject()


# --- dépôt n'importe où, Ctrl+V -----------------------------------------------------------

def test_depot_n_importe_ou_dans_la_fenetre(appli, ctx, fenetre, tmp_path):  # noqa: F811
    fenetre.aller("depenses")
    donnees = QMimeData()
    donnees.setUrls([QUrl.fromLocalFile(str(boulanger(tmp_path / "glissee.pdf")))])
    entree = QDragEnterEvent(fenetre.rect().center(), Qt.DropAction.CopyAction, donnees, Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier)
    fenetre.dragEnterEvent(entree)
    assert fenetre.calque.isVisible() and not fenetre.calque.grab().isNull()
    depot = QDropEvent(QPointF(400, 300), Qt.DropAction.CopyAction, donnees, Qt.MouseButton.LeftButton,
                       Qt.KeyboardModifier.NoModifier)
    fenetre.dropEvent(depot)
    assert not fenetre.calque.isVisible()
    assert fin(appli, ctx) and len(achats.lister(ctx.db)) == 2
    assert fenetre.entete.b_facture.text() == "Ajouter une facture"


def test_livraison_du_colis_remplace_la_date_a_confirmer(db):
    ident = achats.enregistrer(db, {"nom": "Écran", "date_achat": "2026-11-02", "date_reception": "2026-11-02",
                                    "en_ligne": 1, "reception_a_confirmer": 1})
    colis._remplir_reception(db, ident, "2026-11-05T10:00:00")
    achat = db.lire("achats", ident)
    assert achat["date_reception"] == "2026-11-05" and achat["reception_a_confirmer"] == 0
    colis._remplir_reception(db, ident, "2026-11-09T10:00:00")       # une date confirmée n'est plus remplacée
    assert db.lire("achats", ident)["date_reception"] == "2026-11-05"
