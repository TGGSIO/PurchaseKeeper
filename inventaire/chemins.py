"""Emplacements des fichiers de l'appli.

- dossier de base : %LOCALAPPDATA%\\PurchaseKeeper, ou InventaireDepenses s'il existe déjà (ancien nom) ; il est
  fixe et contient config.json et le journal (sur Mac : ~/Library/Application Support/PurchaseKeeper) ;
- dossier des données : par défaut le dossier de base, modifiable dans les Paramètres.
  Il contient la base SQLite et les sous-dossiers factures, photos, pieces et sauvegardes.

Dans la base, les fichiers sont enregistrés en chemin relatif au dossier des données :
on peut donc déplacer ce dossier sans rien casser.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from . import mac

NOM_DOSSIER = "PurchaseKeeper"
ANCIEN_DOSSIER = "InventaireDepenses"             # nom jusqu'à la version 3.1 : s'il existe, il reste utilisé tel quel
NOM_BASE = "inventaire.db"
SOUS_DOSSIERS = ("factures", "photos", "pieces", "sauvegardes")

# Variable d'environnement utilisée par les tests pour ne jamais toucher aux vraies données.
VAR_DOSSIER_TEST = "INVENTAIRE_DOSSIER"


def dossier_base() -> Path:
    force = os.environ.get(VAR_DOSSIER_TEST)
    if force:
        d = Path(force)
    else:
        racine = str(mac.dossier_applis()) if mac.ICI else \
            os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        ancien = Path(racine) / ANCIEN_DOSSIER
        d = ancien if ancien.is_dir() else Path(racine) / NOM_DOSSIER
    d.mkdir(parents=True, exist_ok=True)
    return d


def _fichier_config() -> Path:
    return dossier_base() / "config.json"


def lire_config() -> dict:
    try:
        return json.loads(_fichier_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ecrire_config(config: dict) -> None:
    """Écrit à côté puis remplace : une coupure au mauvais moment ne fait jamais perdre les réglages."""
    fichier = _fichier_config()
    provisoire = fichier.with_name(f"{fichier.name}.{os.getpid()}.ecriture")
    provisoire.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(provisoire, fichier)


def dossier_donnees() -> Path:
    choisi = lire_config().get("dossier_donnees")
    d = Path(choisi) if choisi else dossier_base()
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        # Dossier choisi inaccessible (disque débranché...) : on retombe sur le dossier de base.
        d = dossier_base()
    for nom in SOUS_DOSSIERS:
        (d / nom).mkdir(exist_ok=True)
    return d


def definir_dossier_donnees(dossier: Path | None) -> None:
    config = lire_config()
    if dossier is None or Path(dossier) == dossier_base():
        config.pop("dossier_donnees", None)
    else:
        config["dossier_donnees"] = str(dossier)
    ecrire_config(config)


def chemin_base() -> Path:
    return dossier_donnees() / NOM_BASE


def absolu(relatif: str | None) -> Path | None:
    """Chemin complet d'un fichier enregistré en relatif dans la base."""
    if not relatif:
        return None
    return dossier_donnees() / relatif


def ressource(relatif: str) -> Path:
    """Fichier livré avec l'appli (icône, données OCR), aussi bien en .exe qu'en développement."""
    racine = getattr(sys, "_MEIPASS", None)
    if racine:
        return Path(racine) / relatif
    return Path(__file__).resolve().parent.parent / relatif
