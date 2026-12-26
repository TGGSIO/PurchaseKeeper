"""Garanties, délais de retour, valeur de revente, répétitions."""

from datetime import date

from inventaire import regles
from inventaire.regles import (ajouter_mois, duree_humaine, info_garantie, info_retour, occurrence_suivante,
                               occurrences, resultat_vente, valeur_revente)


# --- Dates --------------------------------------------------------------------------------

def test_ajouter_mois_reste_dans_le_mois():
    assert ajouter_mois(date(2024, 1, 31), 1) == date(2024, 2, 29)   # année bissextile
    assert ajouter_mois(date(2023, 1, 31), 1) == date(2023, 2, 28)
    assert ajouter_mois(date(2024, 11, 15), 3) == date(2025, 2, 15)
    assert ajouter_mois(date(2024, 2, 29), 24) == date(2026, 2, 28)


def test_duree_humaine():
    assert duree_humaine(date(2024, 1, 1), date(2025, 4, 1)) == "1 an 3 mois"
    assert duree_humaine(date(2024, 1, 1), date(2026, 1, 1)) == "2 ans"
    assert duree_humaine(date(2024, 1, 1), date(2024, 3, 6)) == "2 mois 5 jours"
    assert duree_humaine(date(2024, 1, 1), date(2024, 1, 13)) == "12 jours"
    assert duree_humaine(date(2024, 1, 1), date(2024, 1, 2)) == "1 jour"
    assert duree_humaine(date(2024, 1, 1), date(2024, 2, 1)) == "1 mois"


# --- Retours ------------------------------------------------------------------------------

def test_retour_achat_en_magasin_sans_droit_de_retractation():
    info = info_retour(False, "2024-03-01", date(2024, 3, 2))
    assert not info.applicable and info.fin is None and not info.ouvert
    assert "magasin" in info.texte


def test_retour_part_de_la_reception_pas_de_l_achat():
    # Reçu le 10 mars : dernier jour le 24 mars, quelle que soit la date d'achat.
    info = info_retour(True, "2024-03-10", date(2024, 3, 14))
    assert info.fin == date(2024, 3, 24)
    assert info.jours_restants == 10
    assert info.texte == "Retour possible encore 10 jours"
    assert info.niveau == "ok"


def test_retour_pas_encore_recu():
    info = info_retour(True, None, date(2024, 3, 14))
    assert info.applicable and info.fin is None and info.niveau == "attente" and not info.ouvert


def test_retour_couleurs_et_textes():
    recu = "2024-03-10"  # fin le 24
    assert info_retour(True, recu, date(2024, 3, 10)).jours_restants == 14
    orange = info_retour(True, recu, date(2024, 3, 18))   # 6 jours
    assert orange.niveau == "orange" and orange.texte == "Plus que 6 jours !"
    rouge = info_retour(True, recu, date(2024, 3, 22))    # 2 jours
    assert rouge.niveau == "rouge" and rouge.texte == "Plus que 2 jours !"
    un = info_retour(True, recu, date(2024, 3, 23))
    assert un.texte == "Plus que 1 jour !"
    dernier = info_retour(True, recu, date(2024, 3, 24))
    assert dernier.jours_restants == 0 and dernier.ouvert and "Dernier jour" in dernier.texte
    depasse = info_retour(True, recu, date(2024, 3, 25))
    assert depasse.texte == "Délai dépassé" and depasse.niveau == "depasse" and not depasse.ouvert


# --- Garanties ----------------------------------------------------------------------------

def test_garantie_neuf_deux_ans_depuis_la_reception():
    info = info_garantie("2024-03-01", "2024-03-10", occasion=False, aujourd_hui=date(2024, 12, 10))
    assert info.debut == date(2024, 3, 10)
    assert info.fin_legale == date(2026, 3, 10)
    assert info.fin == date(2026, 3, 10)
    assert info.niveau == "ok" and info.active
    assert info.texte == "Garantie jusqu'au 10/03/2026 (il reste 1 an 3 mois)"


def test_garantie_occasion_un_an():
    info = info_garantie("2024-03-01", None, occasion=True, aujourd_hui=date(2024, 6, 1))
    assert info.debut == date(2024, 3, 1)          # sans réception, on part de l'achat
    assert info.fin == date(2025, 3, 1)


def test_garantie_commerciale_plus_longue():
    info = info_garantie("2024-03-01", "2024-03-01", False, mois_commerciale=60, aujourd_hui=date(2026, 6, 1))
    assert info.fin_legale == date(2026, 3, 1)
    assert info.fin_commerciale == date(2029, 3, 1)
    assert info.fin == date(2029, 3, 1) and info.active


