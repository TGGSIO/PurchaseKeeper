"""Classement automatique : catégorie proposée (avec sa raison), marque et modèle devinés, doublons.

Le modèle propose ; le code contrôle (catégorie parmi les miennes, marque/modèle écrits ou « supposés ») ;
la liste des propositions est cochée par l'utilisateur, puis « Appliquer la sélection ». Les doublons
sont d'abord repérés par le code (même numéro de série, noms proches et même prix ou même date), le
modèle donne seulement son avis ; c'est moi qui décide de fusionner ou d'ignorer.
"""

from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass

from .. import achats
from ..base import Base, maintenant
from ..outils import date_fr, euro, sans_accents
from . import controles
from .verification import Erreur, avec_corrections

TACHE_CLASSEMENT = "[tache:classement]"
TACHE_DOUBLONS = "[tache:doublons]"
TAILLE_LOT = 8
DOUBLONS_MAX = 30


@dataclass
class Suggestion:
    achat_id: int
    nom: str
    champ: str                 # categorie, marque, modele
    valeur: object             # identifiant de catégorie, ou texte
    texte: str                 # valeur affichée
    raison: str
    statut: str                # vert, orange
    actuel: str = ""

    @property
    def cochee(self) -> bool:
        return self.statut == "vert"


@dataclass
class Doublon:
    a: int
    b: int
    nom_a: str
    nom_b: str
    indices: list[str]          # ce qui a été repéré par le code
    certain: bool               # même numéro de série
    avis: str = ""              # avis du modèle
    meme: bool | None = None
    statut: str = "orange"


# --- Objets à analyser --------------------------------------------------------------------

def objets_a_analyser(db: Base) -> list:
    """Objets sans catégorie, sans marque ou sans modèle (les plus récents d'abord)."""
    return db.tous("SELECT a.id, a.nom, a.marque, a.modele, a.categorie_id, c.nom AS categorie FROM achats a "
                   "LEFT JOIN categories c ON c.id = a.categorie_id "
                   "WHERE a.categorie_id IS NULL OR COALESCE(a.marque, '') = '' OR COALESCE(a.modele, '') = '' "
                   "ORDER BY COALESCE(a.date_achat, '') DESC, a.id DESC LIMIT 200")


SYSTEME = (
    "Tu classes des objets achetés. Pour chaque objet : choisis UNE catégorie dans la liste fournie (recopiée "
    "exactement) et explique ton choix en une phrase courte ; indique la marque et le modèle s'ils sont écrits "
    "dans le nom, ou si tu les reconnais avec certitude (mets \"marque_ecrite\"/\"modele_ecrit\" à false quand tu "
    "les déduis). N'invente pas de numéro de modèle. Mets null si tu ne sais pas. Réponds uniquement en JSON.")


def proposer(client, objets: list[dict], categories: list[tuple[int, str]], corrections: int = 2,
             progression=None) -> list[Suggestion]:
    """Propositions pour une liste d'objets {id, nom, marque, modele, categorie_id}. Ne modifie rien."""
    noms_categories = [nom for _, nom in categories]
    suggestions: list[Suggestion] = []
    for debut in range(0, len(objets), TAILLE_LOT):
        lot = objets[debut:debut + TAILLE_LOT]
        if progression:
            progression(debut, len(objets), f"classement de {lot[0]['nom']}…")
        lignes = "\n".join(f"- id {o['id']} : {o['nom']}" + (f" (marque déjà connue : {o['marque']})" if o["marque"] else "")
                           for o in lot)
        exemple = {"objets": [{"id": lot[0]["id"], "categorie": noms_categories[0], "raison": "phrase courte",
                               "marque": None, "marque_ecrite": True, "modele": None, "modele_ecrit": True}]}
        messages = [{"role": "system", "content": SYSTEME},
                    {"role": "user", "content": f"{TACHE_CLASSEMENT}\nCatégories possibles : {', '.join(noms_categories)}\n"
                                                f"Objets :\n{lignes}\nFormat : {json.dumps(exemple, ensure_ascii=False)}"}]
        resultat, _, compte, erreurs = avec_corrections(
            client, messages, lambda d, lot=lot: _analyser(d, lot, categories), corrections)
        restantes = {e.cle for e in erreurs}
        for objet in lot:
            for s in (resultat or {}).get(objet["id"], []):
                if f"objet{objet['id']}" in restantes and s.champ == "categorie":
                    continue                       # catégorie toujours hors liste après corrections : rien proposé
                if compte.get(f"objet{objet['id']}", 0) >= 2 and s.statut == "vert":
                    s.statut, s.raison = "orange", s.raison + " (corrigé 2 fois)"
                suggestions.append(s)
    return suggestions


