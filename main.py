"""Inventaire & Dépenses — point d'entrée.

Options :
  --autotest <dossier> essai automatique de toute l'appli, avec captures d'écran et rapport
  --demo               données d'exemple (seulement avec la variable INVENTAIRE_DOSSIER, pour les essais)
"""

import sys

from inventaire.lancement import principal

if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
