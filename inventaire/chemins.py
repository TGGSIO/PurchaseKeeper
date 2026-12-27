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
import time
from pathlib import Path

from . import mac

NOM_DOSSIER = "PurchaseKeeper"
ANCIEN_DOSSIER = "InventaireDepenses"             # nom jusqu'à la version 3.1 : s'il existe, il reste utilisé tel quel
NOM_BASE = "inventaire.db"
SOUS_DOSSIERS = ("factures", "photos", "pieces", "sauvegardes")
ATTENTE = "attente"                               # factures « À vérifier », créé à la première


def patienter(action, essais: int = 8):
    """Un antivirus ou une synchronisation tient parfois un fichier un court instant : on réessaie (1 s environ)."""
    for n in range(essais):
        try:
            return action()
        except PermissionError:
            if n == essais - 1:
                raise
            time.sleep(0.03 * (n + 1))


def ecrire_fichier(chemin: Path, contenu: bytes, provisoire: Path | None = None) -> None:
    """Écrit à côté, attend que ce soit vraiment sur le disque, puis remplace : après une coupure de courant, le
    fichier est l'ancien ou le nouveau, jamais vide ni à moitié écrit."""
    provisoire = provisoire or chemin.with_name(chemin.name + ".ecriture")
    with open(provisoire, "wb") as f:
        f.write(contenu)
        f.flush()
        os.fsync(f.fileno())
    patienter(lambda: os.replace(provisoire, chemin))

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
        config = json.loads(_fichier_config().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return config if isinstance(config, dict) else {}


def ecrire_config(config: dict) -> None:
    """Écrit à côté puis remplace : une coupure au mauvais moment ne fait jamais perdre les réglages."""
    fichier = _fichier_config()
    provisoire = fichier.with_name(f"{fichier.name}.{os.getpid()}.ecriture")
    ecrire_fichier(fichier, json.dumps(config, ensure_ascii=False, indent=2).encode("utf-8"), provisoire)


def _dossier_choisi() -> Path | None:
    choisi = lire_config().get("dossier_donnees")
    return Path(choisi) if isinstance(choisi, str) and choisi else None


def dossier_absent() -> Path | None:
    """Le dossier choisi dans les Réglages, s'il n'est pas accessible (disque débranché, dossier renommé)."""
    d = _dossier_choisi()
    return d if d is not None and not d.is_dir() else None


def dossier_donnees() -> Path:
    d = _dossier_choisi() or dossier_base()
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
