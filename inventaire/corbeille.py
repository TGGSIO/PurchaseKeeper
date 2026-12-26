"""Corbeille de l'appli : pendant une suppression annulable, les fichiers effacés (photos, factures,
documents) sont mis de côté au lieu d'être détruits, pour que « Annuler » puisse les remettre.

La corbeille est vidée au démarrage suivant (les fichiers de plus d'une heure).
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path

from . import chemins

_en_cours: list[tuple[Path, Path]] | None = None


def dossier() -> Path:
    d = chemins.dossier_donnees() / "corbeille"
    d.mkdir(exist_ok=True)
    return d


def commencer() -> None:
    global _en_cours
    _en_cours = []


def terminer() -> list[tuple[Path, Path]]:
    global _en_cours
    deplaces, _en_cours = _en_cours or [], None
    return deplaces


def effacer(chemin: Path) -> None:
    """Supprime un fichier ; pendant une suppression annulable, il est seulement mis à la corbeille."""
    if not chemin.is_file():
        return
    try:
        if _en_cours is None:
            chemin.unlink()
            return
        cible = dossier() / f"{time.time_ns()}_{chemin.name}"
        shutil.move(str(chemin), str(cible))
        _en_cours.append((chemin, cible))
    except OSError:
        pass


def restaurer(deplaces: list[tuple[Path, Path]]) -> None:
    for origine, cible in deplaces:
        try:
            origine.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(cible), str(origine))
        except OSError:
            pass


def vider(age_secondes: float = 3600) -> None:
    limite = time.time() - age_secondes
    for fichier in dossier().glob("*"):
        try:
            if fichier.is_file() and fichier.stat().st_mtime < limite:
                fichier.unlink()
        except OSError:
            pass
