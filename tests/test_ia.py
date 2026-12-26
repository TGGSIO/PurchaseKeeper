"""IA locale : double vérification avec un faux modèle qui invente ou se trompe, boucle de correction
limitée, requêtes en lecture seule pour les questions, textes et bilans dont chaque nombre est vérifié."""

import copy
import json
import sqlite3
from datetime import date

import pytest

from conftest import creer_achat
from fausses_factures import LDLC
from inventaire import achats, chemins
from inventaire.ia import analyses, classement, client as client_ia, documents, factures, questions, textes
from inventaire.ia.client import lire_json
from inventaire.simulateurs.faux_modele import FauxModele, _lire_facture

MARDI = date(2026, 11, 17)


class ClientScripte:
    """Faux client : renvoie, dans l'ordre, les réponses préparées par le test (la dernière se répète)."""

    def __init__(self, *reponses):
        self.reponses = list(reponses)
        self.demandes: list[list[dict]] = []
        self.images = []

    def json(self, messages, images=None):
        self.demandes.append(copy.deepcopy(messages))
        self.images.append(images)
        reponse = self.reponses.pop(0) if len(self.reponses) > 1 else self.reponses[0]
        texte = reponse if isinstance(reponse, str) else json.dumps(reponse, ensure_ascii=False)
        return lire_json(texte), texte


class ClientFaux:
    """Le faux modèle de l'appli (celui de l'essai du .exe), appelé sans passer par le réseau."""

    def __init__(self, modele: FauxModele | None = None):
        self.modele = modele or FauxModele()
        self.appels = 0

    def json(self, messages, images=None):
        self.appels += 1
        texte = self.modele.repondre({"messages": messages})
        return lire_json(texte), texte


def bonne_reponse_ldlc() -> dict:
    return _lire_facture(LDLC, fausse=False)


# --- facture : relecture du texte ---------------------------------------------------------

def test_facture_juste_du_premier_coup_tout_est_vert():
    client = ClientScripte(bonne_reponse_ldlc())
    r = factures.relire_texte(client, LDLC, MARDI)
    assert len(client.demandes) == 1 and r.corrections == 0 and r.erreurs == []
    p = r.propositions
    assert p["total"].valeur == 275.92 and p["total"].statut == "vert" and p["total"].position is not None
    assert p["date"].valeur == "2024-03-12" and p["numero_facture"].valeur == "FA2024031234"
    assert [l["montant"].valeur for l in r.lignes] == [249.95, 19.98]
    assert all(x.statut == "vert" for x in r.toutes())
    debut, fin = p["total"].position
    assert "275,92" in LDLC[debut:fin]                       # « voir où c'est dans la facture »


def test_facture_inventee_puis_corrigee_une_fois():
    fausse = bonne_reponse_ldlc()
    fausse["total"]["valeur"] = 285.92                       # total inventé
    fausse["date"]["valeur"] = "03/12/2024"                  # jour et mois inversés
    client = ClientScripte(fausse, bonne_reponse_ldlc())
    r = factures.relire_texte(client, LDLC, MARDI)
    assert len(client.demandes) == 2 and r.corrections == 1
    correction = client.demandes[1][-1]["content"]
    assert "285,92" in correction and "n'apparaît pas dans le texte" in correction
    assert "jour et mois inversés" in correction and "12/03/2024" in correction
    assert "ne correspond pas à la somme des lignes" in correction
    assert r.propositions["total"].valeur == 275.92 and r.propositions["total"].statut == "vert"
    assert "(corrigé une fois)" in r.propositions["total"].texte_statut


def test_facture_toujours_fausse_arret_apres_2_corrections_et_a_verifier():
    fausse = bonne_reponse_ldlc()
    fausse["total"] = {"valeur": 300.0, "phrase": "Total TTC   300,00 €", "sur": True}
    fausse["date"]["valeur"] = "31/12/2031"
    fausse["articles"][0]["montant"] = 259.95
    client = ClientScripte(fausse)
    r = factures.relire_texte(client, LDLC, MARDI, corrections=2)
    assert len(client.demandes) == 3                         # 1 réponse + 2 corrections, puis on s'arrête
    total, jour = r.propositions["total"], r.propositions["date"]
    assert total.statut == "rouge" and not total.utilisable        # 300 € n'est pas dans la facture : jamais appliqué
    assert jour.statut == "rouge" and "futur" in jour.raison
    assert r.lignes[0]["montant"].statut == "rouge"
    assert r.propositions["numero_facture"].statut == "vert"        # juste à chaque réponse : reste vert
    assert "À VÉRIFIER" in r.lignes[0]["montant"].texte_statut or "non retrouvé" in r.lignes[0]["montant"].texte_statut
    assert r.erreurs and "non retrouvé" in r.message


def test_reglage_du_nombre_de_corrections():
    fausse = bonne_reponse_ldlc()
    fausse["total"]["valeur"] = 300.0
    client = ClientScripte(fausse)
    factures.relire_texte(client, LDLC, MARDI, corrections=0)
    assert len(client.demandes) == 1


