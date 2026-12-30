"""Remplit un dossier d'essai (données inventées) : python essais/demo.py <dossier vide>. L'appli Rust l'ouvre avec INVENTAIRE_DOSSIER."""
import os, sys
from pathlib import Path
os.environ["INVENTAIRE_DOSSIER"] = sys.argv[1]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from inventaire import chemins, demo
from inventaire.base import Base
db = Base(chemins.chemin_base()); demo.remplir(db); db.fermer(); print("fini", chemins.chemin_base())
