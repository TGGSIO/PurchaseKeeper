"""Version 1.9.1 : un résumé de commande AliExpress (capture) est traité EXACTEMENT comme une facture.

- toujours coché dans l'écran « Découper la facture », même quand le compte ne tombe pas juste ;
- montant mal lu (rabais 2,71 € lu « 2,11 € ») : relecture agrandie, IA, chiffres confondus, rabais déduit ;
  une valeur corrigée est « à confirmer » et le document passe par « À vérifier » ;
- dates abrégées (« 6 janv. 2026 », « Temps de commande », « Payé sur ») ; prix payé après rabais affiché ;
- messages d'avertissement jamais coupés.
Captures FICTIVES d'après le modèle AliExpress (commande du 6 janv. 2026 : 27,59 € − 2,71 € = 24,88 €)."""

import os
from datetime import date
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from test_factures_1_7 import FauxClient  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées
from test_interface_1_4 import fenetre, fin, quand_page  # noqa: E402, F401

from inventaire import achats  # noqa: E402
from inventaire.factures import automatique, decoupage, lecture, resume_commande  # noqa: E402
from inventaire.ia import resume_commande as ia_resume  # noqa: E402
from inventaire.outils import trouver_dates  # noqa: E402
from inventaire.simulateurs.factures_exemples import capture_png  # noqa: E402
from inventaire.ui import decoupage as ui_decoupage  # noqa: E402
from inventaire.ui.decoupage import PAYE, TOTAL, PageDecoupage  # noqa: E402
from inventaire.ui.hote import hote  # noqa: E402

# Comme l'OCR la lit : le rabais rouge « 2,71€ » est lu « 2,11€ ».
CAPTURE_SNEAKER = """\
AliExpress
Résumé
ID de commande: 3012345678905678
Temps de commande: 6 janv. 2026
Sous-total: 27,59€
Tous les rabais: 2,11€
Frais d'expédition: 0,00€
Total: 24,88€
TVA incluse
Méthode de paiement
Ajouter PayPal EUR 24.88
Payé sur 6 janv. 2026
Détail de l'article
2025 nouveau Sneaker 51007 mod
51007,bagged
27,59€ x1
Gifts MIRO Store
"""
# Capture de la Voiture RC7 au vrai format AliExpress ; le prix de l'article « 68,39€ » est lu « 68,30€ ».
CAPTURE_VOITURE = """\
AliExpress
Résumé
ID de commande: 3012345678901234
Temps de commande: 14 nov. 2024
Sous-total: 68,39€
Tous les rabais: 10,56€
Frais d'expédition: 0,00€
Total: 57,83€
Méthode de paiement
Apple Pay EUR 57.83
Payé sur 14 nov. 2024
Détail de l'article
Voiture RC7 Edition s de construction de voitu
paper instructions
68,30€ x1
Boutique Lutin blocs jouets
"""
# Rien ne tombe juste et aucune correction n'est sûre (sous-total ≠ prix de l'article, total sans rapport).
CAPTURE_FAUSSE = CAPTURE_SNEAKER.replace("Sous-total: 27,59€", "Sous-total: 31,40€").replace(
    "Total: 24,88€", "Total: 24,24€").replace("EUR 24.88", "EUR 24.24")


def _doc(texte: str):
    analyse = decoupage.decouper(texte)
    assert len(analyse.documents) == 1
    return analyse.documents[0]


# --- Dates françaises abrégées --------------------------------------------------------------

@pytest.mark.parametrize("texte, attendue", [
    ("6 janv. 2026", date(2026, 1, 6)), ("14 nov. 2024", date(2024, 11, 14)), ("3 sept. 2025", date(2025, 9, 3)),
    ("12 févr 2025", date(2025, 2, 12)), ("24 déc. 2024", date(2024, 12, 24)), ("1er juil. 2025", date(2025, 7, 1)),
    ("6 janv.2026", date(2026, 1, 6)), ("9 AOÛT 2025", date(2025, 8, 9)), ("15 avr. 2025", date(2025, 4, 15)),
    ("2 juill. 2025", date(2025, 7, 2)), ("30 oct 2025", date(2025, 10, 30))])
