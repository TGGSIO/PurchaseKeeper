"""Version 1.9.2 : une capture AliExpress (image) suit EXACTEMENT le parcours d'une facture PDF.

- contrôle du total au centime (aucun ✓ pour 1 centime d'écart) ;
- port de quelques centimes suspect (0,02 € affiché mais pas compté) : essayé à 0,00 € en premier ;
- une correction à solution UNIQUE n'empêche plus la création automatique (marqueur orange sur la fiche) ;
  plusieurs solutions : « À vérifier », écran de découpage, document coché ;
- noms d'articles et vendeur relus sans la photo du produit ; nom illisible : vide en orange ;
- catégorie suggérée par l'IA locale, à valider ; même résultat pour le même contenu en PDF et en image.
Captures FICTIVES d'après le modèle AliExpress (commande du 1 oct. 2025 : 2 × 37,07 € − 12,32 € = 61,82 €)."""

import glob
import os
import re
from datetime import date
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import fausses_factures as ff  # noqa: E402
from PySide6.QtWidgets import QPushButton  # noqa: E402

from test_factures_1_7 import FauxClient, pdf_depuis_texte  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées
from test_interface_1_4 import fenetre, fin, quand_page, toasts  # noqa: E402, F401

from inventaire import achats  # noqa: E402
from inventaire.factures import automatique, decoupage, lecture, resume_commande  # noqa: E402
from inventaire.factures.decoupage import Article, Document  # noqa: E402
from inventaire.factures.extraction import Extraction  # noqa: E402
from inventaire.simulateurs.factures_exemples import POLICE, capture_png  # noqa: E402
from inventaire.ui import decoupage as ui_decoupage  # noqa: E402
from inventaire.ui.decoupage import NOM, PageDecoupage  # noqa: E402
from inventaire.ui.dialogues import DialogueAchat  # noqa: E402

CAPTURE_VENTILATEURS = """\
AliExpress
Résumé
ID de commande: 3012345678909012
Temps de commande: 1 oct. 2025
Sous-total: 74,14€
Tous les rabais: 12,32€
Frais d'expédition: 0,02€
Total: 61,82€
TVA incluse
Méthode de paiement
Apple Pay EUR 61.82
Payé sur 1 oct. 2025
Détail de l'article
Montage Réversible Ventilateur AR
V3 W 3in1,Other,A-RGB,CHINA
37,07€ x2
Boutique Vent Calme
"""
CAPTURE_PROPRE = CAPTURE_VENTILATEURS.replace("Frais d'expédition: 0,02€", "Frais d'expédition: 0,00€")
# Sans sous-total, deux corrections sont possibles (rabais 7,31 € ou total 17,19 €) : on ne choisit pas.
CAPTURE_AMBIGUE = """\
AliExpress
Résumé
ID de commande: 3012345678909013
Temps de commande: 3 sept. 2025
Tous les rabais: 1,31€
Frais d'expédition: 0,00€
Total: 11,19€
Méthode de paiement
Payé sur 3 sept. 2025
Détail de l'article
Lampe de bureau LED pliante
18,50€ x1
Boutique Lumière Store
"""


def _doc(texte: str) -> Document:
    return decoupage.decouper(texte).documents[0]


def capture_avec_photo(chemin: Path) -> Path:
    """Capture où la « photo du produit », à gauche, laisse des lettres parasites sur la ligne du nom."""
    import pymupdf
    document = pymupdf.open()
    lignes = CAPTURE_VENTILATEURS.strip("\n").splitlines()
    page = document.new_page(width=390, height=60 + 30 * len(lignes))
    options = {"fontname": "arial", "fontfile": POLICE} if Path(POLICE).is_file() else {"fontname": "helv"}
    y = 40
    for ligne in lignes:
        dans_article = ligne.startswith(("Montage", "V3 W", "37,07", "Boutique"))
        page.insert_text((150 if dans_article else 20, y), ligne, fontsize=13 if dans_article else 15, **options)
        if ligne.startswith(("Montage", "V3 W")):
            page.insert_text((20, y), "Pme _ -<<S", fontsize=15, **options)       # la « photo »
        y += 30
    page.get_pixmap(dpi=220).save(str(chemin))
    document.close()
    return chemin


# --- Contrôle du total au centime -------------------------------------------------------------

def test_ecart_d_un_centime_jamais_coche():
    e = Extraction(magasin="Boulanger", total=10.01)
    doc = Document("facture", [1], "", e, articles=[Article("Câble HDMI", 1, 10.0)])
    assert not doc.coherent and "✓" not in doc.explication_total() and "écart 0,01" in doc.explication_total()
    juste = Document("facture", [1], "", Extraction(magasin="Boulanger", total=10.0),
                     articles=[Article("Câble HDMI", 1, 10.0)])
    assert juste.coherent and juste.explication_total().endswith("= total de la facture 10,00\xa0€ ✓")


