"""Lecture d'une page de garantie ou d'un manuel : durée de garantie, exclusions, conditions de retour.

Chaque information est accompagnée de la phrase source, que le code retrouve dans le document (sinon
elle est écartée). La durée est contrôlée : « 2 ans » dans la phrase doit donner 24 mois. Les longs
documents sont découpés ; seuls les passages qui parlent de garantie ou de retour sont envoyés.
"""

from __future__ import annotations

import json
import re
from datetime import date

from ..outils import sans_accents
from . import controles
from .client import CARACTERES_MAX, decouper
from .verification import ORANGE, Erreur, Proposition, Resultat, avec_corrections, finaliser

TACHE = "[tache:document]"
MORCEAUX_MAX = 6
_MOTS_UTILES = re.compile(r"garanti|warrant|exclu|retour|rembours|retract|defaut|panne|sav|conditions|duree|"
                          r"reparation|echange", re.I)
_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
            "neuf": 9, "dix": 10, "douze": 12, "quinze": 15, "dix-huit": 18, "vingt-quatre": 24, "trente": 30,
            "trente-six": 36, "quarante-huit": 48, "soixante": 60}
LISTES = {"exclusions": "Exclusion", "conditions_retour": "Condition de retour", "autres": "À savoir"}

SYSTEME = (
    "Tu lis un extrait de document de garantie, de conditions de vente ou de manuel. Tu en tires : la durée de "
    "la garantie, les exclusions (ce qui n'est pas couvert), les conditions de retour, et d'autres informations "
    "utiles (comment faire jouer la garantie, contact). Pour CHAQUE information, recopie mot pour mot la phrase "
    "du document dans \"phrase\". N'invente rien : si une information n'est pas dans l'extrait, mets null ou une "
    "liste vide. Réponds uniquement en JSON.")


def mois_dans(texte: str) -> set[int]:
    """Durées écrites dans une phrase, en mois (« 2 ans » -> 24, « 6 mois » -> 6, « deux ans » -> 24)."""
    t = sans_accents(texte or "")
    trouves = set()
    for nombre, unite in re.findall(r"(\d{1,3}|[a-z]+(?:-[a-z]+)?)\s*(?:\(\s*\d+\s*\))?\s*(ans?|annees?|mois)\b", t):
        n = int(nombre) if nombre.isdigit() else _NOMBRES.get(nombre)
        if n:
            trouves.add(n if unite == "mois" else n * 12)
    return trouves


def morceaux_utiles(texte: str) -> list[str]:
    morceaux = decouper(texte, CARACTERES_MAX)
    utiles = [m for m in morceaux if _MOTS_UTILES.search(sans_accents(m))]
    return (utiles or morceaux)[:MORCEAUX_MAX]


def lire(client, texte: str, aujourd_hui: date | None = None, corrections: int = 2, progression=None) -> Resultat:
    """Informations du document, chacune avec sa phrase source retrouvée dans le texte complet."""
    texte = texte or ""
    final = Resultat()
    exemple = {"duree_garantie": {"valeur": "2 ans", "mois": 24, "phrase": "phrase exacte", "sur": True},
               "exclusions": [{"texte": "résumé court", "phrase": "phrase exacte"}],
               "conditions_retour": [], "autres": []}
    morceaux = morceaux_utiles(texte)
    compteurs = {cle: 0 for cle in LISTES}
    vues: set[tuple[int, int]] = set()
    for rang, morceau in enumerate(morceaux, start=1):
        if progression:
            progression(rang - 1, len(morceaux), f"lecture du passage {rang} sur {len(morceaux)}…")
        messages = [{"role": "system", "content": SYSTEME},
                    {"role": "user", "content": f"{TACHE}\nExtrait {rang} sur {len(morceaux)} :\n<<<\n{morceau}\n>>>\n"
                                                f"Format : {json.dumps(exemple, ensure_ascii=False)}"}]
        resultat, essais, compte, erreurs = avec_corrections(
            client, messages, lambda d, m=morceau: analyser(d, m, texte), corrections)
        resultat = finaliser(resultat or Resultat(), essais, compte, erreurs)
        final.corrections = max(final.corrections, resultat.corrections)
        for cle, p in resultat.propositions.items():
            if p.statut == "rouge":
                continue                     # phrase introuvable : l'information est écartée
            if p.position and p.position in vues:
                continue
            if p.position:
                vues.add(p.position)
            if cle == "duree":
                actuelle = final.propositions.get("duree")
                if actuelle is None or (actuelle.statut != "vert" and p.statut == "vert"):
                    final.propositions["duree"] = p
                continue
            sorte = cle.rstrip("0123456789")
            compteurs[sorte] += 1
            p.cle = f"{sorte}{compteurs[sorte]}"
            final.propositions[p.cle] = p
        final.erreurs.extend(e for e in resultat.erreurs if e not in final.erreurs)
    nombre = len(final.propositions)
    final.message = (f"{nombre} information{'s' if nombre > 1 else ''} trouvée{'s' if nombre > 1 else ''}, "
                     "chacune avec sa phrase source." if nombre else
                     "Aucune information de garantie ou de retour trouvée dans ce document.")
    return final


