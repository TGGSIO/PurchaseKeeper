"""Langue de l'appli : les textes sont écrits en français dans le code, les autres langues viennent de « en.py », « es.py »…

- tr("Achats") : le texte dans la langue choisie ;
- tr("{0} sur {1}", a, b) : pareil, avec des valeurs ;
- donnee("en panne") : affiche un mot enregistré dans la base (toujours en français), sans changer la base ;
- origine("Bank card") : l'inverse, avant d'enregistrer.

La langue est fixée une fois, au démarrage (main.py), avant de charger le reste : la changer relance l'appli.
"""

from __future__ import annotations

import ctypes
import os

from .. import mac

LANGUES = {"fr": "Français", "en": "English", "es": "Español", "de": "Deutsch", "it": "Italiano"}
_WINDOWS = {0x0C: "fr", 0x0A: "es", 0x07: "de", 0x10: "it"}      # numéros de langue de Windows
VAR_LANGUE = "INVENTAIRE_LANGUE"                 # pour les essais

langue = "fr"
module = None                                     # textes de la langue choisie (None en français)
_textes: dict[str, str] = {}
_donnees: dict[str, str] = {}
_origines: dict[str, str] = {}
_mots: dict[str, tuple[str, str]] = {}


def langue_de_windows() -> str:
    """La langue de Windows (ou du Mac) si l'appli la connaît, sinon l'anglais."""
    if mac.ICI:
        from PySide6.QtCore import QLocale
        code = (QLocale.system().uiLanguages() or ["en"])[0][:2].lower()
        return code if code in LANGUES else "en"
    try:
        return _WINDOWS.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF, "en")
    except (AttributeError, OSError):
        return "en"


def _charger(code: str):
    """Imports écrits en toutes lettres : le .exe n'embarque que ceux qu'il voit."""
    if code == "en":
        from . import en as choisi
    elif code == "es":
        from . import es as choisi
    elif code == "de":
        from . import de as choisi
    elif code == "it":
        from . import it as choisi
    else:
        return None
    return choisi


def choisir(code: str) -> None:
    global langue, module
    langue = code if code in LANGUES else "fr"
    module = _charger(langue)
    for dico in (_textes, _donnees, _origines, _mots):
        dico.clear()
    if module is not None:
        _textes.update(module.TEXTES)
        _donnees.update(module.DONNEES)
        _origines.update({v.lower(): k for k, v in module.DONNEES.items()})
        _mots.update(module.MOTS)
    if mac.ICI:
        from . import en
        adaptes = mac.adapter(_textes, en.TEXTES, langue)
        _textes.clear()
        _textes.update(adaptes)


def demarrer() -> None:
    """Choix fait dans les Réglages, sinon langue de Windows."""
    from .. import chemins
    choix = os.environ.get(VAR_LANGUE) or chemins.lire_config().get("langue")
    choisir(choix if choix in LANGUES else langue_de_windows())


def anglais() -> bool:
    return langue == "en"


def milliers() -> str:
    """Ce qui sépare les milliers : « 1,234.50 » en anglais, « 1 234,50 » en français, « 1.234,50 » ailleurs."""
    return {"fr": " ", "en": ","}.get(langue, ".")


def region() -> str:
    """Pour les mois et les jours écrits par Qt."""
    return module.REGION if module else "fr_FR"


def minuscules(texte: str) -> str:
    """Au milieu d'une phrase. En allemand, les noms gardent leur majuscule."""
    return texte if langue == "de" else texte.lower()


def suite(texte: str) -> str:
    """Première lettre en minuscule, après une virgule (sauf en allemand)."""
    return texte if langue == "de" else texte[:1].lower() + texte[1:]


def majuscule(texte: str) -> str:
    """Première lettre en majuscule, le reste inchangé."""
    return texte[:1].upper() + texte[1:]


def tr(texte: str, *valeurs) -> str:
    texte = _textes.get(texte, texte)
    return texte.format(*valeurs) if valeurs else texte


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


def origine_partout(texte: str) -> str:
    """Comme origine(), dans toutes les langues : pour relire un export fait avant un changement de langue."""
    trouve = origine(texte)
    if trouve != texte:
        return trouve
    for code in LANGUES:
        autre = _charger(code)
        for francais, traduit in (autre.DONNEES.items() if autre else ()):
            if traduit.lower() == texte.lower():
                return francais
    return texte


def mots(singulier: str) -> tuple[str, str] | None:
    return _mots.get(singulier)