def test_le_modele_hesite_ou_repond_n_importe_quoi():
    hesitant = bonne_reponse_ldlc()
    hesitant["total"]["sur"] = False
    client = ClientScripte("Je pense que le total est de 275,92 euros.", hesitant, bonne_reponse_ldlc())
    r = factures.relire_texte(client, LDLC, MARDI)
    assert len(client.demandes) == 3
    assert "pas utilisable" in client.demandes[1][-1]["content"]
    assert "doute" in client.demandes[2][-1]["content"]
    assert r.propositions["total"].statut == "vert"


def test_phrase_source_inventee():
    reponse = bonne_reponse_ldlc()
    reponse["numero_commande"]["phrase"] = "Votre commande porte le numéro 20240312-778899 merci"
    client = ClientScripte(reponse)
    r = factures.relire_texte(client, LDLC, MARDI, corrections=0)
    assert r.propositions["numero_commande"].statut == "orange"
    assert "phrase citée" in r.propositions["numero_commande"].raison


def test_champs_incertains_des_regles():
    from inventaire.factures.extraction import extraire
    assert factures.champs_incertains(extraire(LDLC)) == []
    doutes = factures.champs_incertains(extraire("Merci de votre visite\nTotal 12,00"))
    assert "date" in doutes and "articles" in doutes and "magasin" in doutes


# --- facture : lecture de l'image ---------------------------------------------------------

def test_lecture_image_comparee_a_l_ocr():
    lue = bonne_reponse_ldlc()
    lue["numero_commande"] = {"valeur": "20240312-778890", "phrase": "Commande n° 20240312-778890", "sur": True}
    client = ClientScripte(lue)
    r = factures.lire_image(client, [b"image"], texte_ocr=LDLC, aujourd_hui=MARDI, corrections=0)
    assert client.images[0] == [b"image"]
    assert r.propositions["total"].statut == "vert"           # lu sur l'image ET retrouvé dans l'OCR
    commande = r.propositions["numero_commande"]
    assert commande.statut == "orange" and "absent du texte reconnu par l'OCR" in commande.raison


def test_lecture_image_sans_ocr_tout_est_a_verifier():
    fausse = bonne_reponse_ldlc()
    fausse["total"]["valeur"] = 999.0                         # incohérent avec les lignes : toujours détecté
    client = ClientScripte(bonne_reponse_ldlc())
    r = factures.lire_image(client, [b"image"], texte_ocr="", aujourd_hui=MARDI)
    assert r.extra["ocr_exploitable"] is False
    assert all(p.statut == "orange" for p in r.toutes())
    client = ClientScripte(fausse)
    r = factures.lire_image(client, [b"image"], texte_ocr="", aujourd_hui=MARDI, corrections=1)
    assert len(client.demandes) == 2 and "somme des lignes" in r.propositions["total"].raison


# --- noms d'articles ----------------------------------------------------------------------

def test_nettoyage_des_noms_sans_chiffre_invente():
    client = ClientFaux()
    r = factures.nettoyer_noms(client, ["APPLE IPHONE 15 PRO 256GB NAT TIT"])[0]
    assert r["propose"] == "iPhone 15 Pro 256 Go, titane naturel" and r["marque"] == "Apple"
    assert r["original"] == "APPLE IPHONE 15 PRO 256GB NAT TIT"
    assert r["statut"] == "orange" and "couleur" in r["raison"]        # « titane naturel » est déduit de NAT TIT
    modele = FauxModele()
    modele.toujours_faux.add("noms-articles")
    r = factures.nettoyer_noms(ClientFaux(modele), ["SAMSUNG SSD 990 PRO 2TB"])[0]
    assert r["propose"] == "" and r["statut"] == "orange" and "2024" in r["raison"]   # chiffre inventé : refusé


# --- questions ----------------------------------------------------------------------------

@pytest.fixture
def inventaire(db):
    info = db.id_categorie("Informatique")
    tel = db.id_categorie("Téléphonie")
    amazon, fnac = db.id_magasin("Amazon"), db.id_magasin("Fnac")
    creer_achat(db, "Écran Dell", 249.95, "2026-10-12", categorie_id=info, magasin_id=amazon)
    creer_achat(db, "Souris Logitech", 89.99, "2026-03-02", categorie_id=info, magasin_id=fnac)
    creer_achat(db, "Clavier", 59.0, "2025-06-01", categorie_id=info, magasin_id=amazon)
    telephone = creer_achat(db, "Téléphone", 399.0, "2026-10-20", categorie_id=tel, magasin_id=amazon, en_ligne=1)
    db.modifier("achats", telephone, {"retour_statut": "rembourse", "retour_montant": 399.0})
    creer_achat(db, "Casque Sony", 329.99, "2023-01-05", magasin_id=fnac)
    return db


def _categories(db):
    return [c["nom"] for c in db.categories()]