def test_dates_francaises_abregees(texte, attendue):
    assert [d for _, d in trouver_dates(f"Commande du {texte}")] == [attendue]


def test_date_de_commande_et_de_livraison_aliexpress():
    r = resume_commande.lire(CAPTURE_SNEAKER, aujourd_hui=date(2026, 11, 20))
    assert r.date_commande == date(2026, 1, 6) and r.date_livraison is None        # « Temps de commande »
    seul_paiement = CAPTURE_SNEAKER.replace("Temps de commande: 6 janv. 2026\n", "")
    assert resume_commande.lire(seul_paiement).date_commande == date(2026, 1, 6)     # « Payé sur … »
    livree = CAPTURE_SNEAKER + "Livrée sur 14 janv. 2026\n"
    assert resume_commande.lire(livree).date_livraison == date(2026, 1, 14)
    doc = _doc(CAPTURE_SNEAKER)
    assert doc.extraction.date == date(2026, 1, 6)
    assert {a.date_achat for a in doc.articles} == {"2026-01-06"}                    # date d'achat préremplie


# --- Rabais mal lu ------------------------------------------------------------------------

def test_rabais_lu_2_11_corrige_en_2_71_a_confirmer():
    doc = _doc(CAPTURE_SNEAKER)
    assert doc.nature == "justificatif" and doc.remise == 2.71 and doc.coherent
    assert doc.corrections == {"rabais": (2.11, 2.71, "chiffres")}
    note = doc.note_corrections()
    assert "Rabais corrigé automatiquement : lu 2,11" in note and "2,71" in note and note.endswith("à confirmer")
    assert doc.extraction.magasin == "Gifts MIRO Store (AliExpress)"                 # nom exact du vendeur
    assert [(a.nom, a.prix) for a in doc.articles] == [("2025 nouveau Sneaker 51007 mod 51007,bagged", 27.59)]
    assert decoupage.repartir(doc.articles, doc.port, doc.remise) == [-2.71]       # article payé 24,88 €


def test_ordre_relecture_agrandie_puis_ia_puis_chiffres():
    lu = resume_commande.lire(CAPTURE_SNEAKER)
    zoom = resume_commande.montants(resume_commande.lire(CAPTURE_SNEAKER.replace("2,11€", "2,71€")))
    doc = resume_commande.vers_document(lu)
    resume_commande.reconcilier(doc, [({}, "zoom"), (zoom, "zoom"), (zoom, "ia")])
    assert doc.corrections == {"rabais": (2.11, 2.71, "zoom")} and doc.coherent
    doc = resume_commande.vers_document(lu)
    resume_commande.reconcilier(doc, [(zoom, "ia")])
    assert doc.corrections["rabais"][2] == "ia"
    # Une relecture qui contredit le sous-total confirmé par le prix de l'article n'est pas suivie.
    doc = resume_commande.vers_document(lu)
    faux = {**zoom, "rabais": 2.11, "sous_total": 26.99}
    resume_commande.reconcilier(doc, [(faux, "zoom")])
    assert doc.corrections["rabais"][2] == "chiffres"


def test_ia_qui_lit_2_71_sur_l_image_n_est_plus_refusee():
    reponse = {"numero_commande": "3012345678905678", "date_commande": "06/01/2026", "date_livraison": None,
               "vendeur": "Gifts MIRA Store", "articles": [{"nom": "2025 nouveau Sneaker 51007 mod", "quantite": 1,
                                                            "prix_unitaire": 27.59}],
               "sous_total": 27.59, "rabais": 2.71, "frais_expedition": 0, "total": 24.88, "moyen_paiement": "PayPal"}
    resume, erreurs = ia_resume.lire(FauxClient(reponse), [b"image"], CAPTURE_SNEAKER)
    assert resume.rabais == 2.71 and not [e for e in erreurs if "rabais" in e]
    regles = resume_commande.lire(CAPTURE_SNEAKER)
    final = ia_resume.completer(regles, resume)
    assert final.vendeur == "Gifts MIRO Store"                    # le nom lu sur la capture, jamais celui de l'IA
    doc = resume_commande.vers_document(final)
    resume_commande.reconcilier(doc, [(resume_commande.montants(resume), "ia")])
    assert doc.remise == 2.71 and doc.corrections["rabais"][2] == "ia"