def test_capture_ventilateurs_port_0_02_corrige_en_0_00():
    doc = _doc(CAPTURE_VENTILATEURS)
    assert doc.extraction.date == date(2025, 10, 1) and doc.extraction.numero_commande == "3012345678909012"
    assert doc.coherent and doc.port == 0.0 and doc.corrections == {"port": (0.02, 0.0, "port")}
    texte = doc.explication_total()                       # mêmes valeurs que les champs Port, Rabais, Total
    assert "(2 × 37,07\xa0€)" in texte and "61,82\xa0€ ✓" in texte and "0,02" not in texte
    a = doc.articles[0]
    assert (a.quantite, a.prix_unitaire, a.prix) == (2, 37.07, 74.14)       # 2 × 37,07 = prix avant remise
    assert decoupage.repartir(doc.articles, doc.port, doc.remise) == [-12.32]  # prix payé 61,82 €
    assert doc.extraction.moyen_paiement == "Apple Pay"
    assert doc.extraction.magasin == "Boutique Vent Calme (AliExpress)"
    assert "port de quelques centimes" in doc.note_corrections()


def test_sans_ecart_ni_correction_quand_le_port_est_compte():
    texte = CAPTURE_VENTILATEURS.replace("Total: 61,82€", "Total: 61,84€").replace("EUR 61.82", "EUR 61.84")
    doc = _doc(texte)
    assert doc.coherent and doc.port == 0.02 and doc.corrections == {}


def test_plusieurs_solutions_aucune_choisie_et_a_verifier(db):
    doc = _doc(CAPTURE_AMBIGUE)
    assert not doc.coherent and doc.corrections == {} and len(doc.possibles) == 2
    evaluation = automatique.evaluer_document(db, lecture.Lecture(doc.texte, "ocr", 1), doc, "x")
    raisons = dict(evaluation.raisons)
    assert "total" in evaluation.douteux and "Plusieurs corrections possibles" in raisons["total"]
    assert "rabais 7,31" in raisons["total"] and "total payé 17,19" in raisons["total"]


def test_deux_montants_mal_lus_une_seule_solution():
    # Comme sur une vraie capture : sous-total mal lu (« 74,74 » pour 74,14) et port de 0,01 € pas compté.
    texte = CAPTURE_PROPRE.replace("Sous-total: 74,14€", "Sous-total: 74,74€").replace(
        "Frais d'expédition: 0,00€", "Frais d'expédition: 0,01€")
    doc = _doc(texte)
    assert doc.coherent and doc.sous_total == 74.14 and doc.port == 0.0


def test_chiffre_retrouve_indique_comment():
    doc = _doc(CAPTURE_VENTILATEURS)
    assert automatique.chiffres_absents(doc) == []
    assert doc.confirmations["74,14\xa0€"] == "lu sur le document"
    texte = CAPTURE_VENTILATEURS.replace("Sous-total: 74,14€\n", "")             # 74,14 n'est écrit nulle part
    doc = _doc(texte)
    assert automatique.chiffres_absents(doc) == []
    assert doc.confirmations["74,14\xa0€"] == "2 × 37,07\xa0€ lus sur le document"
    doc.texte = doc.texte.replace("37,07", "37,O7")
    doc.relectures = ["Sous-total : 74,14€"]
    assert automatique.chiffres_absents(doc) == []
    assert doc.confirmations["74,14\xa0€"] == "confirmé par la relecture agrandie"


# --- Noms des articles ------------------------------------------------------------------------

@pytest.mark.parametrize("brut, propre", [
    ("le Ventilateur AR _ -<<S V3 W 3in1 Other, A-RGB, CHINA", "Ventilateur AR V3 W 3in1 Other, A-RGB, CHINA"),
    ("ait ÿ@ Anime attaque sur Titan Eren Jaege Î ; v", "Anime attaque sur Titan Eren Jaege"),
    ("sos ve re _ Big Save 7541 pièces UCS le grand", "Big Save 7541 pièces UCS le grand"),
    ("vos VEVOR - gaufrier à bulles d'œufs", "VEVOR - gaufrier à bulles d'œufs"),
    ("“Ass ; _ ~", ""), ("w FT ;,", "")])
def test_nettoyage_des_noms(brut, propre):
    assert resume_commande.nettoyer_nom(brut) == propre


