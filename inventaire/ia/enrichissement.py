"""Fiches complétées après la création d'un achat depuis une facture, sans rien inventer.

Deux temps :
1. Sans IA, tout de suite : « lot de 4 » écrit dans la désignation (quantité), « reconditionné » ou
   « occasion » écrit (neuf/occasion), moyen de paiement par défaut des Paramètres s'il manque (marqué
   « supposé »), fin du numéro de carte gardée dans les notes.
2. Avec l'IA locale, en fond : nom court, marque, modèle, catégorie (avec sa raison). Double vérification :
   le nom court ne contient que des mots du titre, la marque et le modèle doivent y être écrits, la catégorie
   doit être une des miennes. Ce qui reste douteux après les corrections est laissé vide.

Un champ déjà rempli n'est jamais remplacé. Les valeurs supposées sont notées dans `champs_supposes`
(étiquette orange « supposé » dans la fiche). Le titre d'origine est gardé (`titre_facture`, et notes).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .. import achats
from ..base import Base, maintenant, tout_ou_rien
from ..outils import sans_accents
from . import controles
from .verification import Erreur, avec_corrections
from ..langues import tr

TACHE = "[tache:fiche]"
MOTS_LIBRES = {"lot", "de", "pack", "le", "la", "les", "des", "du", "et", "avec", "pour", "x"}


@dataclass
class Suggestion:
    """Une valeur proposée pour un champ d'un achat."""
    achat_id: int
    champ: str              # nom, marque, modele, categorie_id, quantite, occasion, moyen_paiement
    valeur: object
    texte: str              # valeur affichée
    raison: str = ""
    suppose: bool = True    # deviné (étiquette « supposé ») ou lu tel quel sur la facture


# --- Sans IA ------------------------------------------------------------------------------

_RE_LOT = [re.compile(m) for m in (
    r"\b(?:lot|pack|paquet|set|boite|kit|coffret)\s+de\s+(\d{1,3})\b",
    r"\b(\d{1,3})\s*(?:pieces|pcs|pc|unites|exemplaires)\b",
    r"\b(?:lot|pack)\s*(?:x\s*)?(\d{1,3})\b",
)]
_RE_OCCASION = re.compile(r"\breconditionn|\bd'occasion\b|"
                          r"(?<!toute )(?<!chaque )(?<!grande )(?<!une )(?<!cette )(?<!pour )\boccasion\b(?! speciale)|seconde main|\bused\b|refurbished")


_RE_UN_SEUL_OBJET = re.compile(r"\b(?:coffret|boite|kit|set|jeu|assortiment|malette|mallette|trousse|valise|"
                               r"emboitements?|embouts?|forets?|meches?|vis|chevilles?|clous?|perles?|briques?|"
                               r"pieces? detachees)\b")


def quantite_du_titre(titre: str) -> int | None:
    """Pièces par lot écrites dans la désignation : « Lot de 4 », « pack de 2 », « 6 pièces », « coffret de 30 ».
    None si rien de clair. Ce n'est PAS la quantité achetée (colonne « Qté » de la facture)."""
    t = sans_accents(titre or "")
    for motif in _RE_LOT:
        m = motif.search(t)
        if m and 2 <= int(m.group(1)) <= 500:
            return int(m.group(1))
    return None


def objets_separables(titre: str) -> bool:
    """« Câbles USB-C lot de 3 » : 3 objets distincts (qu'on peut ranger en 3 fiches). « Coffret de 30 embouts » :
    un seul objet qui contient 30 pièces."""
    t = sans_accents(titre or "")
    return bool(re.search(r"\b(?:lot|pack|paquet)\b", t)) and not _RE_UN_SEUL_OBJET.search(t)


