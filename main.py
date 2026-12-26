"""PurchaseKeeper — point d'entrée.

Options :
  --alerte             prévient si une garantie se termine bientôt, puis s'arrête (lancé par Windows)
  --autotest <dossier> essai automatique de toute l'appli, avec captures d'écran et rapport
  --demo               données d'exemple (seulement avec la variable INVENTAIRE_DOSSIER, pour les essais)
"""

import sys

from inventaire import langues

if __name__ == "__main__":
    langues.demarrer()                                 # avant tout le reste : les textes sont prêts au chargement
    from inventaire.lancement import principal
    sys.exit(principal(sys.argv[1:]))
