"""Alertes automatiques : fin du délai de retour, fin de garantie, budgets.

Chaque alerte a une clé unique enregistrée dans la base : elle n'est envoyée qu'une fois.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from . import achats, regles, stats
from .base import ETATS_POSSEDES, Base, maintenant
from .outils import MOIS, date_fr, euro, pluriel


@dataclass
class Alerte:
    cle: str
    titre: str
    message: str
    niveau: str = "info"   # info, attention, urgent


def _palier(jours_restants: int, paliers: tuple[int, ...]) -> int | None:
    """Plus petit palier déjà atteint : à 5 jours de la fin avec (7, 3, 1), c'est le palier 7."""
    atteints = [p for p in paliers if jours_restants <= p]
    return min(atteints) if atteints else None


def calculer(db: Base, aujourd_hui: date | None = None) -> list[Alerte]:
    """Toutes les alertes valables aujourd'hui (déjà envoyées ou non)."""
    aujourd_hui = aujourd_hui or date.today()
    resultat: list[Alerte] = []
    marques = ", ".join("?" for _ in ETATS_POSSEDES)
    for a in db.tous(f"SELECT * FROM achats WHERE etat IN ({marques})", ETATS_POSSEDES):
        # Retours : seulement tant qu'on n'a ni renvoyé l'objet ni décidé de le garder.
        if a["retour_statut"] in ("", "a_renvoyer"):
            retour = achats.retour(a, aujourd_hui)
            if retour.ouvert:
                palier = _palier(retour.jours_restants, regles.ALERTES_RETOUR)
                if palier is not None:
                    resultat.append(Alerte(
                        f"retour:{a['id']}:{palier}", f"Retour : {a['nom']}",
                        f"{retour.texte} (jusqu'au {date_fr(retour.fin)}).",
                        "urgent" if palier <= 3 else "attention"))
        garantie = achats.garantie(a, aujourd_hui)
        if garantie.active:
            palier = _palier(garantie.jours_restants, regles.ALERTES_GARANTIE)
            if palier is not None:
                reste = "aujourd'hui" if garantie.jours_restants == 0 else \
                    f"dans {pluriel(garantie.jours_restants, 'jour')}"
                resultat.append(Alerte(
                    f"garantie:{a['id']}:{palier}", f"Garantie : {a['nom']}",
                    f"La garantie se termine {reste} (le {date_fr(garantie.fin)}).",
                    "urgent" if palier <= 7 else "attention"))
    mois = f"{aujourd_hui.year}-{aujourd_hui.month:02d}"
    for b in stats.budgets(db, aujourd_hui.year, aujourd_hui.month):
        if b["niveau"] == "ok":
            continue
        seuil = 100 if b["niveau"] == "depasse" else 80
        verbe = "est dépassé" if seuil == 100 else "est utilisé à 80 %"
        resultat.append(Alerte(
            f"budget:{b['cle']}:{mois}:{seuil}", f"{b['nom']} — {MOIS[aujourd_hui.month - 1]}",
            f"Le budget {verbe} : {euro(b['depense'])} dépensés sur {euro(b['budget'])}.",
            "urgent" if seuil == 100 else "attention"))
    # Projets (1.8) : 80 % puis 100 % du budget, une seule fois par seuil (pas par mois).
    from . import projets
    for cle, titre, message, niveau in projets.alertes_budget(db):
        resultat.append(Alerte(cle, titre, message, niveau))
    return resultat


def nouvelles(db: Base, aujourd_hui: date | None = None) -> list[Alerte]:
    """Alertes à afficher maintenant ; elles sont notées comme envoyées et ne reviendront plus."""
    a_envoyer = []
    for alerte in calculer(db, aujourd_hui):
        if db.un("SELECT 1 FROM alertes_envoyees WHERE cle = ?", (alerte.cle,)):
            continue
        db.executer("INSERT OR IGNORE INTO alertes_envoyees (cle, date) VALUES (?, ?)", (alerte.cle, maintenant()))
        a_envoyer.append(alerte)
    return a_envoyer