@tout_ou_rien
def completer_sans_ia(db: Base, achat_id: int, carte: str = "", creation_id: int | None = None) -> list[str]:
    """Complète une fiche juste créée depuis une facture, sans IA. Renvoie les champs modifiés."""
    achat = db.lire("achats", achat_id)
    if achat is None:
        return []
    titre = achat["titre_facture"] or achat["nom"]
    supposes = achats.supposes(achat)
    maj: dict = {}
    if not (achat["moyen_paiement"] or "").strip():
        defaut = db.param("paiement_defaut", "").strip()
        if defaut:
            maj["moyen_paiement"] = defaut
            supposes.add("moyen_paiement")
    if carte and carte not in (achat["notes"] or ""):
        maj["notes"] = ((achat["notes"] or "") + tr("\nPayé avec {0}.", carte)).strip()
    if not achat["occasion"] and _RE_OCCASION.search(sans_accents(titre)):
        maj["occasion"] = 1                               # écrit sur la facture : pas une supposition
    # « Lot de 4 » dans la désignation = 4 pièces par lot ; la quantité ACHETÉE reste celle de la facture.
    pieces = quantite_du_titre(titre)
    nouveaux: list[int] = []
    if pieces and not achat["lot"]:
        maj["lot"] = pieces
        if (db.param("lots_mode", "quantite") == "objets" and objets_separables(titre)
                and (achat["quantite"] or 1) == 1):
            nouveaux = _separer(db, achat, pieces)
            maj.pop("lot")
    if maj:
        maj["champs_supposes"] = ",".join(sorted(supposes))
        achats.enregistrer(db, maj, achat_id)
    if nouveaux and creation_id:                          # pour que « Annuler » supprime aussi les copies
        creation = db.lire("creations_auto", creation_id)
        ids = json.loads(creation["achats"] or "[]") + nouveaux
        db.modifier("creations_auto", creation_id, {"achats": json.dumps(ids)})
    return sorted(maj) + (["objets"] if nouveaux else [])


def _separer(db: Base, achat, nombre: int) -> list[int]:
    """Réglage « une fiche par objet » : le lot devient `nombre` fiches au prix unitaire."""
    prix = achat["prix_ttc"]
    unitaire = round(prix / nombre, 2) if prix is not None else None
    factures = [f["id"] for f in achats.factures_liees(db, achat["id"])]
    nouveaux = []
    for n in range(2, nombre + 1):
        copie = {c: achat[c] for c in achats.CHAMPS}
        copie.update(nom=f"{achat['nom']} ({n}/{nombre})", prix_ttc=unitaire, quantite=1, numero_serie="")
        ident = achats.enregistrer(db, copie)
        for facture_id in factures:
            db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)", (ident, facture_id))
        nouveaux.append(ident)
    if prix is not None:
        premier = round(prix - unitaire * (nombre - 1), 2)       # le premier absorbe les centimes
        achats.enregistrer(db, {"nom": f"{achat['nom']} (1/{nombre})", "prix_ttc": premier, "quantite": 1},
                           achat["id"])
    return nouveaux


# --- Avec l'IA ----------------------------------------------------------------------------

SYSTEME = (
    "Tu complètes la fiche d'un objet acheté à partir de la désignation écrite sur sa facture. Réponds en JSON : "
    "\"nom_court\" (nom court et lisible, fait UNIQUEMENT de mots de la désignation, avec « (lot de N) » si c'est un "
    "lot), \"marque\" et \"modele\" (UNIQUEMENT s'ils sont écrits dans la désignation, sinon null), \"categorie\" "
    "(une seule, recopiée exactement de la liste) et \"raison\" (une phrase). Pour chaque champ, \"sur\" indique si "
    "tu es sûr ; si tu n'es pas sûr, mets null. N'invente rien.")


def proposer(client, achat_id: int, titre: str, categories: list[tuple[int, str]],
             corrections: int = 2) -> list[Suggestion]:
    """Propositions vérifiées pour un achat (rien n'est écrit dans la base ici)."""
    noms = [nom for _, nom in categories]
    exemple = {"nom_court": "UGREEN FineTrack Duo Tag (lot de 4)", "marque": "UGREEN", "modele": "FineTrack Duo Tag",
               "categorie": noms[0] if noms else "", "raison": "phrase courte",
               "sur": {"nom_court": True, "marque": True, "modele": True, "categorie": True}}
    messages = [{"role": "system", "content": SYSTEME},
                {"role": "user", "content": f"{TACHE}\nCatégories possibles : {', '.join(noms)}\n"
                                            f"Désignation sur la facture : {titre}\n"
                                            f"Format : {json.dumps(exemple, ensure_ascii=False)}"}]
    resultat, _, _, erreurs = avec_corrections(
        client, messages, lambda d: analyser(d, achat_id, titre, categories), corrections)
    douteux = {e.cle for e in erreurs}
    return [s for s in (resultat or []) if s.champ not in douteux]


