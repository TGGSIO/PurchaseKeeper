"""Version 1.7 (fin) : résumés de commande AliExpress (captures d'écran FICTIVES, d'après le modèle demandé :
commande 3012345678901234 du 14 nov. 2024, sous-total 68,39 €, rabais 10,56 €, port 0 €, total 57,83 €, Apple Pay,
« Voiture RC7 briques » de « Boutique Lutin blocs jouets ») ; désignations longues et lots. Dossier de test."""

import json
import os
from datetime import date

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from conftest import creer_achat  # noqa: E402
from test_factures_1_7 import FauxClient  # noqa: E402
from test_interface import appli, attendre, ctx  # noqa: E402, F401 - fixtures partagées
from test_interface_1_4 import fenetre, fin, toasts  # noqa: E402, F401

from inventaire import achats  # noqa: E402
from inventaire.factures import automatique, commandes, decoupage, lecture, resume_commande  # noqa: E402
from inventaire.factures.commandes import Commun  # noqa: E402
from inventaire.factures.extraction import extraire  # noqa: E402
from inventaire.ia import enrichissement  # noqa: E402
from inventaire.ia import resume_commande as ia_resume  # noqa: E402
from inventaire.simulateurs.factures_exemples import (CAPTURE_ALIEXPRESS_PAIEMENT,  # noqa: E402
                                                      CAPTURE_ALIEXPRESS_RESUME, capture_png)
from inventaire.ui.hote import hote  # noqa: E402

CAPTURES = [CAPTURE_ALIEXPRESS_RESUME, CAPTURE_ALIEXPRESS_PAIEMENT]


def verifier_voiture(r: resume_commande.Resume) -> None:
    assert r.numero == "3012345678901234" and r.date_commande == date(2024, 11, 14)
    assert r.vendeur == "Boutique Lutin blocs jouets" and r.marketplace == "AliExpress"
    assert [(a.nom, a.quantite, a.prix_unitaire) for a in r.articles] == [("Voiture RC7 briques", 1, 68.39)]
    assert (r.sous_total, r.rabais, r.port, r.total, r.paiement) == (68.39, 10.56, 0.0, 57.83, "Apple Pay")
    assert r.coherent and r.date_livraison is None


# --- Lecture et regroupement -----------------------------------------------------------------

def test_deux_captures_d_une_meme_commande_regroupees_et_fusionnees():
    assert all(resume_commande.est_resume(t) for t in CAPTURES)
    resumes = [resume_commande.lire(t) for t in CAPTURES]
    assert resumes[0].numero == "" and resumes[1].numero == "3012345678901234"     # le numéro n'est que sur la 2e
    assert resume_commande.regrouper(resumes) == [[0, 1]]
    verifier_voiture(resume_commande.fusionner(resumes))


def test_vraies_captures_png_lues_par_ocr(tmp_path):
    textes = [lecture.lire_fichier(capture_png(tmp_path / f"c{i}.png", t)).texte for i, t in enumerate(CAPTURES)]
    assert all(resume_commande.est_resume(t) for t in textes)
    verifier_voiture(resume_commande.fusionner([resume_commande.lire(t) for t in textes]))
    analyse = decoupage.decouper(lecture.SEPARATEUR_PAGES.join(textes))
    doc = analyse.documents[0]
    assert doc.nature == "justificatif" and analyse.multiple and len(doc.articles) == 1     # compté une seule fois
    assert doc.libelle().startswith("Justificatif d'achat (pas une facture TVA) · commande 3012345678901234")


def test_une_facture_n_est_jamais_prise_pour_un_resume():
    import fausses_factures as ff
    for texte in (ff.AMAZON, ff.LDLC, ff.CDISCOUNT, ff.DARTY, ff.BOULANGER_AVEC_AVOIR):
        assert not resume_commande.est_resume(texte)


def test_justificatif_rabais_reparti_dates_a_confirmer(db, tmp_path):
    chemins = [capture_png(tmp_path / f"capture{i}.png", t) for i, t in enumerate(CAPTURES)]
    doc = resume_commande.vers_document(resume_commande.fusionner([resume_commande.lire(t) for t in CAPTURES]))
    assert doc.coherent and "− rabais 10,56" in doc.explication_total() and "total payé 57,83\xa0€ ✓" in doc.explication_total()
    r = commandes.enregistrer_documents(db, chemins[1], [doc], Commun(magasin=doc.extraction.magasin,
                                        moyen_paiement="Apple Pay", en_ligne=True), pieces_jointes=[chemins[0]])
    achat = achats.lire(db, r.achat_ids[0])
    assert achat["magasin"] == "Boutique Lutin blocs jouets (AliExpress)"                 # le vendeur, pas AliExpress seul
    assert (achat["prix_unitaire"], achat["prix_ttc"], achat["part_frais"]) == (68.39, 57.83, -10.56)   # rabais réparti
    assert achat["date_achat"] == "2024-11-14" and achat["date_reception"] == "2024-11-14"
    assert achat["reception_a_confirmer"] == 1 and achats.garantie(achat).debut == date(2024, 11, 14)
    assert achat["moyen_paiement"] == "Apple Pay" and achat["numero_commande"] == "3012345678901234"
    pieces = achats.factures_liees(db, r.achat_ids[0])
    assert [p["nature"] for p in pieces] == ["justificatif", "justificatif"] and len({p["fichier"] for p in pieces}) == 2
    assert commandes.lister(db)[0]["total"] == 57.83                      # la capture jointe ne compte pas deux fois
    # Anti-doublon par numéro de commande.
    assert "3012345678901234 est déjà importée" in commandes.doublon(db, doc)


