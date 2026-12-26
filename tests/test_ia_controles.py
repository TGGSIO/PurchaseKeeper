"""IA locale, partie sans IA : contrôles automatiques des chiffres, des dates, des totaux et des numéros,
et conversion des dates relatives par le code."""

from datetime import date

from inventaire.ia import controles, dates
from inventaire.ia.client import decouper, lire_json, resserrer, ReponseIllisible

import pytest

MARDI = date(2026, 11, 17)          # un mardi


# --- nombres ------------------------------------------------------------------------------

def test_nombres_sous_toutes_leurs_ecritures():
    texte = "Total TTC 1 234,56 €\nTVA 205.76\nRemise -10,00\n2 249,95 249,95"
    assert controles.nombre_present(1234.56, texte)
    assert controles.nombre_present(205.76, texte)
    assert controles.nombre_present(10, texte)
    assert controles.nombre_present(249.95, texte) and controles.nombre_present(2249.95, texte)
    assert not controles.nombre_present(1243.56, texte)            # chiffres inversés : inventé
    assert controles.lire_nombre("12,50 €") == 12.5 and controles.lire_nombre(True) is None
    assert controles.lire_nombre("aucun") is None


# --- dates --------------------------------------------------------------------------------

def test_controle_des_dates():
    texte = "Facture du 03/11/2026\nLivraison le 5 novembre 2026"
    assert controles.controler_date("03/11/2026", texte, MARDI) == []
    assert controles.controler_date("2026-11-05", texte, MARDI) == []
    inversee = controles.controler_date("11/03/2026", texte, MARDI)
    assert len(inversee) == 1 and "inversés" in inversee[0] and "03/11/2026" in inversee[0]
    absente = controles.controler_date("04/11/2026", texte, MARDI)
    assert absente == ["la date 04/11/2026 n'apparaît pas dans le texte"]
    futur = controles.controler_date("31/12/2031", "le 31/12/2031", MARDI)
    assert futur == ["la date 31/12/2031 est dans le futur"]
    ancienne = controles.controler_date("12/03/1998", "le 12/03/1998", MARDI)
    assert "antérieure à 2000" in ancienne[0]
    assert "n'existe pas" in controles.controler_date("31/02/2026", texte, MARDI)[0]
    assert controles.controler_date("31/12/2031", None, MARDI) == ["la date 31/12/2031 est dans le futur"]


# --- totaux -------------------------------------------------------------------------------

def test_total_egal_somme_des_lignes():
    assert controles.controler_total([19.99, 5.01], 25.00) == []
    assert controles.controler_total([19.99, 5.01], 25.03) == []                      # quelques centimes
    assert controles.controler_total([19.99, 5.01], 29.99, port=4.99) == []
    assert controles.controler_total([100.0], 90.0, remise=10) == []
    assert controles.controler_total([100.0], 120.0, tva=20.0) == []                  # lignes hors taxes
    erreur = [e.replace("\xa0", " ") for e in controles.controler_total([19.99, 5.01], 35.00)]
    assert len(erreur) == 1 and "35,00 €" in erreur[0] and "25,00 €" in erreur[0]
    assert controles.controler_total([], 35.0) == []                                  # rien à comparer


def test_prix_unitaire_fois_quantite():
    assert controles.controler_ligne(1, 2, 12.5, 25.0) == []
    assert controles.controler_ligne(1, 3, 10.0, 36.0) == []                          # 30 HT, 36 TTC
    erreur = [e.replace("\xa0", " ") for e in controles.controler_ligne(2, 2, 12.5, 31.0)]
    assert erreur == ["ligne 2 : 2 × 12,50 € = 25,00 €, mais le montant indiqué est 31,00 €"]


# --- numéros ------------------------------------------------------------------------------

def test_format_des_numeros():
    assert controles.controler_format("facture", "FA-2026-0042") == ""
    assert controles.controler_format("commande", "402-1234567-1234567") == ""
    assert "montant" in controles.controler_format("facture", "12,50")
    assert "date" in controles.controler_format("facture", "12/03/2026")
    assert "forme d'un numéro" in controles.controler_format("commande", "ABCDEF")
    assert controles.controler_format("suivi", "6A12345678901") == ""
    assert "transporteur" in controles.controler_format("suivi", "12345")
    assert controles.identifiant_present("FA 2026-0042", "Facture n° FA-2026-0042 du 03/11")


# --- textes -------------------------------------------------------------------------------

def test_texte_present_et_phrase_retrouvee():
    texte = "LDLC.com\nÉcran Dell U2724D   1   269,93\nTOTAL TTC   269,93 €"
    assert controles.texte_present("Ecran DELL u2724d", texte)
    assert controles.texte_present("Ecran Del U2724D", texte)                       # petite faute d'OCR
    assert not controles.texte_present("Souris Logitech", texte)
    debut, fin = controles.localiser("Écran Dell U2724D 1 269,93", texte)
    assert texte[debut:fin] == "Écran Dell U2724D   1   269,93"
    approchant = controles.localiser("TOTAL TTC : 269,93 € payé", texte)         # phrase citée presque exacte
    assert approchant is not None and "TOTAL TTC" in texte[approchant[0]:approchant[1]]
    assert controles.localiser("Une phrase qui n'existe pas du tout", texte) is None
    assert controles.phrase_contient("TOTAL TTC 269,93 €", 269.93, "nombre")
    assert not controles.phrase_contient("TOTAL TTC 269,93 €", 296.93, "nombre")


