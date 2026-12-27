"""Documents rattachés à un objet : page de garantie, manuel, conditions de vente (PDF ou image).

Le fichier est copié dans le sous-dossier « pieces » des données ; son texte (lu directement ou par
OCR, hors ligne) est gardé dans la base pour ne pas le relire à chaque fois.
"""

from __future__ import annotations

from pathlib import Path

from . import achats, chemins
from .base import Base, maintenant, tout_ou_rien

EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png")


@tout_ou_rien
def ajouter(db: Base, achat_id: int, source: Path) -> int:
    relatif = achats.copier_fichier(Path(source), "pieces", f"doc{achat_id}")
    return db.inserer("documents", {"achat_id": achat_id, "fichier": relatif, "nom_original": Path(source).name,
                                    "ajoute_le": maintenant()})


def lister(db: Base, achat_id: int) -> list:
    return db.tous("SELECT * FROM documents WHERE achat_id = ? ORDER BY id", (achat_id,))


@tout_ou_rien
def supprimer(db: Base, document_id: int) -> None:
    document = db.lire("documents", document_id)
    if document:
        achats._effacer(document["fichier"])
        db.supprimer("documents", document_id)


def chemin(document) -> Path | None:
    return chemins.absolu(document["fichier"])


def lire_texte(fichier: Path) -> str:
    """Texte du document (PDF lu directement, ou OCR). À appeler hors du fil principal."""
    from .factures import lecture
    return lecture.lire_fichier(fichier).texte


def enregistrer_texte(db: Base, document_id: int, texte: str) -> None:
    db.modifier("documents", document_id, {"texte": texte})