def _analyser(donnees: dict, lot: list[dict], categories: list[tuple[int, str]]) -> tuple[dict, list[Erreur]]:
    par_nom = {sans_accents(nom): (ident, nom) for ident, nom in categories}
    resultat: dict[int, list[Suggestion]] = {}
    erreurs: list[Erreur] = []
    objets = {o["id"]: o for o in lot}
    reponses = donnees.get("objets") if isinstance(donnees, dict) else None
    for r in reponses if isinstance(reponses, list) else []:
        if not isinstance(r, dict):
            continue
        try:
            ident = int(r.get("id"))
        except (TypeError, ValueError):
            continue
        objet = objets.get(ident)
        if objet is None:
            continue
        cle = f"objet{ident}"
        propres = resultat.setdefault(ident, [])
        categorie = str(r.get("categorie") or "").strip()
        raison = str(r.get("raison") or "").strip()
        if categorie and not objet["categorie_id"]:
            trouvee = par_nom.get(sans_accents(categorie))
            if trouvee is None:
                erreurs.append(Erreur(cle, f"objet {ident} : la catégorie « {categorie} » n'est pas dans la liste ; "
                                           "choisis-en une de la liste, recopiée exactement"))
            else:
                if not raison:
                    erreurs.append(Erreur(cle, f"objet {ident} : donne la raison du choix en une phrase"))
                propres.append(Suggestion(ident, objet["nom"], "categorie", trouvee[0], trouvee[1],
                                          raison or "pas de raison donnée", "vert" if raison else "orange"))
        for champ, ecrit in (("marque", "marque_ecrite"), ("modele", "modele_ecrit")):
            valeur = str(r.get(champ) or "").strip()
            if not valeur or (objet[champ] or "").strip():
                continue
            present = controles.texte_present(valeur, objet["nom"], seuil=1.0)
            ajoutes = set(re.findall(r"\d+", valeur)) - set(re.findall(r"\d+", objet["nom"]))
            suppose = not present or r.get(ecrit) is False
            raison_champ = "écrit dans le nom" if not suppose else "supposé : n'est pas écrit dans le nom"
            if ajoutes:
                raison_champ = f"supposé : les chiffres {', '.join(sorted(ajoutes))} ne sont pas dans le nom"
            propres.append(Suggestion(ident, objet["nom"], champ, valeur, valeur, raison_champ,
                                      "orange" if suppose or ajoutes else "vert"))
    return resultat, erreurs


def appliquer(db: Base, suggestions: list[Suggestion]) -> int:
    """« Appliquer la sélection » : n'écrit que ce que l'utilisateur a coché, et jamais par-dessus une saisie."""
    faits = 0
    for s in suggestions:
        achat = db.lire("achats", s.achat_id)
        if achat is None:
            continue
        colonne = "categorie_id" if s.champ == "categorie" else s.champ
        if achat[colonne] not in (None, ""):
            continue
        achats.enregistrer(db, {colonne: s.valeur}, s.achat_id)
        faits += 1
    return faits


# --- Doublons -----------------------------------------------------------------------------

