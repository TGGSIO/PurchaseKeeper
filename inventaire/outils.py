"""Petites fonctions communes : dates, montants, texte."""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import date, datetime
from functools import lru_cache

from . import langues

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août",
               "sept.", "oct.", "nov.", "déc."]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
if langues.module is not None:
    MOIS, MOIS_COURTS, JOURS = langues.module.MOIS, langues.module.MOIS_COURTS, langues.module.JOURS

_MOIS_TEXTE = {
    "janvier": 1, "janv": 1, "jan": 1, "fevrier": 2, "fevr": 2, "fev": 2, "mars": 3, "avril": 4, "avr": 4,
    "mai": 5, "juin": 6, "juillet": 7, "juil": 7, "juill": 7, "aout": 8, "aou": 8, "septembre": 9, "sept": 9, "sep": 9,
    "octobre": 10, "oct": 10, "novembre": 11, "nov": 11, "decembre": 12, "dec": 12,
    # Les factures de sites étrangers sont souvent en anglais.
    "january": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5,
    "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9,
    "october": 10, "november": 11, "december": 12,
}


# Lettres barrées ou sans point que la décomposition Unicode laisse telles quelles.
_LETTRES = str.maketrans({"ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ı": "i"})
# Séparateurs des claviers arabes et persans ; Python lit déjà les chiffres de toutes les écritures.
_SEPARATEURS = str.maketrans({"٫": ".", "٬": "", "،": ","})


def sans_accents(texte: str) -> str:
    """Minuscules sans accents, pour comparer et chercher."""
    if not texte or texte.isascii():
        return (texte or "").lower()
    return _sans_accents(texte)


@lru_cache(maxsize=16384)
def _sans_accents(texte: str) -> str:
    """Les mêmes textes reviennent à chaque lettre tapée dans la recherche : ils ne sont préparés qu'une fois."""
    decompose = unicodedata.normalize("NFKD", texte.translate(_LETTRES))
    return "".join(c for c in decompose if not unicodedata.combining(c)).lower()


def _chiffres(texte: str) -> str:
    """« 1,234.50 » écrit comme dans la langue choisie."""
    milliers, virgule = langues.formats()[:2]
    return texte.replace(",", "\0").replace(".", virgule).replace("\0", milliers)


def euro(montant: float | None, decimales: bool = True) -> str:
    """1234.5 -> « 1 234,50 € », « €1,234.50 » en anglais, « 1.234,50 € » en espagnol, allemand et italien."""
    if montant is None:
        return "—"
    montant = round(montant, 2 if decimales else 0) + 0.0          # (+ 0.0 : jamais « -0,00 € »)
    texte = langues.formats()[2].format(_chiffres(f"{abs(montant):,.2f}" if decimales else f"{abs(montant):,.0f}"))
    if montant >= 0:
        return texte
    return MOINS + texte if texte.startswith("€") else "-" + texte


def pourcent(valeur: float | None) -> str:
    if valeur is None:
        return "—"
    signe, chiffres = f"{round(valeur, 0) + 0.0:+.0f}"[0], f"{abs(round(valeur, 0)):.0f}"
    return signe.replace("-", MOINS) + langues.formats()[3].format(chiffres)


def decimal(valeur: float | None, format_: str = ".2f") -> str:
    """Nombre tel qu'il s'écrit dans un champ : « 12,50 », ou « 12.50 » en anglais."""
    return "" if valeur is None else _chiffres(format(valeur, format_))


def en_date(valeur) -> date | None:
    """Accepte une date, un texte ISO ou un texte libre (12/03/2024, 12 mars 2024...)."""
    if valeur is None or valeur == "":
        return None
    if isinstance(valeur, datetime):
        return valeur.date()
    if isinstance(valeur, date):
        return valeur
    texte = str(valeur)
    if len(texte) == 10 and texte[4] == "-":           # date de la base : lue telle quelle, même très ancienne
        try:
            return date.fromisoformat(texte)
        except ValueError:
            pass
    return lire_date(texte)


def iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def date_fr(valeur) -> str:
    d = en_date(valeur)
    return f"{d.day:02}/{d.month:02}/{d.year:04}" if d else "—"


def date_longue(valeur) -> str:
    d = en_date(valeur)
    if not d:
        return "—"
    modele = getattr(langues.module, "DATE_LONGUE", "{0} {1} {2} {3}")          # jour, numéro, mois, année
    return modele.format(JOURS[d.weekday()], d.day, MOIS[d.month - 1], d.year)


def _annee_4(annee: int) -> int:
    if annee < 100:
        return 2000 + annee if annee < 70 else 1900 + annee
    return annee


def _date_valide(annee: int, mois: int, jour: int) -> date | None:
    try:
        d = date(_annee_4(annee), mois, jour)
    except ValueError:
        return None
    return d if 1990 <= d.year <= 2100 else None


_RE_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
_RE_NUM = re.compile(r"(?<!\d)(\d{1,2})\s?[/.\-]\s?(\d{1,2})\s?[/.\-]\s?(\d{4}|\d{2})(?!\d)")
# « 6 janv. 2026 », « 14 nov 2024 », « 1er sept. 2025 », et les espaces mangés par l'OCR (« 6 janv.2026 »).
_RE_TEXTE = re.compile(r"(?<!\d)(\d{1,2})(?:er)?\s*([a-zéûôA-ZÉÛÔ]{3,9})\s*\.?\s*,?\s*(\d{4})(?!\d)")
_RE_TEXTE_EN = re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})(?!\d)")


