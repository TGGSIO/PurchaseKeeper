"""Version 1.7 : factures à plusieurs articles, plusieurs factures (ou facture + avoir) dans un même fichier.

Cas demandés (factures fictives, dans fausses_factures.py) : Amazon 3 articles ; PDF de 2 factures pour une même
commande (envois différés) ; facture avec avoir (retour partiel) ; port et remise ; facture sur plusieurs pages ;
même facture importée deux fois ; quantité 3 pour un même article. Tout dans un dossier de test."""

import json
import sqlite3
from datetime import date
from pathlib import Path

import pymupdf
import pytest

import fausses_factures as ff
from conftest import creer_achat

from inventaire import achats, chemins, regles
from inventaire.base import MIGRATIONS, SCHEMA, Base
from inventaire.factures import automatique, commandes, decoupage, enregistrement, lecture
from inventaire.factures.commandes import Commun
from inventaire.factures.enregistrement import LigneSaisie, Saisie
from inventaire.ia import decoupage as ia_decoupage

from inventaire.simulateurs.factures_exemples import pdf_depuis_texte  # noqa: E402

AUJOURD_HUI = date(2026, 11, 17)


def analyser(texte: str) -> decoupage.Analyse:
    return decoupage.decouper(texte, AUJOURD_HUI)


def enregistrer(db, texte: str, tmp_path: Path, nom: str = "facture.pdf"):
    chemin = pdf_depuis_texte(tmp_path / nom, texte)
    analyse = analyser(texte)
    e = analyse.documents[0].extraction
    commun = Commun(magasin=e.magasin, site=e.site, moyen_paiement=e.moyen_paiement, en_ligne=e.en_ligne)
    return analyse, commandes.enregistrer_documents(db, chemin, analyse.documents, commun, nom)


# --- 1. Détection : combien de factures, combien d'articles ---------------------------------

def test_detection_des_cas_demandes():
    a = analyser(ff.AMAZON_TROIS_ARTICLES)
    assert (len(a.documents), a.nombre_articles) == (1, 3) and a.documents[0].coherent

    for texte in (ff.AMAZON_DEUX_ENVOIS, ff.AMAZON_DEUX_SUR_UNE_PAGE):       # 2 pages, ou 2 factures sur 1 page
        a = analyser(texte)
        assert [d.numero for d in a.documents] == ["FR1ENVOI0001A", "FR1ENVOI0002B"]
        assert [len(d.articles) for d in a.documents] == [2, 1] and all(d.coherent for d in a.documents)
        assert {d.extraction.numero_commande for d in a.documents} == {"171-2223334-4455566"}
        assert list(a.commandes()) == ["171-2223334-4455566"]
    assert [d.pages for d in analyser(ff.AMAZON_DEUX_ENVOIS).documents] == [[1], [2]]

    a = analyser(ff.BOULANGER_AVEC_AVOIR)
    assert [d.nature for d in a.documents] == ["facture", "avoir"]
    assert a.documents[1].numero == "AV2026-004471" and a.documents[1].total == 129.99
    assert [x.nom for x in a.documents[1].articles] == ["Enceinte JBL Flip 6 bleue"]
    assert a.resume() == "1 facture, 1 avoir, 3 articles, 1 commande"

    d = analyser(ff.CDISCOUNT_PORT_REMISE).documents[0]
    assert (d.somme, d.port, d.remise, d.total) == (274.99, 4.99, 10.0, 269.98) and d.coherent
    assert "+ port 4,99" in d.explication_total() and "− remise 10,00" in d.explication_total()

    a = analyser(ff.MATERIEL_DEUX_PAGES)                                     # une facture sur 2 pages
    assert len(a.documents) == 1 and a.documents[0].pages == [1, 2] and a.nombre_articles == 4

    ampoule = analyser(ff.LEROY_QUANTITE_TROIS).documents[0].articles[0]
    assert (ampoule.quantite, ampoule.prix_unitaire, ampoule.prix) == (3, 6.9, 20.7)


def test_anciennes_factures_toujours_lues_comme_une_seule():
    for texte in (ff.AMAZON, ff.LDLC, ff.FNAC_TICKET, ff.DARTY, ff.VELO, ff.CDISCOUNT, ff.DECATHLON, ff.LEROY_MERLIN):
        a = analyser(texte)
        assert len(a.documents) == 1 and not a.multiple and a.documents[0].coherent, texte[:30]
    # Le « Reçu de commande » AliExpress (sans facture) est un justificatif d'achat, plus une facture.
    a = analyser(ff.ALIEXPRESS)
    assert [d.nature for d in a.documents] == ["justificatif"] and a.documents[0].coherent


