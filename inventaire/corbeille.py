"""Corbeille de l'appli : pendant une suppression annulable, les fichiers effacés (photos, factures,
documents) sont mis de côté au lieu d'être détruits, pour que « Annuler » puisse les remettre.

La corbeille est vidée au démarrage suivant (les fichiers de plus d'une heure).
"""

from __future__ import annotations

import shutil
import time
from contextlib import contextmanager
from pathlib import Path

from . import chemins

_en_cours: list[tuple[Path, Path]] | None = None
_copies: list[Path] = []           # fichiers rangés pendant l'opération en cours (voir `operation`)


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


def copie(chemin: Path) -> None:
    """Un fichier vient d'être rangé dans les données : il repartira si l'opération en cours échoue."""
    _copies.append(chemin)


@contextmanager
def operation():
    """Fichiers d'une opération « tout ou rien » (`Base.ensemble`) : si elle échoue, ceux qu'elle a rangés sont
    retirés et ceux qu'elle a effacés reviennent."""
    global _en_cours
    annulable = _en_cours is not None          # dans une suppression annulable : la corbeille garde tout
    if not annulable:
        _en_cours = []
    repere = len(_en_cours)
    _copies.clear()
    try:
        yield
    except BaseException:
        for chemin in _copies:
            try:
                chemin.unlink(missing_ok=True)
            except OSError:
                pass
        restaurer(_en_cours[repere:])
        del _en_cours[repere:]
        raise
    else:
        if not annulable:
            for _, cible in _en_cours:
                try:
                    cible.unlink()
                except OSError:                # tenu par un autre programme : vidé à un prochain démarrage
                    pass
    finally:
        _copies.clear()
        if not annulable:
            _en_cours = None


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
