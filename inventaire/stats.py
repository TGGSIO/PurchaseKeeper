"""Statistiques de dépenses.

Une dépense = le prix TTC d'un achat, comptée à sa date d'achat.
Un achat renvoyé et remboursé est diminué du montant remboursé.
Les abonnements sont suivis à part (section Abonnements).
"""

from __future__ import annotations

from datetime import date, timedelta

from . import achats
from .base import Base
from .regles import ajouter_mois
from .langues import tr

# Dépense nette d'un achat.
NET = ("(COALESCE(a.prix_ttc, 0) - CASE WHEN a.retour_statut = 'rembourse' "
       "THEN COALESCE(a.retour_montant, a.prix_ttc, 0) ELSE 0 END)")

SEUIL_BUDGET_ALERTE = 80
SEUIL_BUDGET_DEPASSE = 100


def bornes_mois(annee: int, mois: int) -> tuple[str, str]:
    debut = date(annee, mois, 1)
    return debut.isoformat(), ajouter_mois(debut, 1).isoformat()


def bornes_annee(annee: int) -> tuple[str, str]:
    return f"{annee}-01-01", f"{annee + 1}-01-01"


def total(db: Base, debut: str, fin: str) -> float:
    """Dépenses nettes du `debut` (inclus) au `fin` (exclu)."""
    return round(db.valeur(f"SELECT SUM({NET}) FROM achats a WHERE a.date_achat >= ? AND a.date_achat < ?",
                           (debut, fin), 0.0), 2)


def total_mois(db: Base, annee: int, mois: int) -> float:
    return total(db, *bornes_mois(annee, mois))


def total_annee(db: Base, annee: int) -> float:
    return total(db, *bornes_annee(annee))


def total_annee_a_date(db: Base, jour: date, annee: int | None = None) -> float:
    """Dépenses du 1er janvier jusqu'au même jour de l'année demandée (pour comparer deux années)."""
    annee = annee or jour.year
    try:
        fin = date(annee, jour.month, jour.day)
    except ValueError:  # 29 février
        fin = date(annee, jour.month, 28)
    return total(db, f"{annee}-01-01", (fin + timedelta(days=1)).isoformat())


def par_mois(db: Base, annee: int) -> list[float]:
    """Les 12 totaux mensuels d'une année."""
    totaux = [0.0] * 12
    lignes = db.tous(f"SELECT substr(a.date_achat, 6, 2) AS mois, SUM({NET}) AS total FROM achats a "
                     "WHERE a.date_achat >= ? AND a.date_achat < ? GROUP BY mois", bornes_annee(annee))
    for l in lignes:
        if (l["mois"] or "").isdigit() and 1 <= int(l["mois"]) <= 12:
            totaux[int(l["mois"]) - 1] = round(l["total"] or 0, 2)
    return totaux


def par_categorie(db: Base, debut: str, fin: str) -> list[tuple[str, float]]:
    lignes = db.tous(f"SELECT COALESCE(c.nom, 'Sans catégorie') AS groupe, SUM({NET}) AS total FROM achats a "
                     "LEFT JOIN categories c ON c.id = a.categorie_id "
                     "WHERE a.date_achat >= ? AND a.date_achat < ? GROUP BY groupe "
                     "HAVING total != 0 ORDER BY total DESC, groupe", (debut, fin))
    return [(l["groupe"], round(l["total"], 2)) for l in lignes]


def par_magasin(db: Base, debut: str, fin: str) -> list[tuple[str, float]]:
    lignes = db.tous(f"SELECT COALESCE(m.nom, 'Magasin inconnu') AS groupe, SUM({NET}) AS total FROM achats a "
                     "LEFT JOIN magasins m ON m.id = a.magasin_id "
                     "WHERE a.date_achat >= ? AND a.date_achat < ? GROUP BY groupe "
                     "HAVING total != 0 ORDER BY total DESC, groupe", (debut, fin))
    return [(l["groupe"], round(l["total"], 2)) for l in lignes]


def par_annee(db: Base) -> list[tuple[int, float, int]]:
    """(année, total, nombre d'achats), de la plus récente à la plus ancienne."""
    lignes = db.tous(f"SELECT substr(a.date_achat, 1, 4) AS an, SUM({NET}) AS total, COUNT(*) AS nb "
                     "FROM achats a WHERE a.date_achat IS NOT NULL AND a.date_achat != '' "
                     "GROUP BY an ORDER BY an DESC")
    return [(int(l["an"]), round(l["total"] or 0, 2), l["nb"]) for l in lignes if (l["an"] or "").isdigit()]


def plus_chers(db: Base, nombre: int = 10, annee: int | None = None) -> list:
    condition, params = "", []
    if annee:
        condition = "AND a.date_achat >= ? AND a.date_achat < ?"
        params = list(bornes_annee(annee))
    return db.tous("SELECT a.id, a.nom, a.prix_ttc, a.date_achat, c.nom AS categorie, m.nom AS magasin "
                   "FROM achats a LEFT JOIN categories c ON c.id = a.categorie_id "
                   "LEFT JOIN magasins m ON m.id = a.magasin_id "
                   f"WHERE a.prix_ttc IS NOT NULL {condition} ORDER BY a.prix_ttc DESC LIMIT ?",
                   (*params, nombre))


def evolution(actuel: float, precedent: float) -> float | None:
    """Écart en % par rapport à la période précédente. None si la comparaison n'a pas de sens."""
    if not precedent:
        return None
    return round((actuel - precedent) / abs(precedent) * 100, 1)


def mois_precedent(annee: int, mois: int) -> tuple[int, int]:
    return (annee - 1, 12) if mois == 1 else (annee, mois - 1)


def valeur_totale(db: Base, aujourd_hui: date | None = None) -> dict:
    """Valeur de revente estimée de tout ce que je possède encore."""
    objets = achats.possedes(db)
    return {
        "nombre": len(objets),
        "prix_achat": round(sum(o["prix_ttc"] or 0 for o in objets), 2),
        "valeur": round(sum(achats.valeur_estimee(db, o, aujourd_hui) for o in objets), 2),
    }


def niveau_budget(depense: float, budget: float) -> str:
    """ok, alerte (80 % atteint) ou depasse (100 % atteint)."""
    if budget <= 0:
        return "ok"
    pct = depense / budget * 100
    if pct >= SEUIL_BUDGET_DEPASSE:
        return "depasse"
    if pct >= SEUIL_BUDGET_ALERTE:
        return "alerte"
    return "ok"


def budgets(db: Base, annee: int, mois: int) -> list[dict]:
    """État du budget global puis des budgets par catégorie pour un mois."""
    debut, fin = bornes_mois(annee, mois)
    resultat = []
    budget_global = db.param_nombre("budget_mensuel", 0)
    if budget_global > 0:
        depense = total(db, debut, fin)
        resultat.append({"cle": "global", "nom": tr("Budget global"), "depense": depense, "budget": budget_global,
                         "pct": round(depense / budget_global * 100, 1),
                         "niveau": niveau_budget(depense, budget_global)})
    depenses = dict(par_categorie(db, debut, fin))
    for cat in db.tous("SELECT id, nom, budget FROM categories WHERE budget IS NOT NULL AND budget > 0 "
                       "ORDER BY ordre, nom"):
        depense = depenses.get(cat["nom"], 0.0)
        resultat.append({"cle": f"cat{cat['id']}", "nom": cat["nom"], "depense": depense,
                         "budget": cat["budget"], "pct": round(depense / cat["budget"] * 100, 1),
                         "niveau": niveau_budget(depense, cat["budget"])})
    return resultat