def test_vrais_pdf_de_plusieurs_pages(tmp_path):
    lu = lecture.lire_fichier(pdf_depuis_texte(tmp_path / "envois.pdf", ff.AMAZON_DEUX_ENVOIS))
    a = decoupage.decouper(lu.texte, AUJOURD_HUI)
    assert lu.pages == 2 and len(a.documents) == 2 and a.documents[1].pages == [2]
    assert [d.total for d in a.documents] == [139.98, 69.99]
    lu = lecture.lire_fichier(pdf_depuis_texte(tmp_path / "materiel.pdf", ff.MATERIEL_DEUX_PAGES))
    a = decoupage.decouper(lu.texte, AUJOURD_HUI)
    assert len(a.documents) == 1 and a.documents[0].coherent and a.nombre_articles == 4


# --- 2 à 4. Découpage, regroupement, dates propres à chaque article -------------------------

def test_amazon_trois_articles_un_achat_par_article_dans_une_commande(db, tmp_path):
    _, r = enregistrer(db, ff.AMAZON_TROIS_ARTICLES, tmp_path)
    assert len(r.achat_ids) == 3 and len(r.commande_ids) == 1
    lignes = [db.lire("achats", i) for i in r.achat_ids]
    assert {a["commande_id"] for a in lignes} == set(r.commande_ids)
    assert round(sum(a["prix_ttc"] for a in lignes), 2) == 224.96
    assert all(a["date_achat"] == "2026-10-06" and a["date_reception"] == "2026-10-08" for a in lignes)
    facture = db.lire("factures", r.facture_id)
    assert facture["nature"] == "facture" and facture["signature"] and facture["commande_id"] == r.commande_ids[0]
    groupe = commandes.lister(db)[0]
    assert groupe["total"] == 224.96 and len(groupe["articles"]) == 3
    assert groupe["commande"]["numero"] == "402-7654321-1234567" and groupe["commande"]["date_commande"] == "2026-10-06"


def test_deux_envois_une_commande_et_des_delais_par_article(db, tmp_path):
    _, r = enregistrer(db, ff.AMAZON_DEUX_ENVOIS, tmp_path)
    assert len(r.facture_ids) == 2 and len(r.commande_ids) == 1 and len(r.achat_ids) == 3
    fichiers = {db.lire("factures", f)["fichier"] for f in r.facture_ids}
    assert len(fichiers) == 1                                        # un seul fichier rangé, partagé
    par_nom = {a["titre_facture"]: a for a in (db.lire("achats", i) for i in r.achat_ids)}
    perceuse, batterie = par_nom["Bosch Perceuse visseuse sans fil 18 V"], par_nom["Makita Batterie 18 V 5 Ah"]
    assert perceuse["date_reception"] == "2026-11-04" and batterie["date_reception"] == "2026-11-12"
    # Délai de retour (14 jours) et garantie : calculés à partir de la réception de CHAQUE article.
    assert regles.fin_retractation(perceuse["date_reception"]) == date(2026, 11, 18)
    assert regles.fin_retractation(batterie["date_reception"]) == date(2026, 11, 26)
    assert achats.garantie(batterie).debut == date(2026, 11, 12)
    assert commandes.lister(db)[0]["total"] == 209.97


def test_envoi_differe_importe_plus_tard_rejoint_la_commande(db, tmp_path):
    _, premier = enregistrer(db, ff._ENVOI_1, tmp_path, "envoi1.pdf")
    second_doc = analyser(ff._ENVOI_2).documents[0]
    assert commandes.doublon(db, second_doc) == ""                   # autre facture : pas un doublon
    _, second = enregistrer(db, ff._ENVOI_2, tmp_path, "envoi2.pdf")
    assert second.commande_ids == premier.commande_ids and second.commandes_creees == []
    assert db.valeur("SELECT COUNT(*) FROM commandes") == 1
    assert len(commandes.lister(db)[0]["factures"]) == 2


def test_facture_avec_avoir_retour_partiel(db, tmp_path):
    _, r = enregistrer(db, ff.BOULANGER_AVEC_AVOIR, tmp_path)
    assert len(r.achat_ids) == 3                                      # l'avoir ne crée pas d'objet
    par_nom = {a["titre_facture"]: a for a in (db.lire("achats", i) for i in r.achat_ids)}
    enceinte = par_nom["Enceinte JBL Flip 6 bleue"]
    assert enceinte["retour_statut"] == "rembourse" and enceinte["retour_montant"] == 129.99
    assert enceinte["retour_date_remboursement"] == "2026-09-20"
    assert par_nom["Casque Sony WH-CH720N noir"]["retour_statut"] == ""
    groupe = commandes.lister(db)[0]
    assert [f["nature"] for f in groupe["factures"]] == ["facture", "avoir"] and groupe["total"] == 109.98
    assert r.retours and r.avoirs_non_rattaches == []