def test_question_somme_executee_par_l_appli(inventaire):
    db = inventaire
    client = ClientScripte({"table": "achats", "operation": "somme", "champ": "depense",
                            "filtres": [{"champ": "categorie", "op": "egal", "valeur": "Informatique"},
                                        {"champ": "date_achat", "op": "periode", "valeur": "cette année"}]})
    r = questions.demander(client, chemins.chemin_base(), "Combien j'ai dépensé en informatique cette année ?",
                           _categories(db), ["Amazon", "Fnac"], MARDI)
    assert r.erreurs == [] and r.resultat.startswith("339,94\xa0€ sur 2 lignes")       # 249,95 + 89,99, calculé par la base
    assert "sans_accents(c.nom) = 'informatique'" in r.sql and "a.date_achat >= '2026-01-01'" in r.sql
    assert "du 01/01/2026 au 31/12/2026, calculé par l'appli" in r.compris
    assert sorted(l[0] for l in r.lignes) == ["Souris Logitech", "Écran Dell"]


def test_question_garantie_et_magasin_en_octobre(inventaire):
    db = inventaire
    client = ClientFaux()
    r = questions.demander(client, chemins.chemin_base(), "Quels objets sont encore sous garantie ?",
                           _categories(db), ["Amazon", "Fnac"], MARDI)
    assert "Casque Sony" not in [l[0] for l in r.lignes] and "Écran Dell" in [l[0] for l in r.lignes]
    assert "garantie en cours (calculée par l'appli)" in r.compris
    r = questions.demander(client, chemins.chemin_base(), "Qu'est-ce que j'ai acheté chez Amazon en octobre ?",
                           _categories(db), ["Amazon", "Fnac"], MARDI)
    assert sorted(l[0] for l in r.lignes) == ["Téléphone", "Écran Dell"]
    assert "octobre 2026" in r.compris and "'amazon'" in r.sql


def test_question_avec_requete_dangereuse_refusee_puis_corrigee(inventaire):
    db = inventaire
    modele = FauxModele()
    modele.erreurs.add("question")                 # 1re réponse : champ piégé « prix_ttc; DROP TABLE achats »
    client = ClientFaux(modele)
    r = questions.demander(client, chemins.chemin_base(), "Combien j'ai dépensé cette année ?", _categories(db),
                           [], MARDI)
    assert client.appels == 2 and r.erreurs == [] and "DROP" not in r.sql
    assert db.valeur("SELECT COUNT(*) FROM achats") == 5
    modele.toujours_faux.add("question")
    r = questions.demander(ClientFaux(modele), chemins.chemin_base(), "Combien j'ai dépensé cette année ?",
                           _categories(db), [], MARDI)
    assert r.sql == "" and r.lignes == [] and "aucun chiffre n'est donné" in r.resultat
    assert any("inconnu" in e for e in r.erreurs)


def test_requetes_controlees_champ_table_valeurs(inventaire):
    db, cats = inventaire, _categories(inventaire)
    analyser = lambda d, q: questions.analyser(d, q, cats, ["Amazon", "Fnac"], MARDI)       # noqa: E731
    _, erreurs = analyser({"table": "sqlite_master", "operation": "liste"}, "tout")
    assert "table « sqlite_master » inconnue" in erreurs[0].message
    _, erreurs = analyser({"operation": "supprimer"}, "supprime tout")
    assert "opération « supprimer » inconnue" in erreurs[0].message
    _, erreurs = analyser({"filtres": [{"champ": "magasin", "op": "egal", "valeur": "Darty"}]}, "acheté chez Amazon")
    assert "« Darty » n'est pas dans la question" in erreurs[0].message
    _, erreurs = analyser({"filtres": [{"champ": "categorie", "op": "egal", "valeur": "Jardin"}]}, "en jardin")
    assert "n'existe pas" in erreurs[0].message
    _, erreurs = analyser({"filtres": [{"champ": "date_achat", "op": "periode", "valeur": "l'an 1000"}]}, "en l'an 1000")
    assert "incomprise" in erreurs[0].message
    _, erreurs = analyser({"filtres": [{"champ": "date_achat", "op": "periode", "valeur": "octobre"}]}, "cette année")
    assert "n'est pas dans la question" in erreurs[0].message
    _, erreurs = analyser({"filtres": [{"champ": "prix", "op": "superieur", "valeur": 500}]}, "plus de 100 €")
    assert "500 n'est pas dans la question" in erreurs[0].message
    requete, erreurs = analyser({"filtres": [{"champ": "nom", "op": "contient", "valeur": "x' OR '1'='1"}]},
                                "nom contient x' OR '1'='1")
    assert erreurs == [] and "x' OR" not in requete.sql and requete.parametres == ["%x' or '1'='1%"]


def test_lecture_seule_garantie_par_la_connexion(inventaire, monkeypatch):
    base = chemins.chemin_base()
    for sql in ("DELETE FROM achats", "SELECT 1; DROP TABLE achats", "PRAGMA writable_schema = 1",
                "ATTACH DATABASE 'x.db' AS x", "SELECT * FROM achats WHERE nom = 'a' UNION SELECT load_extension('x')",
                "WITH t AS (SELECT 1) DELETE FROM achats"):
        with pytest.raises(questions.RequeteRefusee):
            questions.executer_lecture_seule(base, sql)
    # Même si le premier contrôle était contourné, la connexion elle-même refuse d'écrire.
    monkeypatch.setattr(questions, "verifier_sql", lambda sql: None)
    for sql in ("DELETE FROM achats", "UPDATE achats SET prix_ttc = 0", "DROP TABLE achats",
                "INSERT INTO categories (nom) VALUES ('x')"):
        with pytest.raises(questions.RequeteRefusee):
            questions.executer_lecture_seule(base, sql)
    assert inventaire.valeur("SELECT COUNT(*) FROM achats") == 5
    assert inventaire.valeur("SELECT SUM(prix_ttc) FROM achats") == pytest.approx(1127.93)


