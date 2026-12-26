"""Fabrique les 7 factures d'exemple FICTIVES de la version 1.7, en PDF, à glisser dans l'appli pour l'essayer.

Usage : .venv\\Scripts\\python.exe outils\\creer_factures_exemple.py [dossier]
Par défaut : le dossier « factures_exemple_1_7 » à côté de l'appli.
"""

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from inventaire.simulateurs.factures_exemples import creer_tous  # noqa: E402

if __name__ == "__main__":
    dossier = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "factures_exemple_1_7"
    for chemin in creer_tous(dossier):
        print(chemin)