def test_voiture_rc7_14_nov_2024_prix_de_l_article_corrige():
    doc = _doc(CAPTURE_VOITURE)
    assert doc.extraction.date == date(2024, 11, 14) and doc.extraction.numero_commande == "3012345678901234"
    assert doc.coherent and doc.articles[0].prix == 68.39
    assert doc.corrections == {"article": (68.3, 68.39, "chiffres")}
    assert doc.articles[0].nom.startswith("Voiture RC7")
    assert doc.extraction.magasin == "Boutique Lutin blocs jouets (AliExpress)"


def test_rabais_deduit_du_sous_total_et_du_total():
    texte = CAPTURE_VOITURE.replace("68,30€ x1", "68,39€ x1").replace("10,56€", "14,56€")   # aucune confusion
    doc = _doc(texte)
    assert doc.remise == 10.56 and doc.corrections == {"rabais": (14.56, 10.56, "deduit")}


def test_document_qui_ne_tombe_pas_juste_rien_d_invente():
    doc = _doc(CAPTURE_FAUSSE)
    assert not doc.coherent and doc.corrections == {} and doc.remise == 2.11


def test_correction_unique_n_empeche_plus_la_creation(db):
    # 1.9.2 : une correction avec une solution unique ne bloque plus la création automatique (marqueur orange).
    doc = _doc(CAPTURE_SNEAKER)
    evaluation = automatique.evaluer_document(db, lecture.Lecture(doc.texte, "ocr", 1), doc, "e")
    assert evaluation.douteux == set(), evaluation.raisons     # 2,71 € corrigé : pas « non retrouvé »
    assert doc.confirmations["2,71 €"] == "corrigé automatiquement, à confirmer"


# --- Dans l'écran « Découper la facture » -------------------------------------------------------

def _page(ctx, chemin, texte):
    lu = lecture.Lecture(texte, "ocr", 1)
    page = PageDecoupage(None, ctx, chemin, lu, decoupage.decouper(texte), "")
    page.ouvrir()
    return page


def test_ecran_coche_prix_paye_et_enregistre_comme_une_facture(appli, ctx, fenetre, tmp_path, monkeypatch):  # noqa: F811
    questions = []
    monkeypatch.setattr(ui_decoupage, "confirmer", lambda *a, **k: questions.append(a) or True)
    page = _page(ctx, capture_png(tmp_path / "sneaker.png", CAPTURE_SNEAKER), CAPTURE_SNEAKER)
    assert attendre(appli, lambda: page.isVisible(), 5)
    assert page.cases[0].isChecked()                                                # coché par défaut
    assert page.tableau.item(0, TOTAL).text() == "27,59" and page.tableau.item(0, PAYE).text() == "24,88"
    assert page.remises[0].valeur() == 2.71
    verdict = page.verdicts[0]
    assert "à confirmer" in verdict.text() and verdict.property("niveau") == "orange"
    assert page.tableau.cellWidget(0, ui_decoupage.CATEGORIE).isEnabled()           # mêmes champs qu'une facture
    page._valider()
    assert questions == []                                    # le compte est juste : aucune question
    achat = achats.lister(ctx.db)[0]
    assert (achat["prix_unitaire"], achat["prix_ttc"], achat["part_frais"]) == (27.59, 24.88, -2.71)
    assert achat["date_achat"] == "2026-01-06" and achat["magasin"] == "Gifts MIRO Store (AliExpress)"


