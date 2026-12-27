"""Outils communs aux tests. Chaque test travaille dans un dossier temporaire : les vraies données
de l'utilisateur ne sont jamais touchées."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from inventaire import chemins  # noqa: E402
from inventaire.base import Base  # noqa: E402


@pytest.fixture(autouse=True)
def coffre_de_test():
    """Aucun test ne touche au vrai coffre de mots de passe de Windows."""
    from inventaire import coffre
    return coffre.utiliser_coffre_en_memoire()


@pytest.fixture
def comme_windows(monkeypatch):
    """Essaie la partie Windows de l'appli, même sur un Mac (la partie Mac a ses propres tests : test_mac.py)."""
    from inventaire import mac
    monkeypatch.setattr(mac, "ICI", False)


@pytest.fixture
def dossier(tmp_path, monkeypatch) -> Path:
    """Dossier de données vide et isolé."""
    monkeypatch.setenv(chemins.VAR_DOSSIER_TEST, str(tmp_path / "donnees"))
    return chemins.dossier_donnees()


@pytest.fixture
def db(dossier):
    base = Base(chemins.chemin_base())
    yield base
    base.fermer()


def creer_achat(db, nom="Objet", prix=100.0, date_achat="2024-03-12", **champs) -> int:
    from inventaire import achats
    return achats.enregistrer(db, {"nom": nom, "prix_ttc": prix, "date_achat": date_achat, **champs})