def test_nombres_inventes_dans_un_texte_redige():
    autorises = [1234.56, 12.0, 3.0, 2026.0]
    assert controles.nombres_inconnus("Vous avez dépensé 1 234,56 € en 2026, soit +12 % sur 3 achats.", autorises) == []
    assert controles.nombres_inconnus("Environ 1 235 €.", autorises) == []                 # arrondi accepté
    assert controles.nombres_inconnus("Vous auriez économisé 450 €.", autorises) == ["450"]
    assert controles.nombres_inconnus("Livré le 12/03/2026.", autorises, [date(2026, 3, 12)]) == []
    assert controles.nombres_inconnus("Livré le 13/03/2026.", autorises, [date(2026, 3, 12)]) == ["13/03/2026"]


# --- dates relatives ----------------------------------------------------------------------

def test_dates_relatives_converties_par_le_code():
    assert dates.jour("vendredi", MARDI).date == date(2026, 11, 20)
    veille = dates.jour("avant vendredi", MARDI)
    assert veille.date == date(2026, 11, 19) and "veille de vendredi 20 novembre 2026" in veille.explication
    assert dates.jour("hier", MARDI).date == date(2026, 11, 16)
    assert dates.jour("demain", MARDI).date == date(2026, 11, 18)
    assert dates.jour("après-demain", MARDI).date == date(2026, 11, 19)
    assert dates.jour("dans 3 jours", MARDI).date == date(2026, 11, 20)
    assert dates.jour("dans deux semaines", MARDI).date == date(2026, 12, 1)
    assert dates.jour("il y a 2 jours", MARDI).date == date(2026, 11, 15)
    assert dates.jour("mardi", MARDI).date == date(2026, 11, 24)                      # le prochain, pas aujourd'hui
    assert dates.jour("ce mardi", MARDI).date == MARDI
    assert dates.jour("lundi", MARDI, sens="passe").date == date(2026, 11, 16)
    assert dates.jour("vendredi dernier", MARDI).date == date(2026, 11, 13)
    assert dates.jour("le 12", MARDI).date == date(2026, 12, 12)                      # futur : mois prochain
    assert dates.jour("le 12", MARDI, sens="passe").date == date(2026, 11, 12)
    assert dates.jour("12 décembre", MARDI).date == date(2026, 12, 12)
    assert dates.jour("3 mars", MARDI).date == date(2027, 3, 3)
    assert dates.jour("3 mars", MARDI, sens="passe").date == date(2026, 3, 3)
    assert dates.jour("20/11", MARDI).date == date(2026, 11, 20)
    assert dates.jour("vendredi 21", MARDI) is None                                  # incohérent : on ne devine pas
    assert dates.jour("à la saint-glinglin", MARDI) is None
    assert dates.jour("vendredi", MARDI).libelle == "vendredi 20 novembre 2026"
    assert dates.heure("à 18h30") == "18:30" and dates.heure("vers 9 h") == "09:00" and dates.heure("midi") == "12:00"
    assert dates.heure("le matin") is None


def test_periodes_des_questions():
    p = dates.periode("cette année", MARDI)
    assert (p.debut, p.fin) == (date(2026, 1, 1), date(2027, 1, 1))
    p = dates.periode("en octobre", MARDI)
    assert (p.debut, p.fin) == (date(2026, 10, 1), date(2026, 11, 1)) and p.libelle == "octobre 2026"
    assert dates.periode("décembre", MARDI).debut == date(2025, 12, 1)               # décembre n'est pas encore là
    assert dates.periode("le mois dernier", MARDI).debut == date(2026, 10, 1)
    assert dates.periode("ce mois-ci", MARDI).debut == date(2026, 11, 1)
    assert dates.periode("l'année dernière", MARDI).debut == date(2025, 1, 1)
    assert dates.periode("2025", MARDI).fin == date(2026, 1, 1)
    p = dates.periode("les 30 derniers jours", MARDI)
    assert p.debut == date(2026, 10, 19) and p.fin == date(2026, 11, 18)
    assert dates.periode("hier", MARDI).debut == date(2026, 11, 16)
    assert dates.periode("du temps des dinosaures", MARDI) is None


# --- lecture des réponses et taille des textes --------------------------------------------

def test_lecture_des_reponses_json():
    assert lire_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert lire_json('Voici : {"a": 2} voilà') == {"a": 2}
    with pytest.raises(ReponseIllisible):
        lire_json("pas de JSON ici")
    with pytest.raises(ReponseIllisible):
        lire_json("[1, 2]")


def test_textes_longs_resserres_ou_decoupes():
    lignes = [f"Mentions légales ligne {n} sans chiffre" if n % 2 else f"Article {n}   {n},99" for n in range(600)]
    lignes.append("TOTAL TTC   9 999,99")
    texte = "\n".join(lignes)
    court, raccourci = resserrer(texte, 3000)
    assert raccourci and len(court) <= 3000 + 10 and "[…]" in court
    assert court.startswith("Article 0") and court.endswith("TOTAL TTC   9 999,99")     # le total est gardé
    assert "Article 102   102,99" in court and "Article 300   300,99" not in court
    assert resserrer("court", 3000) == ("court", False)
    morceaux = decouper(texte, 2000)
    assert len(morceaux) > 5 and all(len(m) <= 2000 for m in morceaux)
    assert morceaux[0].startswith("Article 0") and lignes[-1] in morceaux[-1]