def _normal(nom: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", sans_accents(nom or "")))


def ignores(db: Base) -> set[tuple[int, int]]:
    try:
        return {tuple(sorted(p)) for p in json.loads(db.param("ia_doublons_ignores", "[]"))}
    except (ValueError, TypeError):
        return set()


def ignorer(db: Base, a: int, b: int) -> None:
    paires = ignores(db) | {tuple(sorted((a, b)))}
    db.definir_param("ia_doublons_ignores", json.dumps(sorted(list(p) for p in paires)))


def candidats_doublons(db: Base) -> list[Doublon]:
    """Paires d'objets peut-être saisis deux fois, repérées par le code."""
    objets = db.tous("SELECT a.*, m.nom AS magasin FROM achats a LEFT JOIN magasins m ON m.id = a.magasin_id "
                     "WHERE a.etat NOT IN ('vendu', 'donné') ORDER BY a.id")
    deja = ignores(db)
    paires = []
    for i, a in enumerate(objets):
        for b in objets[i + 1:]:
            if (a["id"], b["id"]) in deja:
                continue
            indices, certain = [], False
            serie_a, serie_b = controles.compact(a["numero_serie"] or ""), controles.compact(b["numero_serie"] or "")
            if serie_a and serie_a == serie_b:
                indices.append(f"même numéro de série ({a['numero_serie']})")
                certain = True
            ressemblance = difflib.SequenceMatcher(None, _normal(a["nom"]), _normal(b["nom"])).ratio()
            if ressemblance >= 0.6:
                indices.append(f"noms proches ({ressemblance:.0%})")
                if a["prix_ttc"] and b["prix_ttc"] and abs(a["prix_ttc"] - b["prix_ttc"]) <= max(1.0, a["prix_ttc"] * 0.01):
                    indices.append(f"même prix ({euro(a['prix_ttc'])})")
                if a["date_achat"] and b["date_achat"] and abs(
                        (_jour(a["date_achat"]) - _jour(b["date_achat"])).days) <= 10:
                    indices.append("achetés à quelques jours d'écart" if a["date_achat"] != b["date_achat"]
                                   else f"même date ({date_fr(a['date_achat'])})")
            if certain or len(indices) >= 2:
                paires.append(Doublon(a["id"], b["id"], a["nom"], b["nom"], indices, certain,
                                      statut="vert" if certain else "orange"))
    paires.sort(key=lambda d: (not d.certain, -len(d.indices)))
    return paires[:DOUBLONS_MAX]


def _jour(texte: str):
    from datetime import date
    return date.fromisoformat(texte[:10])


SYSTEME_DOUBLONS = (
    "On te montre des paires d'objets d'un inventaire. Pour chaque paire, dis si c'est probablement le MÊME objet "
    "saisi deux fois (true) ou deux objets différents, par exemple deux exemplaires achetés exprès (false), avec une "
    "raison courte. Réponds uniquement en JSON.")


def juger_doublons(client, paires: list[Doublon], details: dict[int, str], corrections: int = 2) -> list[Doublon]:
    """Avis du modèle sur les paires repérées par le code (il ne peut pas en ajouter)."""
    if not paires:
        return paires
    lignes = "\n".join(f"{n}. « {details.get(p.a, p.nom_a)} » / « {details.get(p.b, p.nom_b)} » — indices : "
                       f"{', '.join(p.indices)}" for n, p in enumerate(paires, start=1))
    exemple = {"paires": [{"n": 1, "meme_objet": True, "raison": "phrase courte"}]}
    messages = [{"role": "system", "content": SYSTEME_DOUBLONS},
                {"role": "user", "content": f"{TACHE_DOUBLONS}\nPaires :\n{lignes}\nFormat : "
                                            f"{json.dumps(exemple, ensure_ascii=False)}"}]

    def analyser(donnees):
        avis, erreurs = {}, []
        reponses = donnees.get("paires") if isinstance(donnees, dict) else None
        for r in reponses if isinstance(reponses, list) else []:
            try:
                n = int(r.get("n"))
            except (TypeError, ValueError, AttributeError):
                continue
            if 1 <= n <= len(paires) and isinstance(r.get("meme_objet"), bool):
                avis[n] = (r["meme_objet"], str(r.get("raison") or "").strip())
        manquantes = [n for n in range(1, len(paires) + 1) if n not in avis]
        if manquantes:
            erreurs.append(Erreur("", f"donne un avis (meme_objet true ou false) pour les paires {manquantes}"))
        return avis, erreurs

    avis, _, _, _ = avec_corrections(client, messages, analyser, corrections)
    for n, paire in enumerate(paires, start=1):
        if avis and n in avis:
            paire.meme, paire.avis = avis[n]
            paire.statut = "vert" if paire.certain or (paire.meme and len(paire.indices) >= 3) else "orange"
        else:
            paire.avis = "pas d'avis de l'IA"
    return paires


def details_objets(db: Base, ids: set[int]) -> dict[int, str]:
    """Description courte (sans données personnelles) de chaque objet, pour l'avis du modèle."""
    resultat = {}
    for ident in ids:
        a = db.un("SELECT a.nom, a.marque, a.modele, a.prix_ttc, a.date_achat, m.nom AS magasin FROM achats a "
                  "LEFT JOIN magasins m ON m.id = a.magasin_id WHERE a.id = ?", (ident,))
        if a:
            morceaux = [a["nom"]] + [x for x in (a["marque"], a["modele"]) if x]
            morceaux += [euro(a["prix_ttc"]) if a["prix_ttc"] is not None else "", date_fr(a["date_achat"]),
                         a["magasin"] or ""]
            resultat[ident] = ", ".join(m for m in morceaux if m and m != "—")
    return resultat


def fusionner(db: Base, garder: int, retirer: int) -> None:
    """Fusionne deux fiches : tout ce qui est rattaché à `retirer` passe à `garder`, ses champs vides sont
    complétés, puis `retirer` est supprimé. Les fichiers (photos, factures) ne sont pas effacés."""
    a, b = db.lire("achats", garder), db.lire("achats", retirer)
    if a is None or b is None or garder == retirer:
        return
    complements = {c: b[c] for c in achats.CHAMPS if a[c] in (None, "") and b[c] not in (None, "")}
    with db.cx:
        for table in ("photos", "estimations", "valeurs_historique", "sav_dossiers"):
            db.cx.execute(f"UPDATE {table} SET achat_id = ? WHERE achat_id = ?", (garder, retirer))
        db.cx.execute("UPDATE colis SET achat_id = ? WHERE achat_id = ?", (garder, retirer))
        db.cx.execute("UPDATE OR IGNORE achat_factures SET achat_id = ? WHERE achat_id = ?", (garder, retirer))
        db.cx.execute("DELETE FROM achat_factures WHERE achat_id = ?", (retirer,))
        db.cx.execute("UPDATE documents SET achat_id = ? WHERE achat_id = ?", (garder, retirer))
        db.cx.execute("UPDATE rappels SET lie_id = ? WHERE lie_type IN ('achat', 'garantie') AND lie_id = ?",
                      (garder, retirer))
        if complements:
            complements["modifie_le"] = maintenant()
            champs = ", ".join(f"{c} = ?" for c in complements)
            db.cx.execute(f"UPDATE achats SET {champs} WHERE id = ?", (*complements.values(), garder))
        db.cx.execute("DELETE FROM achats WHERE id = ?", (retirer,))