def test_port_et_remise_repartis_sur_les_articles(db, tmp_path):
    _, r = enregistrer(db, ff.CDISCOUNT_PORT_REMISE, tmp_path)
    aspirateur, filtres = (db.lire("achats", i) for i in r.achat_ids)
    assert round(aspirateur["prix_ttc"] + filtres["prix_ttc"], 2) == 269.98       # = ce qui a été payé
    assert round(aspirateur["part_frais"] + filtres["part_frais"], 2) == -5.01    # port 4,99 − remise 10,00
    assert aspirateur["prix_unitaire"] == 249.99 and filtres["prix_unitaire"] == 12.5 and filtres["quantite"] == 2
    groupe = commandes.lister(db)[0]
    assert (groupe["port"], groupe["remise"], groupe["total"]) == (4.99, 10.0, 269.98)
    assert not any("port" in (a["nom"] or "").lower() for a in achats.lister(db))   # le port n'est pas un objet


def test_quantite_trois_pour_un_meme_article(db, tmp_path):
    _, r = enregistrer(db, ff.LEROY_QUANTITE_TROIS, tmp_path)
    ampoules = db.lire("achats", r.achat_ids[0])
    assert ampoules["nom"] == "3 × Ampoule LED Philips E27 806 lm" and ampoules["quantite"] == 3
    assert (ampoules["prix_unitaire"], ampoules["prix_ttc"]) == (6.9, 20.7)


# --- 5. Vérification du total ---------------------------------------------------------------

def test_total_faux_marque_a_verifier_sans_rien_ecrire(db):
    lu = lecture.Lecture(ff.CDISCOUNT_PORT_REMISE.replace("269,98", "279,98"), "texte", 1)
    doc = analyser(lu.texte).documents[0]
    evaluation = automatique.evaluer_document(db, lu, doc, "x", AUJOURD_HUI)
    assert evaluation.douteux == {"total"}
    assert "écart 10,00" in evaluation.raisons[0][1]
    assert db.valeur("SELECT COUNT(*) FROM achats") == 0


class FauxClient:
    """Client d'IA de test : rend les réponses prévues, dans l'ordre (la dernière se répète)."""

    def __init__(self, *reponses):
        self.reponses, self.appels = list(reponses), 0

    def json(self, messages, images=None):
        reponse = self.reponses[min(self.appels, len(self.reponses) - 1)]
        self.appels += 1
        return reponse, json.dumps(reponse)


TICKET_AVEC_LIGNE_PIEGE = """\
Darty
Etablissements Darty et Fils SAS - 129 avenue Gallieni 93140 Bondy
FACTURE N° D-2026-4411
Date de facture : 10/10/2026
Désignation   Qté   Prix TTC
Barre de son Sony HT-S100F   1   149,00 €
Télécommande de remplacement Sony   1   19,90 €
TOTAL TTC   168,90 €
"""


def _reponse(lignes, total=168.9):
    def article(nom, montant, phrase):
        return {"nom": nom, "quantite": 1, "prix_unitaire": montant, "montant": montant, "phrase": phrase, "sur": True}
    return {"magasin": {"valeur": "Darty", "phrase": "Darty", "sur": True},
            "date": {"valeur": "10/10/2026", "phrase": "Date de facture : 10/10/2026", "sur": True},
            "total": {"valeur": total, "phrase": "TOTAL TTC   168,90 €", "sur": True},
            "articles": [article(*l) for l in lignes]}


def test_total_corrige_par_l_ia_avec_double_verification():
    doc = analyser(TICKET_AVEC_LIGNE_PIEGE).documents[0]
    if doc.coherent:                       # les règles ont réussi : on simule une ligne manquée
        doc.articles = doc.articles[:1]
    assert not doc.coherent
    barre = ("Barre de son Sony HT-S100F", 149.0, "Barre de son Sony HT-S100F   1   149,00 €")
    telecommande = ("Télécommande de remplacement Sony", 19.9, "Télécommande de remplacement Sony   1   19,90 €")
    inventee = ("Câble optique offert", 25.0, "Câble optique offert 25,00")
    client = FauxClient(_reponse([barre, inventee]), _reponse([barre, telecommande]))   # 1re réponse fausse
    corrige, explication = ia_decoupage.corriger(client, doc, aujourd_hui=AUJOURD_HUI)
    assert corrige is not None and corrige.coherent and corrige.origine == "IA", explication
    assert [a.nom for a in corrige.articles] == [barre[0], telecommande[0]] and client.appels == 2
    assert len(doc.articles) == 1                                    # le document d'origine n'est pas modifié