def test_tri_limite_et_regroupement(inventaire):
    db, cats = inventaire, _categories(inventaire)
    requete, erreurs = questions.analyser({"operation": "liste", "tri": {"champ": "prix", "sens": "decroissant"},
                                           "limite": 1}, "quel est mon achat le plus cher ?", cats, [], MARDI)
    assert erreurs == []
    r = questions.executer(chemins.chemin_base(), requete, "le plus cher", MARDI)
    assert r.lignes[0][0] == "Téléphone" and "LIMIT 1" in r.sql
    requete, erreurs = questions.analyser({"operation": "somme", "champ": "depense", "regroupement": "categorie"},
                                          "dépenses par catégorie", cats, [], MARDI)
    r = questions.executer(chemins.chemin_base(), requete, "par catégorie", MARDI)
    assert r.resultat.startswith("Informatique : 398,94") and r.resultat.endswith("Téléphonie : 0,00\xa0€")


# --- filtres ajoutés par l'IA sans être demandés ------------------------------------------

QUESTION_AMAZON = "Qu'est-ce que j'ai acheté chez Amazon en octobre ?"
FILTRES_DEMANDES = [{"champ": "magasin", "op": "egal", "valeur": "Amazon"},
                    {"champ": "date_achat", "op": "periode", "valeur": "octobre"}]


@pytest.mark.parametrize("filtre, refuse", [
    ({"champ": "en_ligne", "op": "vrai"}, "acheté en ligne : oui"),
    ({"champ": "occasion", "op": "faux"}, "occasion : non"),
    ({"champ": "categorie", "op": "egal", "valeur": "Informatique"}, "catégorie = « Informatique »"),
    ({"champ": "magasin", "op": "egal", "valeur": "Fnac"}, "magasin = « Fnac »"),
    ({"champ": "date_achat", "op": "periode", "valeur": "cette année"}, "date d'achat : « cette année »"),
    ({"champ": "prix", "op": "superieur", "valeur": 50}, "prix payé > « 50 »"),
    ({"champ": "garantie", "op": "en_cours"}, "garantie : en cours"),
    ({"champ": "marque", "op": "est_vide"}, "marque non renseigné"),
])
def test_tout_filtre_non_demande_est_refuse(inventaire, filtre, refuse):
    requete, erreurs = questions.analyser({"filtres": FILTRES_DEMANDES + [filtre]}, QUESTION_AMAZON,
                                          _categories(inventaire), ["Amazon", "Fnac"], MARDI)
    assert requete is not None and requete.refuses == [refuse]
    assert [e.cle for e in erreurs] == [questions.FILTRE_AJOUTE] and "ne le demande pas" in erreurs[0].message
    assert len(requete.filtres) == 2 and "en_ligne" not in requete.sql and requete.garantie is None


def test_filtres_demandes_explicitement_acceptes(inventaire):
    cats = _categories(inventaire)
    for question, filtre in (("Mes achats en ligne en octobre ?", {"champ": "en_ligne", "op": "vrai"}),
                             ("Mes achats d'occasion ?", {"champ": "occasion", "op": "vrai"}),
                             ("Mes objets neufs ?", {"champ": "occasion", "op": "faux"}),
                             ("Quels objets sont sous garantie ?", {"champ": "garantie", "op": "en_cours"}),
                             ("Mes achats sans marque ?", {"champ": "marque", "op": "est_vide"}),
                             ("Achats de plus de 100 € ?", {"champ": "prix", "op": "superieur", "valeur": 100})):
        requete, erreurs = questions.analyser({"filtres": [filtre]}, question, cats, [], MARDI)
        assert erreurs == [] and requete.refuses == [], question


def test_filtre_ajoute_relance_une_fois_puis_corrige(inventaire):
    modele = FauxModele()
    modele.filtre_en_trop = 1                  # 1re réponse : « chez Amazon » devient aussi « acheté en ligne »
    client = ClientFaux(modele)
    r = questions.demander(client, chemins.chemin_base(), QUESTION_AMAZON, _categories(inventaire),
                           ["Amazon", "Fnac"], MARDI)
    assert client.appels == 2 and r.corrections == 1
    assert r.alertes == [] and r.niveau == "" and sorted(l[0] for l in r.lignes) == ["Téléphone", "Écran Dell"]


