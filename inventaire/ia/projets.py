"""L'IA locale propose un projet pour un achat importé (« Mon PC » pour une carte graphique…).

Elle ne fait que PROPOSER : la proposition attend « Rattacher » dans la fiche de l'achat ou la page Projets.
Le code vérifie que le projet proposé est bien un des projets en cours (sinon : correction demandée, 2 fois au
plus, puis aucune proposition).
"""

from __future__ import annotations

import json

from ..outils import sans_accents
from .verification import Erreur, avec_corrections

TACHE = "[tache:projet]"
SYSTEME = ("Tu aides à ranger un achat dans un des projets de l'utilisateur. Réponds uniquement en JSON : "
           "{\"projet\": nom EXACT d'un projet de la liste, ou null si aucun ne convient vraiment, \"raison\": une "
           "phrase courte, \"sur\": true ou false}. Dans le doute, réponds null.")


def proposer(client, titre: str, projets: list[tuple[int, str, str]], corrections: int = 2) -> tuple[int, str] | None:
    """(projet, raison) ou None. `projets` : [(id, nom, description)] des projets en cours."""
    if not projets:
        return None
    liste = "\n".join(f"- {nom}" + (f" : {description}" if description else "") for _, nom, description in projets)
    messages = [{"role": "system", "content": SYSTEME},
                {"role": "user", "content": f"{TACHE}\nProjets :\n{liste}\nAchat : {titre}\n"
                                            f"Format : {json.dumps({'projet': None, 'raison': '', 'sur': True})}"}]
    resultat, _, _, erreurs = avec_corrections(client, messages, lambda d: analyser(d, projets), corrections)
    if erreurs or resultat is None:
        return None
    return resultat


def analyser(donnees, projets: list[tuple[int, str, str]]):
    if not isinstance(donnees, dict):
        return None, [Erreur("", "la réponse doit être un objet JSON")]
    nom = str(donnees.get("projet") or "").strip()
    if not nom or donnees.get("sur") is False:
        return None, []
    trouve = next((p for p in projets if sans_accents(p[1]) == sans_accents(nom)), None)
    if trouve is None:
        return None, [Erreur("projet", f"« {nom} » n'est pas dans la liste des projets : recopie un nom exact ou null")]
    raison = str(donnees.get("raison") or "").strip() or "proposé par l'IA locale"
    return (trouve[0], raison[:160]), []
