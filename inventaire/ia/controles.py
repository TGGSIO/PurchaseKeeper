"""Contrôles automatiques, faits par du code ordinaire (SANS IA), de ce que le modèle propose.

Un petit modèle peut inventer un chiffre, une date ou un numéro. Chaque valeur est donc vérifiée :
- elle apparaît réellement dans le texte source (montants sous toutes leurs écritures : 1 234,56 /
  1234.56 ; dates : 03/11/2026, 3 novembre 2026 ; numéros sans tenir compte des espaces) ;
- une date est valide et plausible (pas avant 2000, pas dans le futur lointain, jour et mois non inversés) ;
- les totaux sont cohérents (total = somme des lignes, éventuellement + port − remise ou + TVA ;
  prix unitaire × quantité = montant de la ligne), à quelques centimes près ;
- les numéros ont un format cohérent (facture, commande, suivi, série).

Toutes les fonctions sont pures : elles renvoient des messages d'erreur en français, prêts à être
montrés à l'utilisateur ET renvoyés au modèle pour qu'il se corrige.
"""

from __future__ import annotations

import difflib
import re
from datetime import date, timedelta

from ..outils import date_fr, euro, lire_date, lire_montant, sans_accents, trouver_dates
from ..langues import tr

TOLERANCE_TOTAL = 0.05         # quelques centimes d'arrondi
TOLERANCE_LIGNE = 0.02
ANNEE_MINIMUM = 2000


# --- Nombres ------------------------------------------------------------------------------

_RE_NOMBRE = re.compile(
    r"(?<![\w.,])-?(?:\d{1,3}(?:[  .'’]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,3})?)(?![\d])")


def nombres(texte: str) -> list[float]:
    """Tous les nombres écrits dans un texte, avec les lectures possibles d'une écriture ambiguë.

    « 2 249,95 » donne 2249,95 mais aussi 2 et 249,95 (quantité puis prix) ; « 1.234 » donne 1234 et 1,234.
    """
    trouves: list[float] = []
    for m in _RE_NOMBRE.finditer((texte or "").replace(" ", " ")):
        brut = m.group(0)
        valeur = lire_montant(brut)
        if valeur is not None:
            trouves.append(valeur)
        separes = re.split(r"[  '’]", brut)
        if len(separes) > 1:
            trouves.extend(v for v in (lire_montant(s) for s in separes) if v is not None)
        if re.fullmatch(r"-?\d+[.,]\d{3}", brut):
            trouves.append(float(brut.replace(",", ".")))
    return trouves


def nombre_present(valeur: float, texte: str, tolerance: float = 0.005) -> bool:
    return any(abs(abs(n) - abs(valeur)) <= tolerance for n in nombres(texte))


def lire_nombre(valeur) -> float | None:
    """Nombre proposé par le modèle : 12.5, « 12,50 », « 12,50 € »... None si ce n'est pas un nombre."""
    if valeur is None or isinstance(valeur, bool):
        return None
    if isinstance(valeur, (int, float)):
        return float(valeur)
    texte = str(valeur).strip()
    if not texte or not re.search(r"\d", texte):
        return None
    return lire_montant(texte)


# --- Dates --------------------------------------------------------------------------------

def lire_date_ia(valeur) -> date | None:
    """Date proposée par le modèle (JJ/MM/AAAA demandé ; AAAA-MM-JJ ou texte acceptés). None si invalide."""
    if isinstance(valeur, date):
        return valeur
    texte = str(valeur or "").strip()
    if not texte:
        return None
    return lire_date(texte)


def dates_du_texte(texte: str) -> list[date]:
    return [d for _, d in trouver_dates(texte or "")]


def controler_date(valeur, texte: str | None, aujourd_hui: date, futur_jours: int = 3) -> list[str]:
    """Erreurs d'une date proposée. `texte` None : pas de texte source (seule la plausibilité compte)."""
    if valeur in (None, ""):
        return []
    d = lire_date_ia(valeur)
    if d is None:
        return [tr("la date « {0} » n'existe pas ou est illisible (format attendu JJ/MM/AAAA)", valeur)]
    erreurs = []
    if d.year < ANNEE_MINIMUM:
        erreurs.append(tr("la date {0} est antérieure à {1}, ce n'est pas plausible", date_fr(d), ANNEE_MINIMUM))
    if d > aujourd_hui + timedelta(days=futur_jours):
        erreurs.append(tr("la date {0} est dans le futur", date_fr(d)))
    if texte is not None:
        presentes = dates_du_texte(texte)
        if d not in presentes:
            inversee = _inverser(d)
            if inversee and inversee in presentes:
                erreurs.append(tr("jour et mois inversés : le texte porte le {0}, pas le {1}", date_fr(inversee),
                                  date_fr(d)))
            else:
                erreurs.append(tr("la date {0} n'apparaît pas dans le texte", date_fr(d)))
    return erreurs