def test_capture_glissee_plus_tard_complete_la_commande(db, tmp_path):
    doc = resume_commande.vers_document(resume_commande.fusionner([resume_commande.lire(t) for t in CAPTURES]))
    r = commandes.enregistrer_documents(db, capture_png(tmp_path / "a.png", CAPTURES[1]), [doc],
                                        Commun(magasin=doc.extraction.magasin, en_ligne=True))
    livree = CAPTURE_ALIEXPRESS_PAIEMENT.replace("Moyen de paiement : Apple Pay", "Livrée le : 22 nov. 2024")
    plus_tard = resume_commande.vers_document(resume_commande.lire(livree))
    assert plus_tard.date_livraison == date(2024, 11, 22)
    fait = commandes.completer_commande(db, plus_tard, capture_png(tmp_path / "livraison.png", livree))
    assert "date de livraison" in fait and "moyen de paiement" not in fait
    achat = db.lire("achats", r.achat_ids[0])
    assert achat["date_reception"] == "2024-11-22" and achat["reception_a_confirmer"] == 0
    assert len(achats.factures_liees(db, r.achat_ids[0])) == 2 and len(achats.lister(db)) == 1


def test_controles_total_faux_et_numero_manquant(db):
    faux = CAPTURE_ALIEXPRESS_RESUME.replace("Rabais -10,56€", "Rabais -12,56€")
    doc = resume_commande.vers_document(resume_commande.fusionner(
        [resume_commande.lire(faux), resume_commande.lire(CAPTURE_ALIEXPRESS_PAIEMENT)]))
    lu = lecture.Lecture(doc.texte, "ocr", 2)
    evaluation = automatique.evaluer_document(db, lu, doc, "x")
    assert evaluation.douteux == {"total", "chiffres"} or evaluation.douteux == {"total"}
    assert "total payé" in dict(evaluation.raisons)["total"]
    seul = resume_commande.vers_document(resume_commande.lire(CAPTURE_ALIEXPRESS_RESUME))
    raisons = dict(automatique.evaluer_document(db, lecture.Lecture(seul.texte, "ocr", 1), seul, "y").raisons)
    assert "numéro de commande introuvable" in raisons["commande"]


# --- IA locale : propose, le code vérifie (2 corrections au plus) ---------------------------

def _reponse(vendeur="Boutique Lutin blocs jouets", total=57.83, rabais=10.56):
    return {"numero_commande": "3012345678901234", "date_commande": "14/11/2024", "date_livraison": None,
            "vendeur": vendeur, "articles": [{"nom": "Voiture RC7 briques", "quantite": 1, "prix_unitaire": 68.39}],
            "sous_total": 68.39, "rabais": rabais, "frais_expedition": 0, "total": total, "moyen_paiement": "Apple Pay"}


def test_lecture_par_l_ia_corrigee_puis_verifiee():
    texte = "\f".join(CAPTURES)
    client = FauxClient(_reponse(vendeur="AliExpress", total=59.83), _reponse())    # 1re réponse fausse
    resume, erreurs = ia_resume.lire(client, [b"image"], texte)
    assert client.appels == 2 and erreurs == []
    verifier_voiture(resume)


def test_ia_toujours_fausse_valeurs_ecartees_apres_2_corrections():
    texte = "\f".join(CAPTURES)
    client = FauxClient(_reponse(vendeur="Magasin inventé", total=99.99, rabais=3.0))
    resume, erreurs = ia_resume.lire(client, [b"image"], texte)
    assert client.appels == 3 and erreurs
    assert resume.vendeur == "" and resume.total is None                        # rien de faux n'est gardé
    regles = resume_commande.lire(CAPTURE_ALIEXPRESS_RESUME)                     # sans numéro ni date
    complete = ia_resume.completer(regles, resume)
    assert complete.numero == "3012345678901234" and complete.total == 57.83   # l'IA complète, les règles priment


# --- De bout en bout dans l'appli ------------------------------------------------------------

