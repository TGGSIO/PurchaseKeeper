"""Retours : achats dont le délai de rétractation court encore, retours en cours, remboursements.

Rappels indicatifs, pas des conseils juridiques.
"""

from __future__ import annotations

from datetime import date

from . import achats
from .base import Base, maintenant
from .langues import tr

STATUTS = {
    "": tr("Pas de retour prévu"),
    "a_renvoyer": tr("À renvoyer"),
    "renvoye": tr("Renvoyé"),
    "remboursement_attendu": tr("Remboursement attendu"),
    "rembourse": tr("Remboursé"),
    "garde": tr("Je le garde"),
}

_SELECT = ("SELECT a.*, c.nom AS categorie, c.depreciation AS depreciation, m.nom AS magasin FROM achats a "
           "LEFT JOIN categories c ON c.id = a.categorie_id LEFT JOIN magasins m ON m.id = a.magasin_id ")


def delais_en_cours(db: Base, aujourd_hui: date | None = None) -> list[tuple]:
    """(achat, InfoRetour) des achats à distance encore renvoyables, les plus urgents d'abord.

    Un achat marqué « à renvoyer » reste dans la liste même après la fin du délai,
    pour qu'on voie bien « Délai dépassé ».
    """
    resultat = []
    for a in db.tous(_SELECT + "WHERE ((a.en_ligne = 1 AND a.retour_statut = '') OR a.retour_statut = 'a_renvoyer') "
                               "AND a.etat NOT IN ('vendu', 'donné')"):
        info = achats.retour(a, aujourd_hui)
        if info.ouvert or a["retour_statut"] == "a_renvoyer":
            resultat.append((a, info))
    # Les retours sans délai légal (achat en magasin déclaré « à renvoyer ») passent en dernier.
    resultat.sort(key=lambda couple: 9999 if couple[1].jours_restants is None else couple[1].jours_restants)
    return resultat


def en_cours(db: Base) -> list:
    """Objets renvoyés, en attente du remboursement."""
    return db.tous(_SELECT + "WHERE a.retour_statut IN ('renvoye', 'remboursement_attendu') "
                             "ORDER BY a.retour_date_envoi DESC")


def termines(db: Base) -> list:
    return db.tous(_SELECT + "WHERE a.retour_statut = 'rembourse' ORDER BY a.retour_date_remboursement DESC")


def definir_statut(db: Base, achat_id: int, statut: str, **details) -> None:
    """Change le statut de retour. `details` : date_envoi, transporteur, suivi, montant, date_remboursement."""
    if statut not in STATUTS:
        raise ValueError(tr("Statut de retour inconnu : {0}", statut))
    maj = {"retour_statut": statut, "modifie_le": maintenant()}
    for cle in ("date_envoi", "transporteur", "suivi", "montant", "date_remboursement"):
        if cle in details:
            maj[f"retour_{cle}"] = details[cle]
    if statut in ("", "a_renvoyer", "garde"):
        maj.update({"retour_date_envoi": None, "retour_transporteur": None, "retour_suivi": None,
                    "retour_montant": None, "retour_date_remboursement": None})
    db.modifier("achats", achat_id, maj)
