"""Fabrique ressources/icone.ico (plusieurs tailles) à partir du logo dessiné dans inventaire/ui/logo.py.

À relancer seulement si le dessin change : python outils/creer_icone.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from PySide6.QtGui import QGuiApplication  # noqa: E402

from inventaire.ui import logo  # noqa: E402


def main() -> None:
    appli = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841 - nécessaire pour dessiner
    cible = RACINE / "ressources" / "icone.ico"
    logo.ecrire_ico(cible)
    print(f"{cible} : {cible.stat().st_size} octets, tailles {logo.TAILLES}")


if __name__ == "__main__":
    main()
