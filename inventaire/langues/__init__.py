"""Langue de l'appli : les textes sont écrits en français dans le code, chaque autre langue a son fichier (« en.py », « es.py »…).

- tr("Achats") : le texte dans la langue choisie ;
- tr("{0} sur {1}", a, b) : pareil, avec des valeurs ;
- donnee("en panne") : affiche un mot enregistré dans la base (toujours en français), sans changer la base ;
- origine("Bank card") : l'inverse, avant d'enregistrer.

La langue est fixée une fois, au démarrage (main.py), avant de charger le reste : la changer relance l'appli.
"""

from __future__ import annotations

import ctypes
import importlib
import os
import re
import unicodedata
from functools import lru_cache

from .. import mac

LANGUES = {"fr": "Français", "en": "English", "es": "Español", "de": "Deutsch", "it": "Italiano", "pt": "Português",
           "nl": "Nederlands", "pl": "Polski", "tr": "Türkçe", "ru": "Русский", "uk": "Українська", "ar": "العربية",
           "fa": "فارسی", "ur": "اردو", "hi": "हिन्दी", "bn": "বাংলা", "ta": "தமிழ்", "zh": "简体中文", "ja": "日本語",
           "ko": "한국어", "vi": "Tiếng Việt", "th": "ไทย", "id": "Bahasa Indonesia", "tl": "Filipino", "sw": "Kiswahili"}
_WINDOWS = {0x0C: "fr", 0x0A: "es", 0x07: "de", 0x10: "it", 0x16: "pt", 0x13: "nl", 0x15: "pl", 0x1F: "tr", 0x19: "ru",
            0x22: "uk", 0x01: "ar", 0x29: "fa", 0x20: "ur", 0x39: "hi", 0x45: "bn", 0x49: "ta", 0x04: "zh", 0x11: "ja",
            0x12: "ko", 0x2A: "vi", 0x1E: "th", 0x21: "id", 0x64: "tl", 0x41: "sw"}      # numéros de langue de Windows
_MAC = {"fil": "tl", "in": "id"}                  # noms donnés par macOS, quand ils ne sont pas les nôtres
_FICHIERS = {"tr": "turc"}                        # « tr.py » prendrait la place de la fonction tr()
_A_L_ENVERS = {"ar", "fa", "ur"}                  # s'écrivent de droite à gauche

_SANS_INTER = {"ru", "uk", "vi", "ar", "fa", "ur"}
_POLICES = {"hi": ("Nirmala UI", "Kohinoor Devanagari"), "bn": ("Nirmala UI", "Kohinoor Bangla"),
            "ta": ("Nirmala UI", "Tamil Sangam MN"), "zh": ("Microsoft YaHei UI", "PingFang SC"),
            "ja": ("Yu Gothic UI", "Hiragino Sans"), "ko": ("Malgun Gothic", "Apple SD Gothic Neo"),
            "th": ("Leelawadee UI", "Thonburi")}
SERREES = set(LANGUES) - _SANS_INTER - set(_POLICES) | {"ru", "uk", "vi"}      # lettres un peu rapprochées

# Montants : (ce qui sépare les milliers, les décimales, l'euro, le pourcentage). \u00a0 : espace qui ne coupe pas.
_APRES, _POURCENT = "{}\u00a0€", "{}\u00a0%"
_POINT = (".", ",", _APRES, _POURCENT)              # 1.234,50 €
_ANGLAIS = (",", ".", "€{}", "{}%")                # €1,234.50
_FORMATS = {"fr": ("\u00a0", ",", _APRES, _POURCENT), "it": (".", ",", _APRES, "{}%"), "es": _POINT, "de": _POINT,
            "pt": (".", ",", "€\u00a0{}", "{}%"), "nl": (".", ",", "€\u00a0{}", "{}%"), "id": (".", ",", "€{}", "{}%"),
            "tr": (".", ",", "€{}", "%{}"), "vi": (".", ",", _APRES, "{}%"), "pl": ("\u00a0", ",", _APRES, "{}%"),
            "ru": ("\u00a0", ",", _APRES, _POURCENT), "uk": ("\u00a0", ",", _APRES, "{}%"),
            "ar": (",", ".", _APRES, "{}%"), "fa": (",", ".", _APRES, "{}%")}