def test_noms_et_vendeur_relus_sans_la_photo(tmp_path):
    chemin = capture_avec_photo(tmp_path / "photo.png")
    lu = lecture.lire_fichier(chemin)
    doc = _doc(lu.texte)
    relue = lecture.relire_capture(chemin, montants=False)
    resume_commande.appliquer_relecture(doc, relue.articles)
    nom = doc.articles[0].nom
    assert nom.startswith("Montage Réversible Ventilateur AR") and not re.search(r"Pme|<|_", nom)
    assert doc.extraction.magasin == "Boutique Vent Calme (AliExpress)"


def test_nom_illisible_vide_en_orange_et_a_saisir(appli, ctx, fenetre, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ui_decoupage, "confirmer", lambda *a, **k: True)
    texte = CAPTURE_PROPRE.replace("Montage Réversible Ventilateur AR\nV3 W 3in1,Other,A-RGB,CHINA\n", "~ _ ;\n")
    texte = texte.replace("37,07€ x2", "w FT ;, 37,07€ x2")
    doc = _doc(texte)
    assert doc.articles[0].nom == "" and doc.articles[0].illisible
    raisons = dict(automatique.evaluer_document(ctx.db, lecture.Lecture(texte, "ocr", 1), doc, "i").raisons)
    assert "illisible" in raisons["nom"]
    page = PageDecoupage(None, ctx, capture_png(tmp_path / "i.png", texte), lecture.Lecture(texte, "texte", 1),
                         decoupage.decouper(texte), "")
    page.ouvrir()
    assert "illisible" in page.verdicts[0].text() and page.cases[0].isChecked()
    assert page.tableau.item(0, NOM).background().color().red() == 240                # case orange
    page._valider()
    assert achats.lister(ctx.db) == [] and "illisible" in page.message.text()       # rien d'inventé
    page.tableau.item(0, NOM).setText("Ventilateurs ARGB")
    page._valider()
    assert [a["nom"] for a in achats.lister(ctx.db)] == ["2 × Ventilateurs ARGB"]


# --- Même parcours qu'une facture PDF ----------------------------------------------------------

def _creer(appli, ctx, chemin) -> dict:  # noqa: F811
    resultats = []

    def garder(liste):
        resultats.extend(liste)

    ctx.traitement.termine.connect(garder)
    ctx.traitement.deposer([chemin])
    assert fin(appli, ctx, 120)
    ctx.traitement.termine.disconnect(garder)
    return resultats[0]


def test_capture_port_suspect_creee_seule_avec_marqueur_orange(appli, ctx, fenetre, tmp_path):  # noqa: F811
    r = _creer(appli, ctx, capture_png(tmp_path / "OrderSummary3012345678909012.png", CAPTURE_VENTILATEURS))
    assert r["statut"] == "créé", r
    assert "à confirmer" in r["creation"]["a_confirmer"]
    achat = achats.lister(ctx.db)[0]
    assert (achat["prix_ttc"], achat["prix_unitaire"], achat["quantite"]) == (61.82, 37.07, 2)
    assert "Frais de port corrigé automatiquement" in achat["montants_a_confirmer"]
    assert achat["date_achat"] == "2025-10-01" and achat["moyen_paiement"] == "Apple Pay"
    assert achat["reception_a_confirmer"] == 1                                 # livraison à compléter
    toast = toasts(fenetre)[-1]
    assert "à confirmer" in toast.texte.text() and "Annuler" in toast.actions and "Date de livraison" in toast.actions
    fiche = DialogueAchat(fenetre, ctx, achat["id"])
    fiche.ouvrir()
    assert fiche.ligne_montants.isVisible() and "à confirmer" in fiche.note_montants.text()
    fiche.b_montants_ok.click()
    fiche._enregistrer()
    assert ctx.db.lire("achats", achat["id"])["montants_a_confirmer"] is None        # confirmé : plus orange


def test_capture_ambigue_ecran_de_decoupage_coche(appli, ctx, fenetre, tmp_path):  # noqa: F811
    vu = {}

    def regarder(page):
        vu.update(coche=page.cases[0].isChecked(), verdict=page.verdicts[0].text(),
                  modifiables=page.remises[0].isEnabled() and page.totaux[0].isEnabled())
        page.reject()

    minuteur = quand_page(regarder, PageDecoupage)  # noqa: F841
    r = _creer(appli, ctx, capture_png(tmp_path / "ambigue.png", CAPTURE_AMBIGUE))
    assert r["statut"] == "à vérifier" and attendre(appli, lambda: "coche" in vu, 30)
    assert vu["coche"] and vu["modifiables"] and "Plusieurs corrections possibles" in vu["verdict"]