def _inverser(d: date) -> date | None:
    try:
        return date(d.year, d.day, d.month) if d.day <= 12 and d.day != d.month else None
    except ValueError:
        return None


# --- Textes et numéros --------------------------------------------------------------------

def _mots(texte: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", sans_accents(texte or ""))


def texte_present(valeur: str, texte: str, seuil: float = 0.8) -> bool:
    """Le nom (magasin, article...) figure-t-il dans le texte ? Tolère quelques fautes de l'OCR."""
    mots_valeur = [m for m in _mots(valeur) if len(m) >= 2]
    if not mots_valeur:
        return False
    normal = " ".join(_mots(texte))
    if " ".join(mots_valeur) in normal:
        return True
    mots_texte = set(normal.split())
    liste = list(mots_texte)
    trouves = 0
    for mot in mots_valeur:
        if mot in mots_texte or (len(mot) >= 3 and difflib.get_close_matches(mot, liste, n=1, cutoff=0.8)):
            trouves += 1
    return trouves / len(mots_valeur) >= seuil


def compact(texte: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", sans_accents(texte or "").upper())


def identifiant_present(valeur: str, texte: str) -> bool:
    """Un numéro (facture, commande, suivi, série) figure dans le texte, espaces et tirets ignorés."""
    cle = compact(valeur)
    return len(cle) >= 3 and cle in compact(texte)


_RE_NUMERO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_/. #]{1,39}$")


def controler_format(sorte: str, valeur: str) -> str:
    """Message d'erreur si le numéro n'a pas une forme plausible, chaîne vide sinon."""
    valeur = (valeur or "").strip()
    if not valeur:
        return ""
    nom = {"facture": tr("numéro de facture"), "commande": tr("numéro de commande"), "suivi": tr("numéro de suivi"),
           "serie": tr("numéro de série")}.get(sorte, tr("numéro"))
    if re.fullmatch(r"\d+[.,]\d{2}\s*€?", valeur):
        return tr("le {0} « {1} » ressemble à un montant, pas à un numéro", nom, valeur)
    if not _RE_NUMERO.match(valeur) or not re.search(r"\d", valeur):
        return tr("le {0} « {1} » n'a pas la forme d'un numéro (lettres, chiffres, tirets, au moins un chiffre)",
                  nom, valeur)
    if trouver_dates(valeur) and re.fullmatch(r"[\d/.\-]+", valeur):
        return tr("le {0} « {1} » est une date, pas un numéro", nom, valeur)
    if sorte == "suivi":
        from ..colis import numero_plausible
        if not numero_plausible(compact(valeur)):
            return tr("le numéro de suivi « {0} » ne correspond à aucun format de transporteur connu", valeur)
    if sorte == "serie" and not 4 <= len(compact(valeur)) <= 30:
        return tr("le numéro de série « {0} » est trop court ou trop long", valeur)
    return ""


# --- Retrouver une phrase dans le texte (pour la surligner) -------------------------------

def _normal_avec_positions(texte: str) -> tuple[str, list[int]]:
    """Texte en minuscules sans accents, espaces fusionnés, et position d'origine de chaque caractère."""
    sortie, positions = [], []
    espace = True
    for i, c in enumerate(texte):
        n = sans_accents(c)
        if not n:
            continue
        if not n.isalnum():
            if not espace:
                sortie.append(" ")
                positions.append(i)
                espace = True
            continue
        for x in n:
            sortie.append(x)
            positions.append(i)
        espace = False
    return "".join(sortie), positions


def localiser(fragment: str, texte: str) -> tuple[int, int] | None:
    """(début, fin) du fragment dans le texte d'origine, ou None.

    Tolère les différences de ponctuation, d'accents et d'espaces ; si la phrase citée n'est pas
    exacte (OCR), on retient la plus longue suite de mots consécutifs qui s'y trouve (au moins 60 %).
    """
    if not fragment or not texte:
        return None
    normal, positions = _normal_avec_positions(texte)
    cible = " ".join(_mots(fragment))
    if not cible:
        return None
    debut = normal.find(cible)
    if debut >= 0:
        return positions[debut], positions[debut + len(cible) - 1] + 1
    mots = cible.split()
    if len(mots) < 2:
        return None
    minimum = max(2, int(len(mots) * 0.6 + 0.999))
    for longueur in range(len(mots) - 1, minimum - 1, -1):
        for depart in range(0, len(mots) - longueur + 1):
            morceau = " ".join(mots[depart:depart + longueur])
            debut = normal.find(morceau)
            if debut >= 0:
                return positions[debut], positions[debut + len(morceau) - 1] + 1
    return None


def phrase_contient(phrase: str, valeur, sorte: str) -> bool:
    """La valeur se trouve-t-elle bien dans la phrase citée comme source ?"""
    if not phrase:
        return False
    if sorte == "nombre":
        n = lire_nombre(valeur)
        return n is not None and nombre_present(n, phrase)
    if sorte == "date":
        d = lire_date_ia(valeur)
        return d is not None and d in dates_du_texte(phrase)
    if sorte == "identifiant":
        return identifiant_present(str(valeur), phrase)
    return texte_present(str(valeur), phrase)


# --- Totaux -------------------------------------------------------------------------------

def controler_ligne(numero: int, quantite, unitaire, montant) -> list[str]:
    """prix unitaire × quantité = montant de la ligne (à 2 centimes près, ou à la TVA près)."""
    q, u, m = lire_nombre(quantite), lire_nombre(unitaire), lire_nombre(montant)
    if q is None or u is None or m is None or q <= 0:
        return []
    attendu = round(q * u, 2)
    if abs(attendu - m) <= TOLERANCE_LIGNE:
        return []
    if any(abs(attendu * taux - m) <= max(TOLERANCE_LIGNE, m * 0.004) for taux in (1.2, 1.1, 1.055, 1.021)):
        return []          # prix unitaire hors taxes, montant TTC : cohérent
    return [tr("ligne {0} : {1} × {2} = {3}, mais le montant indiqué est {4}", numero, f"{q:g}", euro(u),
               euro(attendu), euro(m))]


def controler_total(montants_lignes: list[float], total, tva=None, port=None, remise=None) -> list[str]:
    """total = somme des lignes (+ port − remise), éventuellement + TVA, à quelques centimes près."""
    t = lire_nombre(total)
    if t is None or not montants_lignes:
        return []
    somme = round(sum(montants_lignes), 2)
    frais = lire_nombre(port) or 0.0
    reduction = abs(lire_nombre(remise) or 0.0)
    taxe = lire_nombre(tva) or 0.0
    candidats = {somme, somme + frais, somme - reduction, somme + frais - reduction}
    candidats |= {c + taxe for c in list(candidats)} if taxe else set()
    if any(abs(c - t) <= TOLERANCE_TOTAL for c in candidats):
        return []
    detail = tr("la somme des lignes fait {0}", euro(somme))
    if frais:
        detail += tr(" (+ {0} de port)", euro(frais))
    if reduction:
        detail += tr(" (− {0} de remise)", euro(reduction))
    return [tr("le total ({0}) ne correspond pas à la somme des lignes : {1}", euro(t), detail)]


# --- Textes rédigés : chaque nombre doit venir des valeurs calculées -----------------------

_RE_DATE_TEXTE = re.compile(r"\b\d{1,2}(?:er)?\s+(?:janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|"
                            r"octobre|novembre|decembre)(?:\s+\d{4})?\b|\b\d{1,2}[/.]\d{1,2}(?:[/.]\d{2,4})?\b")


def nombres_inconnus(texte: str, autorises: list[float], dates_autorisees: list[date] | None = None) -> list[str]:
    """Nombres et dates d'un texte rédigé par le modèle qui ne viennent PAS des valeurs fournies.

    Un nombre est accepté s'il est égal (au centime près) à une valeur autorisée, ou à son arrondi
    à l'unité ou au dixième (un modèle écrit « 1 235 € » pour 1 234,56 €).
    """
    dates_ok = set(dates_autorisees or [])
    inconnus = []
    reste = sans_accents(texte or "")
    for m in _RE_DATE_TEXTE.finditer(reste):
        d = lire_date(m.group(0))
        if d is None and not re.search(r"\d{4}", m.group(0)):
            # « 12 mars » sans année : on la compare aux dates autorisées sans l'année
            if any((x.day, x.month) == _jour_mois(m.group(0)) for x in dates_ok):
                continue
        elif d in dates_ok:
            continue
        inconnus.append(m.group(0))
    reste = _RE_DATE_TEXTE.sub(" ", reste)
    for m in _RE_NOMBRE.finditer(reste):
        valeur = lire_montant(m.group(0))
        if valeur is None:
            continue
        if not any(_proche(valeur, a) for a in autorises):
            inconnus.append(m.group(0).strip())
    return inconnus


_MOIS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "aout": 8,
         "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12}


def _jour_mois(texte: str) -> tuple[int, int] | None:
    m = re.match(r"(\d{1,2})(?:er)?\s+([a-z]+)", texte)
    if m and m.group(2) in _MOIS:
        return int(m.group(1)), _MOIS[m.group(2)]
    m = re.match(r"(\d{1,2})[/.](\d{1,2})$", texte)
    if m:
        return int(m.group(1)), int(m.group(2))
    return None


def _proche(valeur: float, autorise: float) -> bool:
    a, v = abs(autorise), abs(valeur)
    return abs(v - a) <= 0.005 or v == round(a) or abs(v - round(a, 1)) <= 0.005