VAR_LANGUE = "INVENTAIRE_LANGUE"                 # pour les essais

langue = "fr"
module = None                                     # textes de la langue choisie (None en français)
_textes: dict[str, str] = {}
_donnees: dict[str, str] = {}
_origines: dict[str, str] = {}
_mots: dict[str, tuple[str, ...]] = {}


def langue_de_windows() -> str:
    """La langue de Windows (ou du Mac) si l'appli la connaît, sinon l'anglais."""
    if mac.ICI:
        from PySide6.QtCore import QLocale
        code = (QLocale.system().uiLanguages() or ["en"])[0].split("-")[0].lower()
        code = _MAC.get(code, code)
        return code if code in LANGUES else "en"
    try:
        return _WINDOWS.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF, "en")
    except (AttributeError, OSError):
        return "en"


def _charger(code: str):
    """Seule la langue choisie est lue au démarrage."""
    return importlib.import_module(f"{__name__}.{_FICHIERS.get(code, code)}") if code in LANGUES and code != "fr" else None


def _embarquer() -> None:
    """Jamais appelée : le .exe n'embarque que les fichiers dont il voit l'import écrit en toutes lettres."""
    from . import (ar, bn, de, en, es, fa, hi, id, it, ja, ko, nl, pl, pt, ru, sw, ta, th, tl, turc, uk, ur,  # noqa: F401
                   vi, zh)


def choisir(code: str) -> None:
    global langue, module
    langue = code if code in LANGUES else "fr"
    module = _charger(langue)
    for dico in (_textes, _donnees, _origines, _mots):
        dico.clear()
    if module is not None:
        _textes.update(module.TEXTES)
        if langue in _A_L_ENVERS:                 # « Windows … » : une marque invisible dit à Qt de partir de la droite
            _textes.update({k: f"\u200f{v}" for k, v in _textes.items() if sens(v) == "L" and se_lit_a_l_envers(v)})
        _donnees.update(module.DONNEES)
        _origines.update({v.lower(): k for k, v in module.DONNEES.items()})
        _mots.update(module.MOTS)
    if mac.ICI:
        from . import en
        adaptes = mac.adapter(_textes, en.TEXTES, langue, getattr(module, "MAC", None))
        _textes.clear()
        _textes.update(adaptes)


def demarrer() -> None:
    """Choix fait dans les Réglages, sinon langue de Windows."""
    from .. import chemins
    choix = os.environ.get(VAR_LANGUE) or chemins.lire_config().get("langue")
    choisir(choix if choix in LANGUES else langue_de_windows())


def anglais() -> bool:
    return langue == "en"


def de_droite_a_gauche() -> bool:
    return langue in _A_L_ENVERS


def sens(texte: str) -> str:
    """« R » si le texte commence dans une écriture de droite à gauche, « L » dans l'autre sens, « » sans lettre."""
    for c in texte:
        genre = unicodedata.bidirectional(c)
        if genre in ("L", "R", "AL"):
            return genre[-1:] if genre == "L" else "R"
    return ""


def _latin(texte: str) -> bool:
    """Un nom latin, ou un numéro comme « 2026-1234 » (il se lirait « 1234-2026 »)."""
    genre = sens(texte)
    return genre == "L" or not genre and bool(re.search(r"\d[- ]\d", texte))


def se_lit_a_l_envers(texte: str) -> bool:
    """Dans une langue de droite à gauche : tout texte qui a un mot dans cette écriture, même s'il commence par un nom
    latin. « Sony WH-1000XM5 » seul reste de gauche à droite."""
    return langue in _A_L_ENVERS and (not _latin(texte)
                                      or any(unicodedata.bidirectional(c) in ("R", "AL") for c in texte))


def polices() -> list[str]:
    """Inter (livrée avec l'appli) pour les lettres latines ; pour les autres, la police de Windows faite pour elles.
    Quand Inter n'a pas toutes les lettres d'une langue, une seule police pour toute l'appli."""
    noms = ["Segoe UI"] if langue in _SANS_INTER else ["Inter", "Inter Ext", *_POLICES.get(langue, ()), "Segoe UI"]
    return [*noms, ".AppleSystemUIFont"] if mac.ICI else noms