def test_image_propre_fiche_identique_a_une_facture_pdf_amazon(appli, ctx, fenetre, tmp_path):  # noqa: F811
    r_image = _creer(appli, ctx, capture_png(tmp_path / "propre.png", CAPTURE_PROPRE))
    r_pdf = _creer(appli, ctx, pdf_depuis_texte(tmp_path / "amazon.pdf", ff.AMAZON))
    assert r_image["statut"] == r_pdf["statut"] == "créé"
    image = next(a for a in achats.lister(ctx.db) if "Ventilateur" in a["nom"])
    pdf = next(a for a in achats.lister(ctx.db) if a["id"] != image["id"])
    assert image["montants_a_confirmer"] is None and image["numero_commande"] == "3012345678909012"

    def apercu(achat_id):
        fiche = DialogueAchat(fenetre, ctx, achat_id)
        fiche.ouvrir()
        onglets = fiche.onglets
        textes = sorted(b.text() for b in fiche.findChildren(QPushButton) if b.text())
        champs = (fiche.numero_commande.text(), fiche.magasin.currentText(), fiche.paiement.currentText(),
                  fiche.prix.valeur(), fiche.date_achat.valeur())
        fiche.reject()
        return [onglets.tabText(i) for i in range(onglets.count())], textes, champs

    onglets_i, boutons_i, champs_i = apercu(image["id"])
    onglets_p, boutons_p, _ = apercu(pdf["id"])
    assert onglets_i == onglets_p and "Photos et factures" in onglets_i and "Valeur" not in onglets_i  # onglet retiré
    assert boutons_i == boutons_p and "Annuler la création automatique" in boutons_i
    assert champs_i == ("3012345678909012", "Boutique Vent Calme (AliExpress)", "Apple Pay", 61.82, "2025-10-01")
    assert len(achats.factures_liees(ctx.db, image["id"])) == 1                      # l'image reste jointe


def test_meme_contenu_en_pdf_et_en_image_meme_resultat(appli, ctx, fenetre, tmp_path):  # noqa: F811
    champs = ("nom", "quantite", "prix_unitaire", "prix_ttc", "part_frais", "date_achat", "date_reception",
              "magasin", "moyen_paiement", "numero_commande", "reception_a_confirmer", "montants_a_confirmer")
    r = _creer(appli, ctx, capture_png(tmp_path / "image.png", CAPTURE_VENTILATEURS))
    assert r["statut"] == "créé"
    image = {c: achats.lister(ctx.db)[0][c] for c in champs}
    automatique.annuler(ctx.db, r["creation"]["id"])
    r = _creer(appli, ctx, pdf_depuis_texte(tmp_path / "meme.pdf", CAPTURE_VENTILATEURS))
    assert r["statut"] == "créé"
    assert {c: achats.lister(ctx.db)[0][c] for c in champs} == image


# --- Catégorie suggérée par l'IA locale -----------------------------------------------------------

class _IA:
    """IA locale de test : lance le travail tout de suite avec un faux client."""

    def __init__(self, client):
        self.client = client
        self.client.reglages = type("R", (), {"corrections": 2})()

    def en_cours(self):
        return False

    def fonction_active(self, cle):
        return True, ""

    def lancer(self, fonction, travail, quand_fini, si_echec=None, texte=""):
        quand_fini(travail(self.client, lambda *a: None))
        return True


def test_categorie_suggeree_par_l_ia_a_valider(appli, ctx, fenetre, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ui_decoupage, "confirmer", lambda *a, **k: True)
    reponse = {"nom_court": None, "marque": None, "modele": None, "categorie": "Composants PC",
               "raison": "ventilateurs de boîtier", "sur": {"categorie": True}}
    monkeypatch.setattr(ctx, "ia", _IA(FauxClient(reponse)))
    texte = CAPTURE_PROPRE.replace("Montage Réversible Ventilateur AR", "Montage Réversible Hélice AR")
    page = PageDecoupage(None, ctx, capture_png(tmp_path / "c.png", texte), lecture.Lecture(texte, "texte", 1),
                         decoupage.decouper(texte), "")
    page.ouvrir()
    assert attendre(appli, lambda: page.documents[0].articles[0].categorie_suggeree == "IA", 10)
    choix = page.tableau.cellWidget(0, ui_decoupage.CATEGORIE)
    assert choix.currentText() == "Composants PC" and "suggérée par l'IA locale" in choix.toolTip()
    assert "Catégorie suggérée par l'IA locale" in page.verdicts[0].text()
    assert achats.lister(ctx.db) == []                                  # rien d'enregistré avant validation
    page._valider()
    assert achats.lister(ctx.db)[0]["categorie"] == "Composants PC"