def test_filtre_ajoute_qui_persiste_n_est_pas_applique_et_reste_signale(inventaire):
    modele = FauxModele()
    modele.filtre_en_trop = 5                  # il insiste : une seule relance, puis la requête part sans ce filtre
    client = ClientFaux(modele)
    r = questions.demander(client, chemins.chemin_base(), QUESTION_AMAZON, _categories(inventaire),
                           ["Amazon", "Fnac"], MARDI)
    assert client.appels == 2                                   # une seule relance pour ce motif
    assert r.niveau == "orange" and r.alertes[0].startswith("Filtre ajouté par l'IA, à vérifier : acheté en ligne : oui")
    assert sorted(l[0] for l in r.lignes) == ["Téléphone", "Écran Dell"]          # le filtre refusé n'est pas appliqué
    assert "en_ligne" not in r.sql and "magasin = « Amazon »" in r.compris


def test_zero_resultat_rappelle_les_criteres(inventaire):
    requete, _ = questions.analyser({"filtres": [{"champ": "magasin", "op": "egal", "valeur": "Fnac"},
                                                 {"champ": "date_achat", "op": "periode", "valeur": "octobre"}]},
                                    "Achats chez Fnac en octobre ?", _categories(inventaire), ["Fnac"], MARDI)
    r = questions.executer(chemins.chemin_base(), requete, "Achats chez Fnac en octobre ?", MARDI)
    assert r.lignes == [] and r.resultat.startswith("Aucune ligne trouvée avec ces critères : magasin = « Fnac » ; "
                                                    "date d'achat : octobre 2026")
    requete, _ = questions.analyser({"operation": "somme", "champ": "depense",
                                     "filtres": [{"champ": "date_achat", "op": "periode", "valeur": "2024"}]},
                                    "Combien en 2024 ?", _categories(inventaire), [], MARDI)
    r = questions.executer(chemins.chemin_base(), requete, "Combien en 2024 ?", MARDI)
    assert r.resultat.startswith("Aucune ligne trouvée avec ces critères : date d'achat : l'année 2024")


# --- ajout par une phrase -----------------------------------------------------------------

def test_ajout_par_phrase_dates_converties_par_le_code(db):
    casque = creer_achat(db, "Casque Bose QC45", 279, "2026-11-10")
    r = questions.preparer(ClientFaux(), "Rappelle-moi de renvoyer le casque avant vendredi", MARDI,
                           objets=questions.objets_possedes(db))
    assert r.type == "rappel" and r.titre == "Renvoyer le casque" and r.objet_lie == casque
    assert r.jour.date == date(2026, 11, 19) and r.jour.explication == "la veille de vendredi 20 novembre 2026"
    r = questions.preparer(ClientFaux(), "J'ai acheté une souris 25 € chez Amazon hier", MARDI)
    assert (r.type, r.titre, r.prix, r.magasin) == ("achat", "souris", 25.0, "Amazon")
    assert r.jour.date == date(2026, 11, 16) and r.avertissements == []


def test_ajout_par_phrase_prix_invente_laisse_vide():
    modele = FauxModele()
    modele.toujours_faux.add("ajout-phrase")           # il annonce 30 € au lieu de 25 €
    r = questions.preparer(ClientFaux(modele), "J'ai acheté une souris 25 € chez Amazon hier", MARDI)
    assert r.prix is None and any("30,00" in a for a in r.avertissements)
    client = ClientScripte({"type": "rappel", "titre": "Appeler le SAV", "quand": "la semaine des quatre jeudis"})
    r = questions.preparer(client, "Rappelle-moi d'appeler le SAV la semaine des quatre jeudis", MARDI)
    assert r.jour is None and "date non comprise : choisissez-la vous-même" in r.avertissements


# --- textes à ma place --------------------------------------------------------------------

def test_message_sav_chiffres_inseres_par_l_appli(db):
    ident = creer_achat(db, "Aspirateur Dyson V15", 699.0, "2026-02-10", numero_commande="CMD-778899",
                        magasin_id=db.id_magasin("Darty"))
    sujet = textes.sujet_sav(db, ident, "Il s'arrête au bout de 2 minutes", MARDI)
    redaction = textes.rediger(ClientFaux(), sujet)
    message = redaction.textes["message"]
    assert redaction.par_ia and "10/02/2026" in message and "699,00" in message and "CMD-778899" in message
    assert "{" not in message


def test_message_avec_chiffre_invente_redemande_puis_repli(db):
    ident = creer_achat(db, "Aspirateur Dyson V15", 699.0, "2026-02-10")
    sujet = textes.sujet_sav(db, ident, "Il ne charge plus", MARDI)
    modele = FauxModele()
    modele.erreurs.add("redaction")                    # 1re fois : « 999 € le 01/01/2021 » écrit à la main
    client = ClientFaux(modele)
    redaction = textes.rediger(client, sujet)
    assert client.appels == 2 and redaction.par_ia and "999" not in redaction.textes["message"]
    modele.toujours_faux.add("redaction")
    redaction = textes.rediger(ClientFaux(modele), sujet)
    assert not redaction.par_ia and "Il ne charge plus" in redaction.textes["message"]     # modèle de l'appli
    assert any("999" in e for e in redaction.erreurs)
    client = ClientScripte({"objet": "SAV {objet}", "message": "Facture {numero_facture_inexistant}"})
    redaction = textes.rediger(client, sujet, corrections=0)
    assert not redaction.par_ia and "repère(s) inconnu(s)" in redaction.erreurs[0]