def formats() -> tuple[str, str, str, str]:
    """Pour écrire un montant : séparateur des milliers, des décimales, place de l'euro et du signe %."""
    return _FORMATS.get(langue, _ANGLAIS)


def milliers() -> str:
    """Ce qui sépare les milliers : « 1,234.50 » en anglais, « 1 234,50 » en français, « 1.234,50 » en allemand."""
    return formats()[0]


def forme(nombre: float) -> int:
    """Quelle forme d'un mot va avec ce nombre : 0 pour un seul, 1 pour plusieurs. Le russe, l'ukrainien et le polonais
    en ont trois (1, 2 à 4, 5 et plus), l'arabe quatre (1, 2, 3 à 10, le reste)."""
    n = abs(nombre)
    if langue in ("ru", "uk", "pl"):
        if n == 1 or langue != "pl" and n % 10 == 1 and n % 100 != 11:
            return 0
        return 1 if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else 2
    if langue == "ar":
        return n - 1 if n in (1, 2) else 2 if 3 <= n % 100 <= 10 else 3
    return 0 if n == 1 or n == 0 and langue in ("hi", "bn", "fa") else 1


def region() -> str:
    """Pour les mois et les jours écrits par Qt."""
    return module.REGION if module else "fr_FR"


def _bas(texte: str) -> str:
    """En minuscules. En turc, « I » et « İ » sont deux lettres : « ı » et « i »."""
    return (texte.replace("İ", "i").replace("I", "ı") if langue == "tr" else texte).lower()


def minuscules(texte: str) -> str:
    """Au milieu d'une phrase. En allemand, les noms gardent leur majuscule."""
    return texte if langue == "de" else _bas(texte)


def suite(texte: str) -> str:
    """Première lettre en minuscule, après une virgule (sauf en allemand)."""
    return texte if langue == "de" else _bas(texte[:1]) + texte[1:]


def majuscule(texte: str) -> str:
    """Première lettre en majuscule, le reste inchangé."""
    return ("İ" if langue == "tr" and texte[:1] == "i" else texte[:1].upper()) + texte[1:]


def tr(texte: str, *valeurs) -> str:
    texte = _textes.get(texte, texte)
    if not valeurs:
        return texte
    if langue in _A_L_ENVERS:                     # un nom latin garde son sens, avec ses parenthèses et ses chiffres
        valeurs = [f"\u2066{v}\u2069" if isinstance(v, str) and _latin(v) else v for v in valeurs]
    return texte.format(*valeurs)


def defaire() -> str:
    """Bouton qui défait ce qui vient d'être fait : « Annuler » en français, mais pas « Cancel » en anglais."""
    return module.DEFAIRE if module else "Annuler"


def revenir() -> str:
    """Bouton de retour à l'écran d'avant (« Return » serait le renvoi d'un colis)."""
    return module.REVENIR if module else "Retour"


def donnee(texte: str | None) -> str:
    return _donnees.get(texte, texte) if texte else ""


def origine(texte: str) -> str:
    return _origines.get(texte.lower(), texte)


def modules() -> list:
    """Toutes les langues sauf le français. Lent la première fois (tout est lu) : pour relire un export seulement."""
    return [_charger(code) for code in LANGUES if code != "fr"]


@lru_cache(maxsize=1)
def _toutes_origines() -> dict[str, str]:
    trouvees: dict[str, str] = {}
    for m in modules():
        for francais, traduit in m.DONNEES.items():
            trouvees.setdefault(traduit.lower(), francais)
    return trouvees


def origine_partout(texte: str) -> str:
    """Comme origine(), dans toutes les langues : pour relire un export fait avant un changement de langue."""
    trouve = origine(texte)
    return trouve if trouve != texte else _toutes_origines().get(texte.lower(), texte)


def compter(nombre: int, singulier: str) -> str | None:
    """« 3 purchases » : le nombre et le mot dans la langue choisie (None en français). « {0} » : place du nombre,
    s'il n'est pas devant."""
    formes = _mots.get(singulier)
    if not formes:
        return None
    mot = formes[min(forme(nombre), len(formes) - 1)]
    if "{0}" in mot or langue == "ar" and nombre in (1, 2):         # en arabe, le mot dit déjà « un » ou « deux »
        return mot.format(nombre)
    return f"{nombre} {mot}"