def analyser(donnees: dict, achat_id: int, titre: str, categories: list[tuple[int, str]]):
    if not isinstance(donnees, dict):
        return None, [Erreur("", "la réponse doit être un objet JSON")]
    sur = donnees.get("sur") if isinstance(donnees.get("sur"), dict) else {}
    propositions, erreurs = [], []
    mots_titre = set(re.findall(r"[a-z0-9]+", sans_accents(titre)))

    nom = str(donnees.get("nom_court") or "").strip()
    if nom and sur.get("nom_court", True) is not False:
        mots = [m for m in re.findall(r"[a-z0-9]+", sans_accents(nom)) if m not in MOTS_LIBRES]
        ajoutes = [m for m in mots if m not in mots_titre]
        if ajoutes:
            erreurs.append(Erreur("nom", f"le nom court contient des mots absents de la désignation "
                                         f"({', '.join(ajoutes[:5])}) : n'utilise que les mots de la désignation"))
        elif len(nom) > 70:
            erreurs.append(Erreur("nom", "le nom court doit faire moins de 70 caractères"))
        elif (pieces := quantite_du_titre(titre)) and str(pieces) not in re.findall(r"\d+", nom):
            erreurs.append(Erreur("nom", f"le nom court a perdu le nombre de pièces : garde « (lot de {pieces}) »"))
        elif sans_accents(nom) != sans_accents(titre):
            propositions.append(Suggestion(achat_id, "nom", nom, nom, tr("nom raccourci à partir de la désignation")))

    for champ in ("marque", "modele"):
        valeur = str(donnees.get(champ) or "").strip()
        if not valeur or sur.get(champ, True) is False:
            continue
        if not controles.texte_present(valeur, titre, seuil=1.0 if champ == "marque" else 0.8):
            erreurs.append(Erreur(champ, f"« {valeur} » n'est pas écrit dans la désignation : mets {champ} à null"))
            continue
        propositions.append(Suggestion(achat_id, champ, valeur, valeur, tr("écrit dans la désignation"), suppose=False))

    categorie = str(donnees.get("categorie") or "").strip()
    if categorie and sur.get("categorie", True) is not False:
        trouvee = next(((i, n) for i, n in categories if sans_accents(n) == sans_accents(categorie)), None)
        if trouvee is None:
            erreurs.append(Erreur("categorie_id", f"la catégorie « {categorie} » n'est pas dans la liste"))
        else:
            raison = str(donnees.get("raison") or "").strip() or tr("catégorie proposée par l'IA")
            propositions.append(Suggestion(achat_id, "categorie_id", trouvee[0], trouvee[1], raison))
    return propositions, erreurs


def appliquer(db: Base, suggestions: list[Suggestion]) -> int:
    """Écrit les suggestions retenues sans jamais remplacer un champ rempli (sauf le nom quand c'est encore le
    titre brut de la facture). Les valeurs devinées sont marquées « supposé »."""
    faits = 0
    for s in suggestions:
        achat = db.lire("achats", s.achat_id)
        if achat is None:
            continue
        supposes = achats.supposes(achat)
        maj: dict = {}
        if s.champ == "nom":
            titre = achat["titre_facture"] or ""
            brut = achat["nom"] == titre or re.fullmatch(rf"\d+ × {re.escape(titre)}", achat["nom"] or "")
            if titre and brut:
                maj["nom"] = s.valeur
                if titre not in (achat["notes"] or ""):
                    maj["notes"] = ((achat["notes"] or "") + tr("\nTitre sur la facture : {0}", titre)).strip()
        elif achat[s.champ] in (None, "") or (s.champ == "quantite" and (achat["quantite"] or 1) == 1):
            maj[s.champ] = s.valeur
        if not maj:
            continue
        if s.suppose:
            supposes.add(s.champ)
        maj["champs_supposes"] = ",".join(sorted(supposes))
        maj["modifie_le"] = maintenant()
        db.modifier("achats", s.achat_id, maj)
        faits += 1
    return faits


def incompletes(db: Base, limite: int = 100) -> list:
    """Achats dont la catégorie ou la marque est vide (bouton « Compléter les fiches incomplètes »)."""
    return db.tous("SELECT id, nom, titre_facture FROM achats WHERE categorie_id IS NULL OR COALESCE(marque, '') = '' "
                   "ORDER BY id DESC LIMIT ?", (limite,))