def test_annonce_de_revente_et_prix_conseille(db):
    ident = creer_achat(db, "Casque Sony WH-1000XM5", 330, "2025-11-16", etat_physique="très bon")
    sujet = textes.sujet_annonce(db, ident, "leboncoin", MARDI)
    valeur = achats.valeur_estimee(db, achats.lire(db, ident), MARDI)
    assert sujet.extra["prix"] == textes.prix_conseille(valeur) and sujet.extra["prix"] % 5 == 0
    redaction = textes.rediger(ClientFaux(), sujet)
    assert redaction.par_ia and redaction.textes["titre"].startswith("Casque Sony WH-1000XM5")
    assert textes.prix_conseille(13.4) == 13 and textes.prix_conseille(87) == 85 and textes.prix_conseille(0) == 0
    assert "Leboncoin" in sujet.consigne and "Prix conseillé" in textes.resume_annonce(sujet)


def test_reclamations(db):
    ident = creer_achat(db, "Robot cuiseur", 199.0, "2026-11-02", en_ligne=1, date_reception="2026-11-05",
                        numero_commande="A-1234")
    for sorte in textes.RECLAMATIONS:
        sujet = textes.sujet_reclamation(db, ident, sorte, aujourd_hui=MARDI)
        redaction = textes.rediger(ClientFaux(), sujet)
        assert redaction.par_ia and "A-1234" in redaction.textes["objet"] + redaction.textes["message"]
        assert sujet.secours["message"].startswith("Bonjour")
    assert textes.sujet_reclamation(db, ident, "retractation", aujourd_hui=MARDI).faits["fin_retractation"].texte == "19/11/2026"


# --- analyses -----------------------------------------------------------------------------

def test_bilan_chiffres_du_code_et_texte_verifie(inventaire):
    db = inventaire
    db.inserer("abonnements", {"nom": "Netflix", "montant": 13.49, "frequence": "mensuel"})
    db.inserer("abonnements", {"nom": "Netflix famille", "montant": 19.99, "frequence": "mensuel"})
    analyse = analyses.bilan(db, 2026, 10, MARDI)
    chiffres = {c.libelle: c.texte for c in analyse.chiffres}
    assert chiffres["Dépenses de octobre 2026"] == "249,95\xa0€"                # le téléphone remboursé ne compte pas
    assert chiffres["Nombre d'achats"] == "2"
    assert any("Abonnements en double" in l for l in chiffres)
    resultat = analyses.rediger(ClientFaux(), analyse)
    assert resultat.par_ia and "249,95" in resultat.texte
    modele = FauxModele()
    modele.erreurs.add("bilan")
    client = ClientFaux(modele)
    resultat = analyses.rediger(client, analyses.bilan(db, 2026, 10, MARDI))
    assert client.appels == 2 and resultat.par_ia and "1 234" not in resultat.texte
    modele.toujours_faux.add("bilan")
    resultat = analyses.rediger(ClientFaux(modele), analyses.bilan(db, 2026, None, MARDI))
    assert not resultat.par_ia and resultat.texte == "" and "seul le tableau" in resultat.message
    assert resultat.chiffres                                                      # le tableau reste affiché


def test_conseils_d_economies(db):
    db.inserer("abonnements", {"nom": "Spotify", "montant": 10.99, "frequence": "mensuel"})
    db.inserer("abonnements", {"nom": "Spotify Duo", "montant": 14.99, "frequence": "mensuel"})
    db.inserer("abonnements", {"nom": "Antivirus", "montant": 49.99, "frequence": "annuel", "prochaine_date": "2026-12-01"})
    stocke = creer_achat(db, "Console Switch", 299, "2025-12-01", etat="stocké")
    analyse = analyses.conseils(db, MARDI)
    titres = [c["titre"] for c in analyse.conseils]
    assert "Abonnements en double ? Spotify et Spotify Duo" in titres
    assert "Renouvellement annuel de Antivirus le 01/12/2026" in titres
    assert any(c.get("achat_id") == stocke for c in analyse.conseils)
    assert analyses.rediger(ClientFaux(), analyse, tache=analyses.TACHE_CONSEILS).par_ia


# --- classement ---------------------------------------------------------------------------

