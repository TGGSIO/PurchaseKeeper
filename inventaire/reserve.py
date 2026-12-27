"""Bibliothèques mises en réserve dans le .exe : lecture des PDF (pymupdf) et des photos (tesserocr), 95 Mo.

Le .exe se décompresse à chaque ouverture. Ces deux-là ne servent qu'aux factures : elles restent rangées dans le .exe
(voir construire.py) et ne sont sorties, dans le même dossier provisoire que le reste, qu'une fois la fenêtre affichée,
ou tout de suite si une facture les demande avant. La fenêtre apparaît ainsi un tiers plus vite.
Hors du .exe Windows (Mac, sources), il n'y a pas de réserve : rien à faire.
"""

from __future__ import annotations

import importlib
import sys
import threading
from pathlib import Path

INDEX = "_reserve"                                # module fabriqué par construire.py : la liste des fichiers
CONCERNEES = ("pymupdf", "tesserocr")

_verrou = threading.Lock()
_sorties = False
_arret = False


class _AuPremierImport:
    """Quelqu'un importe une bibliothèque de la réserve : elle est d'abord sortie, puis l'import suit son cours."""

    @staticmethod
    def find_spec(nom, chemin=None, cible=None):   # noqa: ARG004 - signature imposée par Python
        if nom in CONCERNEES:
            sortir()
        return None


def installer() -> None:
    if getattr(sys, "frozen", False) and _AuPremierImport not in sys.meta_path:
        sys.meta_path.insert(0, _AuPremierImport)


def arreter() -> None:
    """L'appli se ferme : inutile de finir de tout sortir."""
    global _arret
    _arret = True


def sortir(en_avance: bool = False) -> None:
    """Sort les fichiers de la réserve (une seule fois). `en_avance` : peut s'arrêter en route si l'appli se ferme."""
    global _sorties
    with _verrou:
        if _sorties or not getattr(sys, "frozen", False):
            return
        try:
            fichiers = importlib.import_module(INDEX).CONTENU
        except ModuleNotFoundError:                # .exe fabriqué sans réserve
            _sorties = True
            return
        racine = Path(sys._MEIPASS)
        for numero, relatif in enumerate(fichiers):
            if en_avance and _arret:
                return
            cible = racine / relatif
            if cible.is_file():
                continue
            nom = f"{INDEX}_{numero}"
            contenu = importlib.import_module(nom).CONTENU
            del sys.modules[nom]                   # le contenu ne reste pas en mémoire
            cible.parent.mkdir(parents=True, exist_ok=True)
            provisoire = cible.with_name(cible.name + ".ecriture")
            provisoire.write_bytes(contenu)
            provisoire.replace(cible)
        importlib.invalidate_caches()
        _sorties = True