def analyser(donnees: dict, morceau: str, texte_complet: str) -> tuple[Resultat, list[Erreur]]:
    resultat, erreurs = Resultat(), []
    if not isinstance(donnees, dict):
        return resultat, [Erreur("", "la réponse doit être un objet JSON")]
    duree = donnees.get("duree_garantie")
    if isinstance(duree, dict) and (duree.get("mois") or duree.get("valeur")):
        phrase = str(duree.get("phrase") or "")
        mois = controles.lire_nombre(duree.get("mois"))
        p = Proposition("duree", "Durée de la garantie", source=phrase)
        position = controles.localiser(phrase, morceau) if phrase else None
        if position is None:
            erreurs.append(Erreur("duree", "durée de garantie : la phrase citée n'apparaît pas dans le texte", True))
        else:
            p.position = controles.localiser(phrase, texte_complet)
            ecrits = mois_dans(phrase)
            if mois is None or mois != int(mois) or not 1 <= mois <= 120:
                erreurs.append(Erreur("duree", f"durée de garantie : « {duree.get('mois')} » mois n'est pas plausible"))
            elif int(mois) not in ecrits:
                erreurs.append(Erreur("duree", f"durée de garantie : {int(mois)} mois ne correspond pas à la phrase citée"
                                               + (f" (elle indique {', '.join(str(x) for x in sorted(ecrits))} mois)"
                                                  if ecrits else " (aucune durée lisible dedans)")))
        p.valeur = int(mois) if mois and mois == int(mois) else None
        p.raison = str(duree.get("valeur") or "")
        if duree.get("sur") is False:
            erreurs.append(Erreur("duree", "durée de garantie : tu as indiqué un doute ; relis la phrase"))
        resultat.propositions["duree"] = p
    for cle, libelle in LISTES.items():
        elements = donnees.get(cle)
        for numero, element in enumerate(elements if isinstance(elements, list) else [], start=1):
            if not isinstance(element, dict):
                continue
            phrase = str(element.get("phrase") or "").strip()
            resume = str(element.get("texte") or phrase).strip()
            if not resume:
                continue
            p = Proposition(f"{cle}{numero}", libelle, valeur=resume, source=phrase)
            if not phrase or controles.localiser(phrase, morceau) is None:
                erreurs.append(Erreur(p.cle, f"{libelle.lower()} « {resume[:60]} » : la phrase citée n'apparaît pas "
                                             "dans le texte ; recopie-la mot pour mot", True))
            else:
                p.position = controles.localiser(phrase, texte_complet)
                # Le résumé ne doit pas apporter de chiffre absent de la phrase.
                ajoutes = [n for n in controles.nombres(resume) if not controles.nombre_present(n, phrase)]
                if ajoutes:
                    erreurs.append(Erreur(p.cle, f"{libelle.lower()} : le résumé contient des chiffres absents de la "
                                                 f"phrase ({', '.join(f'{n:g}' for n in ajoutes)})"))
            resultat.propositions[p.cle] = p
    return resultat, erreurs


def resume_duree(resultat: Resultat) -> tuple[int | None, str]:
    """(mois, explication) de la durée trouvée, utilisable seulement si elle est verte ou orange."""
    p = resultat.propositions.get("duree")
    if p is None or p.valeur is None or p.statut == "rouge":
        return None, ""
    return p.valeur, ("vérifiée dans le document" if p.statut != ORANGE else p.texte_statut)