def test_ecran_total_faux_reste_coche_avertit_et_se_valide(appli, ctx, fenetre, tmp_path, monkeypatch):  # noqa: F811
    questions = []
    monkeypatch.setattr(ui_decoupage, "confirmer", lambda *a, **k: questions.append(a) or True)
    page = _page(ctx, capture_png(tmp_path / "fausse.png", CAPTURE_FAUSSE), CAPTURE_FAUSSE)
    assert attendre(appli, lambda: page.isVisible() and not page._relecture, 30)
    assert page.cases[0].isChecked() and not page.documents[0].coherent
    texte = page.verdicts[0].text()
    assert "Le compte ne tombe pas juste" in texte and "validez" in texte
    assert page.verdicts[0].property("niveau") == "orange"
    page.remises[0].definir(7.16)                          # vous corrigez dans la fenêtre…
    page.totaux[0].definir(24.24)
    page._lire_montants_docs()
    page._valider()                                        # …et validez quand même (question dans la page)
    assert len(questions) == 1 and "Total qui ne tombe pas juste" in questions[0][1]
    assert len(achats.lister(ctx.db)) == 1


def test_doublon_reste_coche_et_signale(appli, ctx, fenetre, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ui_decoupage, "confirmer", lambda *a, **k: True)
    chemin = capture_png(tmp_path / "sneaker.png", CAPTURE_SNEAKER)
    _page(ctx, chemin, CAPTURE_SNEAKER)._valider()
    page = _page(ctx, chemin, CAPTURE_SNEAKER)
    assert page.cases[0].isChecked() and "Doublon" in page.verdicts[0].text()
    assert page.verdicts[0].property("niveau") == "orange"
    page.reject()


def test_capture_corrigee_creee_seule_avec_marqueur_orange(appli, ctx, fenetre, tmp_path):  # noqa: F811
    # 1.9.2 : solution unique (2,11 → 2,71) : créée toute seule comme une facture, marquée « à confirmer ».
    resultats = []
    ctx.traitement.termine.connect(resultats.extend)
    ctx.traitement.deposer([capture_png(tmp_path / "OrderSummary.png", CAPTURE_SNEAKER)])
    assert fin(appli, ctx, 120)
    assert [r["statut"] for r in resultats] == ["créé"], resultats
    achat = achats.lister(ctx.db)[0]
    assert achat["prix_ttc"] == 24.88 and "Rabais corrigé automatiquement" in achat["montants_a_confirmer"]
    assert automatique.nombre_en_attente(ctx.db) == 0


# --- Messages jamais coupés ---------------------------------------------------------------------

def test_barre_d_avertissement_en_haut_jamais_coupee(appli, ctx, fenetre):  # noqa: F811
    from inventaire.ui.hote import BarreConfirmation
    h = hote()
    long = "Pour Justificatif d'achat (pas une facture TVA) · commande 3012345678905678 · capture, " * 6
    h.barre = BarreConfirmation(h.zone, "Total qui ne tombe pas juste", long, "Enregistrer quand même", "Annuler")
    try:
        h.barre.show()
        h.placer()
        feuille = h.barre.feuille
        disposition = feuille.layout()
        assert feuille.height() >= disposition.totalHeightForWidth(feuille.width()) > 200
        assert h.barre.rect().contains(feuille.geometry())
    finally:
        h.barre.hide()
        h.barre.deleteLater()
        h.barre = None


def test_bandeau_et_verdict_affiches_en_entier(appli, ctx, fenetre, tmp_path):  # noqa: F811
    page = _page(ctx, capture_png(tmp_path / "s.png", CAPTURE_SNEAKER), CAPTURE_SNEAKER)
    page.raisons = [("x", "très longue raison " * 30)]
    page.bandeau.setText(page._entete().text())
    attendre(appli, lambda: False, 0.3)
    for etiquette in (page.bandeau, page.verdicts[0]):
        assert etiquette.height() >= etiquette.heightForWidth(etiquette.width()) - 1
    page.reject()


# --- Relecture agrandie par l'OCR ----------------------------------------------------------------

def test_relecture_agrandie_lit_la_zone_des_montants(tmp_path):
    chemin = capture_png(tmp_path / "c.png", CAPTURE_SNEAKER.replace("2,11€", "2,71€"))
    lectures = lecture.relire_montants(chemin)
    assert lectures, "Tesseract intégré introuvable"
    valeurs = [resume_commande.montants(resume_commande.lire(t)) for t in lectures]
    assert any(v["rabais"] == 2.71 and v["total"] == 24.88 and v["sous_total"] == 27.59 for v in valeurs)