def test_classement_propositions_controlees_et_application(db):
    souris = creer_achat(db, "Souris Logitech MX Master", 89, "2026-01-02")
    fixe = creer_achat(db, "Perceuse", 120, "2026-01-02", marque="Bosch", categorie_id=db.id_categorie("Outils"))
    categories = [(c["id"], c["nom"]) for c in db.categories()]
    objets = [dict(o) for o in classement.objets_a_analyser(db)]
    assert {o["id"] for o in objets} == {souris, fixe}                  # la perceuse n'a pas de modèle
    modele = FauxModele()
    modele.erreurs.add("classement")                                    # 1re réponse : catégorie hors liste
    client = ClientFaux(modele)
    suggestions = classement.proposer(client, objets, categories)
    assert client.appels == 2
    par_champ = {(s.achat_id, s.champ): s for s in suggestions}
    assert par_champ[(souris, "categorie")].texte == "Informatique" and par_champ[(souris, "categorie")].cochee
    assert par_champ[(souris, "marque")].valeur == "Logitech" and par_champ[(souris, "marque")].statut == "vert"
    assert (fixe, "categorie") not in par_champ and (fixe, "marque") not in par_champ     # déjà renseignés
    suppose = classement.Suggestion(souris, "Souris", "modele", "MX Master 3S", "MX Master 3S",
                                    "supposé", "orange")
    assert not suppose.cochee
    assert classement.appliquer(db, [s for s in suggestions if s.cochee]) == 2
    assert achats.lire(db, souris)["categorie"] == "Informatique" and achats.lire(db, souris)["marque"] == "Logitech"
    achats.enregistrer(db, {"marque": "Ma marque"}, souris)
    assert classement.appliquer(db, [par_champ[(souris, "marque")]]) == 0       # jamais par-dessus une saisie
    assert achats.lire(db, souris)["marque"] == "Ma marque"


def test_doublons_reperes_puis_fusion_ou_ignore(db):
    a = creer_achat(db, "Casque Sony WH-1000XM5", 329.99, "2026-01-05", numero_commande="X1")
    b = creer_achat(db, "Casque sony WH1000XM5", 329.99, "2026-01-06", numero_serie="SN-1")
    c = creer_achat(db, "Câble HDMI", 9.99, "2026-01-05")
    d = creer_achat(db, "Câble HDMI 2m", 9.99, "2026-01-05")
    db.inserer("photos", {"achat_id": b, "fichier": "photos/b.jpg"})
    db.inserer("rappels", {"titre": "Garantie", "date": "2027-01-05", "lie_type": "garantie", "lie_id": b})
    paires = classement.candidats_doublons(db)
    assert {(p.a, p.b) for p in paires} == {(a, b), (c, d)}
    paires = classement.juger_doublons(ClientFaux(), paires, classement.details_objets(db, {a, b, c, d}))
    assert all(p.meme is True and p.avis for p in paires)
    classement.fusionner(db, a, b)
    garde = db.lire("achats", a)
    assert db.lire("achats", b) is None and garde["numero_serie"] == "SN-1" and garde["numero_commande"] == "X1"
    assert db.valeur("SELECT achat_id FROM photos") == a
    assert db.valeur("SELECT lie_id FROM rappels") == a
    classement.ignorer(db, d, c)
    assert classement.candidats_doublons(db) == []


# --- documents de garantie ----------------------------------------------------------------

NOTICE = ("Conditions de garantie\nCe produit est garanti 2 ans à compter de la date d'achat.\n"
          "La garantie exclut les dommages causés par une chute ou par l'eau.\n"
          "Tout retour doit être fait dans l'emballage d'origine, avec la facture.\n")


def test_lecture_document_avec_phrases_sources():
    r = documents.lire(ClientFaux(), NOTICE)
    duree = r.propositions["duree"]
    assert duree.valeur == 24 and duree.statut == "vert" and NOTICE[duree.position[0]:duree.position[1]].startswith("Ce produit")
    assert r.propositions["exclusions1"].source.startswith("La garantie exclut")
    assert r.propositions["conditions_retour1"].statut == "vert"
    assert documents.resume_duree(r)[0] == 24
    modele = FauxModele()
    modele.toujours_faux.add("document")           # annonce 36 mois pour « 2 ans »
    r = documents.lire(ClientFaux(modele), NOTICE)
    assert r.propositions["duree"].statut == "orange" and "ne correspond pas" in r.propositions["duree"].raison
    client = ClientScripte({"duree_garantie": {"valeur": "5 ans", "mois": 60, "phrase": "Garantie 5 ans pièces et "
                                                                                       "main-d'œuvre", "sur": True},
                            "exclusions": [{"texte": "Pas les piles", "phrase": "Les piles ne sont pas couvertes."}]})
    r = documents.lire(client, NOTICE, corrections=0)
    assert r.propositions == {}                     # phrases inventées : informations écartées


def test_durees_lues_dans_une_phrase():
    assert documents.mois_dans("garanti 2 ans") == {24}
    assert documents.mois_dans("garantie de deux (2) ans") == {24}
    assert documents.mois_dans("pendant 6 mois, puis 1 an pour les pièces") == {6, 12}
    assert documents.mois_dans("aucune durée") == set()


# --- client Ollama (faux serveur) ---------------------------------------------------------