def test_deux_captures_glissees_ensemble_un_seul_achat(appli, ctx, fenetre, tmp_path):  # noqa: F811
    chemins = [capture_png(tmp_path / "resume.png", CAPTURES[0]), capture_png(tmp_path / "paiement.png", CAPTURES[1])]
    resultats = []
    ctx.traitement.termine.connect(resultats.extend)
    ctx.traitement.deposer(chemins)
    assert fin(appli, ctx, 120)
    assert [r["statut"] for r in resultats] == ["créé"], resultats
    liste = achats.lister(ctx.db)
    assert len(liste) == 1 and liste[0]["prix_ttc"] == 57.83 and liste[0]["reception_a_confirmer"] == 1
    toast = toasts(fenetre)[-1]
    assert "justificatif d'achat" in toast.texte.text() and "livraison à compléter" in toast.texte.text()
    assert "Date de livraison" in toast.actions                    # demandée dans la fenêtre
    assert len(achats.factures_liees(ctx.db, liste[0]["id"])) == 2              # les 2 captures gardées
    ctx.traitement.deposer([capture_png(tmp_path / "encore.png", CAPTURES[1])])
    assert fin(appli, ctx, 60)
    assert len(achats.lister(ctx.db)) == 1                                      # rien en double


# --- Désignations longues et lots ------------------------------------------------------------

BRICO = """BRICO DEPOT
FACTURE N° BD-2026-0042
Date : 05/11/2026
Désignation   Qté   P.U. TTC   Total TTC
Coffret de 30 emboîtements, lot de 30   1   19,90   19,90
Perceuse à percussion Bosch PSB 1800 LI-2 avec 2 batteries 18 V 2,5 Ah, chargeur et
coffret de transport, garantie 2 ans   1   189,00   189,00
Lot de 2 piles 1,50 V LR6   3   4,50   13,50
Total TTC   222,40 €
"""


def test_designations_longues_et_chiffres_gardees_entieres():
    lignes = [(l.nom, l.quantite, l.prix) for l in extraire(BRICO).lignes]
    assert lignes == [
        ("Coffret de 30 emboîtements, lot de 30", 1, 19.9),
        ("Perceuse à percussion Bosch PSB 1800 LI-2 avec 2 batteries 18 V 2,5 Ah, chargeur et coffret de "
         "transport, garantie 2 ans", 1, 189.0),
        ("Lot de 2 piles 1,50 V LR6", 3, 13.5)]                    # « 1,50 V » n'est pas un prix
    long = "Câble " + "très " * 40 + "long"
    assert extraire(f"Total TTC 9,99\n{long}   1   9,99\nTotal 9,99").lignes[0].nom == long   # plus de coupure à 120


def test_quantite_achetee_et_pieces_par_lot_separees(db):
    titre = "Coffret de 30 emboîtements, lot de 30"
    assert enrichissement.quantite_du_titre(titre) == 30 and not enrichissement.objets_separables(titre)
    ident = creer_achat(db, titre, 19.9, titre_facture=titre, quantite=2)
    enrichissement.completer_sans_ia(db, ident)
    achat = achats.lire(db, ident)
    assert (achat["nom"], achat["quantite"], achat["lot"]) == (titre, 2, 30)      # 2 coffrets de 30 pièces
    db.definir_param("lots_mode", "objets")                                       # « une fiche par objet »
    coffret = creer_achat(db, titre, 19.9, titre_facture=titre)
    enrichissement.completer_sans_ia(db, coffret)
    assert len(achats.lister(db)) == 2                                            # un coffret n'est jamais éclaté
    # Le nom court proposé par l'IA ne peut pas perdre le nombre de pièces.
    _, erreurs = enrichissement.analyser({"nom_court": "Coffret emboîtements"}, ident, titre, [])
    assert erreurs and "nombre de pièces" in erreurs[0].message
    propositions, erreurs = enrichissement.analyser({"nom_court": "Coffret emboîtements (lot de 30)"}, ident, titre, [])
    assert not erreurs and propositions[0].valeur == "Coffret emboîtements (lot de 30)"


def test_lot_visible_dans_la_fiche(appli, ctx, fenetre):  # noqa: F811
    from inventaire.ui.dialogues import DialogueAchat
    ident = creer_achat(ctx.db, "Coffret de 30 emboîtements, lot de 30", 19.9, quantite=2, lot=30)
    fiche = DialogueAchat(fenetre, ctx, ident)
    fiche.ouvrir()
    assert fiche.quantite.valeur() == 2 and fiche.lot.valeur() == 30
    fiche.lot.definir(25)
    fiche._enregistrer()
    assert ctx.db.lire("achats", ident)["lot"] == 25


def test_un_lot_d_objets_distincts_peut_toujours_faire_une_fiche_par_objet(db):
    titre = "Câbles USB-C lot de 3"                                   # réglage « une fiche par objet » de la 1.5
    db.definir_param("lots_mode", "objets")
    ident = creer_achat(db, titre, 15.0, titre_facture=titre)
    db.inserer("creations_auto", {"date": "2026-11-18", "achats": json.dumps([ident]), "statut": "créé"})
    enrichissement.completer_sans_ia(db, ident, creation_id=db.valeur("SELECT MAX(id) FROM creations_auto"))
    assert len(achats.lister(db)) == 3