def test_ia_toujours_fausse_on_s_arrete_a_2_corrections():
    doc = analyser(TICKET_AVEC_LIGNE_PIEGE).documents[0]
    doc.articles = doc.articles[:1]
    inventee = ("Câble optique offert", 19.9, "Câble optique offert 19,90")
    client = FauxClient(_reponse([("Barre de son Sony HT-S100F", 149.0, "Barre de son Sony HT-S100F   1   149,00 €"),
                                  inventee]))
    corrige, explication = ia_decoupage.corriger(client, doc, aujourd_hui=AUJOURD_HUI)
    assert corrige is None and client.appels == 3 and "hésite" in explication


# --- 6. Doublons ----------------------------------------------------------------------------

def test_meme_facture_importee_deux_fois(db, tmp_path):
    _, r = enregistrer(db, ff.AMAZON_TROIS_ARTICLES, tmp_path, "commande.pdf")
    doc = analyser(ff.AMAZON_TROIS_ARTICLES).documents[0]
    assert "déjà importée" in commandes.doublon(db, doc)                 # même numéro de facture
    lu = lecture.Lecture(doc.texte, "texte", 1)
    empreinte = enregistrement.empreinte(tmp_path / "commande.pdf")
    evaluation = automatique.evaluer_document(db, lu, doc, empreinte, AUJOURD_HUI)
    assert evaluation.douteux == {"doublon"} and "déjà été importé" in evaluation.raisons[0][1]
    # Même facture sans son numéro (photo, autre téléchargement) : mêmes articles et même total.
    sans_numero = analyser(ff.AMAZON_TROIS_ARTICLES.replace("Numéro de la facture FR5B8C1D2EFGH", "")).documents[0]
    assert sans_numero.numero == "" and "mêmes articles" in commandes.doublon(db, sans_numero)
    # Une autre facture du même magasin n'est pas un doublon.
    assert commandes.doublon(db, analyser(ff._ENVOI_1).documents[0]) == ""


# --- 7. Création automatique annulable en un clic ---------------------------------------------

def test_creation_automatique_d_un_fichier_a_plusieurs_documents_puis_annulation(db, tmp_path):
    chemin = pdf_depuis_texte(tmp_path / "boulanger.pdf", ff.BOULANGER_AVEC_AVOIR)
    documents = analyser(ff.BOULANGER_AVEC_AVOIR).documents
    creation = automatique.creer_documents(db, chemin, documents, "boulanger.pdf")
    assert len(creation["achat_ids"]) == 3 and len(creation["facture_ids"]) == 2
    assert creation["resume"] == "Boulanger, 109,98\xa0€ (1 facture, 1 avoir, 3 articles)"
    fichier = chemins.absolu(db.lire("factures", creation["facture_id"])["fichier"])
    assert fichier.is_file()
    assert automatique.annuler(db, creation["id"])
    for table in ("achats", "factures", "commandes", "magasins"):
        assert db.valeur(f"SELECT COUNT(*) FROM {table}") == 0, table
    assert not fichier.exists()


def test_supprimer_une_des_factures_garde_le_fichier_partage(db, tmp_path):
    _, r = enregistrer(db, ff.AMAZON_DEUX_ENVOIS, tmp_path)
    fichier = chemins.absolu(db.lire("factures", r.facture_ids[0])["fichier"])
    enregistrement.supprimer_facture(db, r.facture_ids[0])
    assert fichier.is_file()                                         # encore utilisé par la 2e facture
    enregistrement.supprimer_facture(db, r.facture_ids[1])
    assert not fichier.exists()


# --- 8. Anciens achats : pas touchés ; « Ré-analyser cette facture » annulable ------------------

def test_les_achats_d_avant_la_mise_a_jour_ne_sont_pas_touches(tmp_path):
    chemin = tmp_path / "ancienne.db"
    cx = sqlite3.connect(chemin)
    cx.executescript(SCHEMA)
    for numero in range(2, 6):
        cx.executescript(MIGRATIONS[numero])
    cx.execute("PRAGMA user_version = 5")
    cx.execute("INSERT INTO achats (nom, prix_ttc, date_achat, numero_commande, quantite) "
               "VALUES ('Achat Amazon', 224.96, '2026-10-06', '402-7654321-1234567', 1)")
    cx.commit()
    cx.row_factory = sqlite3.Row
    avant = dict(cx.execute("SELECT * FROM achats").fetchone())
    cx.close()
    db = Base(chemin)
    apres = dict(db.un("SELECT * FROM achats"))
    assert {c: apres[c] for c in avant} == avant
    assert apres["commande_id"] is None and db.valeur("SELECT COUNT(*) FROM commandes") == 0
    db.fermer()