def test_client_ollama_cache_flux_et_journal(tmp_path):
    from inventaire.simulateurs.faux_services import FauxServices
    services = FauxServices()
    try:
        reglages = client_ia.Reglages(url=services.url, cache=str(tmp_path / "ia.db"))
        c = client_ia.Client(reglages, fonction="factures")
        c.verifier()
        assert c.lit_les_images()
        r = factures.relire_texte(c, LDLC, MARDI)
        assert r.propositions["total"].valeur == 275.92 and c.requetes == 1
        assert services.demandes_ollama[-1]["stream"] is True and services.demandes_ollama[-1]["format"] == "json"
        assert services.demandes_ollama[-1]["options"]["temperature"] == 0
        c2 = client_ia.Client(reglages)
        factures.relire_texte(c2, LDLC, MARDI)
        assert c2.requetes == 0 and c2.depuis_cache == 1                  # même demande : réponse en cache
        assert client_ia.taille_cache(reglages.cache) == 1
        assert client_ia.vider_cache(reglages.cache) == 1 and client_ia.taille_cache(reglages.cache) == 0
        c.journaliser("le modèle n'a pas répondu")
        assert client_ia.journal(reglages.cache)[0][1:] == ("factures", "le modèle n'a pas répondu")
        resultat = client_ia.tester(reglages)
        assert resultat["modele_present"] and resultat["vision"] and "réponse correcte" in resultat["message"]
    finally:
        services.arreter()


def test_ollama_absent_modele_manquant_annulation_et_delai(tmp_path):
    import time
    from inventaire.simulateurs.faux_services import FauxServices
    absent = client_ia.Client(client_ia.Reglages(url="http://127.0.0.1:9"))
    with pytest.raises(client_ia.IAIndisponible, match="IA locale non disponible"):
        absent.verifier()
    assert "IA locale non disponible" in client_ia.tester(client_ia.Reglages(url="http://127.0.0.1:9"))["message"]
    with pytest.raises(client_ia.IAIndisponible, match="désactivée"):
        client_ia.Client(client_ia.Reglages(actif=False)).verifier()
    services = FauxServices()
    try:
        with pytest.raises(client_ia.IAIndisponible, match="ollama pull mistral:7b"):
            client_ia.Client(client_ia.Reglages(url=services.url, modele="mistral:7b")).verifier()
        services.lenteur = 0.3
        debut = time.monotonic()
        demande = [{"role": "user", "content": "[tache:bilan]\nTableau :\n- Total : 12 €"}]
        with pytest.raises(client_ia.Annule):
            client_ia.Client(client_ia.Reglages(url=services.url), annule=lambda: time.monotonic() - debut > 0.4).json(demande)
        assert time.monotonic() - debut < 1.5                              # « Annuler » agit pendant la réponse
        with pytest.raises(client_ia.IAIndisponible, match="délai maximum"):
            client_ia.Client(client_ia.Reglages(url=services.url, delai=0.5)).json(demande)
        services.vision = False
        assert not client_ia.Client(client_ia.Reglages(url=services.url)).lit_les_images()
    finally:
        services.arreter()


def test_reglages_de_l_ia_lus_dans_la_base(db):
    r = client_ia.reglages(db)
    assert r.actif and r.modele == "gemma3:4b" and r.corrections == 2 and r.delai == 180 and r.priorite_basse
    assert all(r.fonctions.values()) and r.cache.endswith("ia.db")
    db.definir_param("ia_corrections", 9)
    db.definir_param("ia_fonction_questions", False)
    db.definir_param("ollama_modele", "qwen2.5vl:7b")
    r = client_ia.reglages(db)
    assert r.corrections == 5 and not r.fonction_active("questions") and r.fonction_active("factures")
    assert r.modele == "qwen2.5vl:7b"


def test_documents_rattaches_et_migration(db, tmp_path):
    from inventaire import documents as docs
    ident = creer_achat(db, "Lave-linge", 499, "2026-01-02")
    fichier = tmp_path / "garantie.pdf"
    fichier.write_bytes(b"%PDF-1.4 faux")
    doc = docs.ajouter(db, ident, fichier)
    assert docs.lister(db, ident)[0]["nom_original"] == "garantie.pdf" and docs.chemin(docs.lister(db, ident)[0]).is_file()
    docs.enregistrer_texte(db, doc, NOTICE)
    assert db.lire("documents", doc)["texte"] == NOTICE
    chemin = docs.chemin(db.lire("documents", doc))
    achats.supprimer(db, ident)
    assert not chemin.exists() and db.valeur("SELECT COUNT(*) FROM documents") == 0


def test_basse_priorite_sans_erreur():
    from inventaire.ia import priorite
    assert isinstance(priorite.processus_ollama(), list)
    with priorite.BassePriorite(True):
        pass
    assert priorite.regler_ollama(priorite.NORMALE) >= 0


def test_base_v1_1_migree_en_v1_2(dossier):
    """Une base de la version 1.1 gagne la table des documents sans rien perdre."""
    from inventaire.base import MIGRATIONS, SCHEMA, Base
    chemin = chemins.chemin_base()
    ancienne = sqlite3.connect(str(chemin))
    ancienne.executescript(SCHEMA)
    ancienne.executescript(MIGRATIONS[2])
    ancienne.execute("INSERT INTO achats (nom, prix_ttc, etat) VALUES ('Écran', 250, 'prêté')")
    ancienne.execute("PRAGMA user_version = 2")
    ancienne.commit()
    ancienne.close()
    db = Base(chemin)
    from inventaire.base import VERSION_SCHEMA
    assert db.valeur("PRAGMA user_version") == VERSION_SCHEMA and db.valeur("SELECT etat FROM achats") == "prêté"
    assert db.valeur("SELECT COUNT(*) FROM documents") == 0
    db.fermer()