def test_garantie_commerciale_plus_courte_ne_reduit_pas_la_legale():
    info = info_garantie("2024-03-01", None, False, mois_commerciale=12, aujourd_hui=date(2024, 6, 1))
    assert info.fin == date(2026, 3, 1)


def test_garantie_orange_sous_90_jours_puis_rouge():
    orange = info_garantie("2022-03-10", None, False, aujourd_hui=date(2024, 1, 10))   # reste 60 jours
    assert orange.niveau == "orange" and orange.jours_restants == 60
    limite = info_garantie("2022-03-10", None, False, aujourd_hui=date(2023, 12, 11))  # reste 90 jours
    assert limite.jours_restants == 90 and limite.niveau == "ok"
    dernier = info_garantie("2022-03-10", None, False, aujourd_hui=date(2024, 3, 10))
    assert dernier.active and "dernier jour" in dernier.texte
    rouge = info_garantie("2022-03-10", None, False, aujourd_hui=date(2024, 3, 11))
    assert rouge.niveau == "rouge" and not rouge.active
    assert rouge.texte == "Garantie expirée depuis le 10/03/2024"


def test_garantie_sans_date():
    info = info_garantie(None, None, False)
    assert info.niveau == "inconnue" and info.fin is None and not info.active


# --- Revente ------------------------------------------------------------------------------

def test_revente_perte_plus_rapide_pour_l_informatique_que_pour_les_outils():
    jour = date(2026, 3, 12)
    informatique = valeur_revente(1000, "2024-03-12", 25, aujourd_hui=jour)
    outils = valeur_revente(1000, "2024-03-12", 8, aujourd_hui=jour)
    assert informatique < outils
    assert abs(informatique - 1000 * 0.9 * 0.75 ** 2) < 1
    assert abs(outils - 1000 * 0.9 * 0.92 ** 2) < 1


def test_revente_neuf_occasion_plancher_et_cas_limites():
    jour = date(2024, 3, 12)
    assert valeur_revente(500, "2024-03-12", 20, occasion=False, aujourd_hui=jour) == 450.0
    assert valeur_revente(500, "2024-03-12", 20, occasion=True, aujourd_hui=jour) == 500.0
    # Très vieux : jamais sous 5 % du prix.
    assert valeur_revente(500, "1995-01-01", 30, aujourd_hui=jour) == 25.0
    assert valeur_revente(None, "2024-01-01", 20) == 0.0
    assert valeur_revente(100, "2024-01-01", 100, aujourd_hui=jour) == 0.0    # abonnements
    assert valeur_revente(100, None, 20, occasion=True, aujourd_hui=jour) == 100.0


def test_resultat_vente():
    assert resultat_vente(500, 350, 20) == -170
    assert resultat_vente(100, 150, 10) == 40
    assert resultat_vente(None, 50, None) == 50


# --- Répétitions --------------------------------------------------------------------------

def test_occurrence_suivante():
    assert occurrence_suivante(date(2024, 1, 31), "mois") == date(2024, 2, 29)
    assert occurrence_suivante(date(2024, 1, 1), "semaine") == date(2024, 1, 8)
    assert occurrence_suivante(date(2024, 2, 29), "an") == date(2025, 2, 28)
    assert occurrence_suivante(date(2024, 1, 15), "trimestriel") == date(2024, 4, 15)
    assert occurrence_suivante(date(2024, 1, 1), "aucune") is None


def test_occurrences_dans_une_periode():
    # Un rappel du 31 revient le 31 quand le mois le permet (pas de glissement vers le 28).
    jours = occurrences(date(2024, 1, 31), "mois", date(2024, 1, 1), date(2024, 4, 30))
    assert jours == [date(2024, 1, 31), date(2024, 2, 29), date(2024, 3, 31), date(2024, 4, 30)]
    assert occurrences(date(2024, 1, 1), "aucune", date(2024, 1, 1), date(2024, 12, 31)) == [date(2024, 1, 1)]
    assert occurrences(date(2024, 1, 1), "aucune", date(2024, 2, 1), date(2024, 12, 31)) == []
    hebdo = occurrences(date(2024, 1, 1), "hebdomadaire", date(2024, 1, 10), date(2024, 1, 31))
    assert hebdo == [date(2024, 1, 15), date(2024, 1, 22), date(2024, 1, 29)]
    arret = occurrences(date(2024, 1, 5), "mensuel", date(2024, 1, 1), date(2024, 12, 31), limite=date(2024, 3, 31))
    assert arret == [date(2024, 1, 5), date(2024, 2, 5), date(2024, 3, 5)]


def test_cout_mensuel():
    assert regles.cout_mensuel(120, "annuel") == 10
    assert regles.cout_mensuel(30, "trimestriel") == 10
    assert regles.cout_mensuel(9.99, "mensuel") == 9.99
    assert round(regles.cout_mensuel(3, "hebdomadaire"), 2) == 13.0
