"""Langue de l'appli : les textes sont écrits en français dans le code, l'anglais vient de « en.py ».

- tr("Achats") : le texte dans la langue choisie ;
- tr("{0} sur {1}", a, b) : pareil, avec des valeurs ;
- donnee("en panne") : affiche un mot enregistré dans la base (toujours en français), sans changer la base ;
- origine("Bank card") : l'inverse, avant d'enregistrer.

La langue est fixée une fois, au démarrage (main.py), avant de charger le reste : la changer relance l'appli.
"""

from __future__ import annotations

import ctypes
import os

LANGUES = {"fr": "Français", "en": "English"}
VAR_LANGUE = "INVENTAIRE_LANGUE"                 # pour les essais

langue = "fr"
_textes: dict[str, str] = {}
_donnees: dict[str, str] = {}
_origines: dict[str, str] = {}
_mots: dict[str, tuple[str, str]] = {}


def langue_de_windows() -> str:
    """Français si Windows est en français, sinon anglais."""
    try:
        return "fr" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0C else "en"
    except (AttributeError, OSError):
        return "en"


def choisir(code: str) -> None:
    global langue
    langue = code if code in LANGUES else "fr"
    for dico in (_textes, _donnees, _origines, _mots):
        dico.clear()
    if langue == "en":
        from . import en
        _textes.update(en.TEXTES)
        _donnees.update(en.DONNEES)
        _origines.update({v.lower(): k for k, v in en.DONNEES.items()})
        _mots.update(en.MOTS)


def demarrer() -> None:
    """Choix fait dans les Réglages, sinon langue de Windows."""
    from .. import chemins
    choix = os.environ.get(VAR_LANGUE) or chemins.lire_config().get("langue")
    choisir(choix if choix in LANGUES else langue_de_windows())


def anglais() -> bool:
    return langue == "en"


def tr(texte: str, *valeurs) -> str:
    texte = _textes.get(texte, texte)
    return texte.format(*valeurs) if valeurs else texte


def defaire() -> str:
    """Bouton qui défait ce qui vient d'être fait : « Annuler » en français, mais pas « Cancel » en anglais."""
    return "Undo" if anglais() else "Annuler"


def revenir() -> str:
    """Bouton de retour à l'écran d'avant (« Return » serait le renvoi d'un colis)."""
    return "Back" if anglais() else "Retour"


def donnee(texte: str | None) -> str:
    return _donnees.get(texte, texte) if texte else ""


def origine(texte: str) -> str:
    return _origines.get(texte.lower(), texte)


def mots(singulier: str) -> tuple[str, str] | None:
    return _mots.get(singulier)