def trouver_dates(texte: str) -> list[tuple[int, date]]:
    """Toutes les dates d'un texte, avec leur position, dans l'ordre d'apparition."""
    trouvees: list[tuple[int, date]] = []
    for m in _RE_ISO.finditer(texte):
        d = _date_valide(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d:
            trouvees.append((m.start(), d))
    for m in _RE_NUM.finditer(texte):
        d = _date_valide(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if d:
            trouvees.append((m.start(), d))
    for m in _RE_TEXTE.finditer(texte):
        mois = _MOIS_TEXTE.get(sans_accents(m.group(2)))
        if mois:
            d = _date_valide(int(m.group(3)), mois, int(m.group(1)))
            if d:
                trouvees.append((m.start(), d))
    for m in _RE_TEXTE_EN.finditer(texte):
        mois = _MOIS_TEXTE.get(sans_accents(m.group(1)))
        if mois:
            d = _date_valide(int(m.group(3)), mois, int(m.group(2)))
            if d:
                trouvees.append((m.start(), d))
    trouvees.sort(key=lambda t: t[0])
    # Une même date écrite « 2024-03-12 » peut être vue par deux motifs : on dédoublonne par position.
    uniques, positions = [], set()
    for pos, d in trouvees:
        if pos not in positions:
            positions.add(pos)
            uniques.append((pos, d))
    return uniques


def oublier() -> None:
    """Appli verrouillée : plus aucun texte ni date en mémoire."""
    lire_date.cache_clear()
    _sans_accents.cache_clear()


@lru_cache(maxsize=8192)
def lire_date(texte: str) -> date | None:
    dates = trouver_dates(texte or "")
    return dates[0][1] if dates else None


_RE_MONTANT = re.compile(r"-?\d{1,3}(?:[   .,]?\d{3})*(?:[.,]\d{1,2})?")


MOINS = "−"
MONTANT_MAXIMUM = 1e12          # au-delà, ce n'est pas un prix (code-barres, touche restée enfoncée)


def lire_montant(texte) -> float | None:
    """« 1 234,56 € », « 1,234.56 », « 12.5 » -> nombre. None si illisible."""
    if texte is None:
        return None
    if isinstance(texte, (int, float)):
        return float(texte)
    t = str(texte).replace(" ", " ").replace(" ", " ").replace("−", "-").strip()
    t = re.sub(r"[^\d,.\- ]", "", t).strip()
    if not t or not re.search(r"\d", t):
        return None
    negatif = t.startswith("-")
    t = t.replace("-", "").replace(" ", "")
    virgule, point = t.rfind(","), t.rfind(".")
    if virgule >= 0 and point >= 0:
        # Le dernier séparateur est celui des décimales.
        if virgule > point:
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif virgule >= 0:
        # « 1,234 » (milliers anglais) est rare en France : on lit une virgule décimale,
        # sauf s'il y a plusieurs virgules.
        if t.count(",") > 1:
            t = t.replace(",", "")
        else:
            t = t.replace(",", ".")
    elif point >= 0:
        if t.count(".") > 1 or (len(t) - point - 1 == 3 and len(t) > 5):
            t = t.replace(".", "")
    try:
        valeur = float(t)
    except ValueError:
        return None
    if not math.isfinite(valeur) or valeur > MONTANT_MAXIMUM:
        return None
    return -valeur if negatif else valeur


def lire_saisie(texte) -> float | None:
    """Montant tapé dans l'appli : mille deux cent trente-quatre s'écrit « 1,234 » en anglais et « 1.234 » en
    espagnol, en allemand et en italien."""
    if isinstance(texte, str):
        texte = texte.translate(_SEPARATEURS)
    if langues.langue != "fr" and isinstance(texte, str):
        s = re.escape(langues.milliers())
        texte = re.sub(rf"(?<![\d.,])[1-9]\d{{0,2}}(?:{s}\d{{3}})+(?!\d)",
                       lambda m: m.group().replace(langues.milliers(), ""), texte)
    return lire_montant(texte)


def pluriel(nombre: int, mot: str, mot_pluriel: str | None = None) -> str:
    traduit = langues.compter(nombre, mot)
    if traduit:
        return traduit
    if abs(nombre) > 1:
        return f"{nombre} {mot_pluriel or mot + 's'}"
    return f"{nombre} {mot}"


def nom_fichier_sur(nom: str, longueur: int = 80) -> str:
    """Nom de fichier sans caractères interdits sous Windows."""
    propre = re.sub(r"[\u2066-\u2069]", "", nom)                 # marques invisibles des textes en arabe
    propre = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", propre).strip(" .")
    if len(propre) > longueur:                    # nom trop long : on raccourcit le nom, jamais l'extension
        debut, point, extension = propre.rpartition(".")
        if point and 0 < len(extension) <= 10:
            propre = debut[:longueur - len(extension) - 1].rstrip(" .") + point + extension
        else:
            propre = propre[:longueur].rstrip(" .")
    return propre or "fichier"