def _ancien_import(db, tmp_path) -> tuple[int, int]:
    """Import comme avant la 1.7 : la facture de 3 articles devenue UN seul achat, avec une photo."""
    chemin = pdf_depuis_texte(tmp_path / "ancien.pdf", ff.AMAZON_TROIS_ARTICLES)
    saisie = Saisie(fichier=chemin, magasin="Amazon", date="2026-10-08", numero_facture="FR5B8C1D2EFGH",
                    total=224.96, lignes=[LigneSaisie("Samsung SSD interne 990 PRO 2 To", 1, 149.99)],
                    un_achat_par_ligne=False, nom_achat="Commande Amazon")
    r = enregistrement.enregistrer(db, saisie)
    photo = tmp_path / "photo.png"
    photo.write_bytes(pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 4, 4), False).tobytes("png"))
    achats.ajouter_photo(db, r.achat_ids[0], photo)
    return r.facture_id, r.achat_ids[0]


def test_reanalyser_une_ancienne_facture_puis_annuler(db, tmp_path):
    facture_id, ancien = _ancien_import(db, tmp_path)
    avant = dict(db.lire("achats", ancien))
    analyse = analyser(ff.AMAZON_TROIS_ARTICLES)
    assert commandes.doublon(db, analyse.documents[0], sauf=(facture_id,)) == ""   # sa propre facture ne compte pas
    reanalyse = commandes.reanalyser(db, facture_id, ancien, analyse.documents, Commun(magasin="Amazon"))
    liste = achats.lister(db)
    assert len(liste) == 3 and len({a["commande_id"] for a in liste}) == 1
    reutilise = db.lire("achats", ancien)
    assert reutilise["titre_facture"] == "Samsung SSD interne 990 PRO 2 To" and reutilise["prix_ttc"] == 149.99
    assert len(achats.photos(db, ancien)) == 1                       # la photo reste sur l'achat
    assert commandes.reanalyse_active(db, ancien)["id"] == reanalyse
    assert db.valeur("SELECT COUNT(*) FROM achat_factures WHERE facture_id = ?", (facture_id,)) == 3

    assert commandes.annuler_reanalyse(db, reanalyse)
    retour = dict(db.lire("achats", ancien))
    assert {c: retour[c] for c in avant} == avant                    # exactement comme avant
    assert len(achats.lister(db)) == 1 and db.valeur("SELECT COUNT(*) FROM commandes") == 0
    assert db.valeur("SELECT COUNT(*) FROM achat_factures WHERE facture_id = ?", (facture_id,)) == 1
    assert chemins.absolu(db.lire("factures", facture_id)["fichier"]).is_file()
    assert not commandes.annuler_reanalyse(db, reanalyse)            # déjà annulée


# --- Opérations du tableau de validation ----------------------------------------------------

def test_fusionner_separer_et_repartir():
    a = decoupage.Article("Ampoule LED", 3, 20.7)
    lignes = decoupage.separer(a)
    assert [(l.quantite, l.prix) for l in lignes] == [(1, 6.9), (1, 6.9), (1, 6.9)]
    total = lignes[0]
    for autre in lignes[1:]:
        total = decoupage.fusionner(total, autre)
    assert (total.nom, total.quantite, total.prix) == ("Ampoule LED", 3, 20.7)
    coupee = decoupage.fusionner(decoupage.Article("Câble HDMI 2.1", 1, 9.99), decoupage.Article("2 mètres", 1, None))
    assert coupee.nom == "Câble HDMI 2.1 2 mètres" and coupee.prix == 9.99 and coupee.quantite == 1
    parts = decoupage.repartir([decoupage.Article("a", 1, 100.0), decoupage.Article("b", 1, 50.0)], 4.99, 10.0)
    assert round(sum(parts), 2) == -5.01 and parts[0] == -3.34
    assert pytest.approx(sum(decoupage.separer(decoupage.Article("x", 3, 10.0))[i].prix for i in range(3))) == 10.0


def test_creer_achat_reste_compatible(db):
    ident = creer_achat(db)
    assert db.lire("achats", ident)["commande_id"] is None
