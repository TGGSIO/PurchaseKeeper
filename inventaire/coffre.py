"""Mots de passe gardés par Windows (Gestionnaire d'identification), jamais dans la base ni dans un fichier.

Sert au mot de passe du calendrier Apple et aux clés de l'accès officiel eBay.
Les tests remplacent `_trousseau` par un coffre en mémoire pour ne pas toucher au vrai.
"""

from __future__ import annotations

from .langues import tr

SERVICE = "InventaireDepenses"

_trousseau = None   # coffre utilisé ; choisi au premier appel


class CoffreIndisponible(Exception):
    """Le Gestionnaire d'identification de Windows ne répond pas."""


def _coffre():
    global _trousseau
    if _trousseau is None:
        try:
            # Le coffre Windows est demandé explicitement : dans le .exe, la détection automatique
            # de keyring ne trouve pas toujours ses modules.
            from keyring.backends.Windows import WinVaultKeyring
            _trousseau = WinVaultKeyring()
        except Exception as exc:  # noqa: BLE001 - module absent ou système non Windows
            raise CoffreIndisponible(tr("Le coffre de mots de passe de Windows est indisponible ({0}).", exc)) from None
    return _trousseau


def lire(nom: str) -> str:
    """Mot de passe enregistré sous ce nom, ou chaîne vide."""
    try:
        return _coffre().get_password(SERVICE, nom) or ""
    except CoffreIndisponible:
        raise
    except Exception as exc:  # noqa: BLE001
        raise CoffreIndisponible(tr("Lecture impossible dans le coffre de Windows ({0}).", exc)) from None


def ecrire(nom: str, valeur: str) -> None:
    """Enregistre le mot de passe ; une valeur vide l'efface."""
    if not valeur:
        effacer(nom)
        return
    try:
        _coffre().set_password(SERVICE, nom, valeur)
    except CoffreIndisponible:
        raise
    except Exception as exc:  # noqa: BLE001
        raise CoffreIndisponible(tr("Enregistrement impossible dans le coffre de Windows ({0}).", exc)) from None


def effacer(nom: str) -> None:
    try:
        _coffre().delete_password(SERVICE, nom)
    except CoffreIndisponible:
        raise
    except Exception:  # noqa: BLE001 - rien à effacer
        pass


class CoffreEnMemoire:
    """Coffre de remplacement pour les tests et l'essai automatique : rien n'est écrit sur le PC."""

    def __init__(self):
        self.contenu: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, nom: str):
        return self.contenu.get((service, nom))

    def set_password(self, service: str, nom: str, valeur: str) -> None:
        self.contenu[(service, nom)] = valeur

    def delete_password(self, service: str, nom: str) -> None:
        self.contenu.pop((service, nom), None)


def utiliser_coffre_en_memoire() -> CoffreEnMemoire:
    """Remplace le coffre de Windows par un coffre en mémoire (tests, essai automatique du .exe)."""
    global _trousseau
    _trousseau = CoffreEnMemoire()
    return _trousseau
