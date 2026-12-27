"""Mises à jour de l'appli, depuis les versions publiées sur GitHub (comme MediaGrabber).

Publier une mise à jour = créer sur le dépôt une version « vX.Y.Z » avec PurchaseKeeper.exe. L'appli demande
seulement à GitHub quelle est la dernière version : aucune donnée n'est envoyée.

L'appli tient dans un seul fichier. Pour se mettre à jour, elle télécharge le nouveau à côté d'elle, contrôle sa
taille et son empreinte (SHA-256, donnée par GitHub), puis, une fois tout fermé, prend sa place et se relance.
L'ancien fichier est gardé jusqu'à ce que le nouveau ait démarré. Les données ne sont jamais touchées.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from . import VERSION, chemins, mac

DEPOT = "TGGSIO/PurchaseKeeper"
SILENCE = 7 * 86400                               # « Plus tard » : une semaine sans reparler de cette version
VAR_ESSAI = "INVENTAIRE_MAJ_ESSAI"                # faux GitHub des tests : sur ce PC, et avec un dossier de test


class Arrete(Exception):
    """L'appli se ferme pendant le téléchargement."""


@dataclass(frozen=True)
class Nouveaute:
    version: str
    page: str
    adresse: str = ""
    taille: int = 0
    empreinte: str = ""


def _serveurs() -> tuple[str, str]:
    essai = os.environ.get(VAR_ESSAI, "")
    if os.environ.get(chemins.VAR_DOSSIER_TEST) and re.fullmatch(r"http://127\.0\.0\.1:\d+", essai):
        return essai, essai
    return "https://api.github.com", "https://github.com"


def _demander(adresse: str, delai: int):
    import urllib.request                         # ici : l'appli s'ouvre plus vite
    return urllib.request.urlopen(urllib.request.Request(adresse, headers={
        "User-Agent": "PurchaseKeeper", "Accept": "application/vnd.github+json, */*"}), timeout=delai)


def nombres(version: str) -> tuple[int, ...]:
    n = [int(x) for x in re.findall(r"\d+", version or "")][:4]
    return tuple(n + [0] * (4 - len(n)))


def chercher() -> Nouveaute | None:
    """La dernière version publiée si elle est plus récente que celle-ci, sinon None."""
    api, site = _serveurs()
    with _demander(f"{api}/repos/{DEPOT}/releases/latest", 15) as reponse:
        publiee = json.loads(reponse.read(2_000_000))
    version = str(publiee.get("tag_name", "")).lstrip("vV")
    if not re.fullmatch(r"\d+(\.\d+){1,3}", version) or nombres(version) <= nombres(VERSION):
        return None
    page = f"{site}/{DEPOT}/releases/tag/v{version}"
    if mac.ICI:                                   # l'appli Mac se remplace à la main ; et seulement si elle existe
        fin = f"_Mac_{'Apple' if platform.machine() == 'arm64' else 'Intel'}.dmg"
        existe = any(str(f.get("name", "")).endswith(fin) for f in publiee.get("assets", []))
        return Nouveaute(version, page) if existe else None
    for f in publiee.get("assets", []):
        adresse, empreinte = str(f.get("browser_download_url", "")), str(f.get("digest") or "")
        if (f.get("name") == "PurchaseKeeper.exe" and adresse.startswith(f"{site}/{DEPOT}/releases/download/")
                and re.fullmatch(r"sha256:[0-9a-f]{64}", empreinte)):
            return Nouveaute(version, page, adresse, int(f.get("size") or 0), empreinte[7:])
    return Nouveaute(version, page)


# --- Installation ---------------------------------------------------------------------------

def _voisin(exe: Path, fin: str) -> Path:
    return exe.with_name(exe.name + fin)


def nouveau(exe: Path) -> Path:
    return _voisin(exe, ".nouveau")


def ancien(exe: Path) -> Path:
    return _voisin(exe, ".ancien")


def peut_installer(n: Nouveaute, exe: Path | None = None) -> bool:
    """Faux : l'appli tourne depuis le code, ou Windows interdit d'écrire dans son dossier. On ouvre alors la page."""
    if not n.adresse or (exe is None and not getattr(sys, "frozen", False)):
        return False
    essai = _voisin(exe or Path(sys.executable), ".essai")
    try:
        essai.write_bytes(b"")
        essai.unlink()
    except OSError:
        return False
    return True


def telecharger(n: Nouveaute, exe: Path, avance=None, arret=None) -> Path:
    """Télécharge et contrôle le nouveau fichier, à côté de l'appli. Au moindre doute : effacé, et une erreur."""
    cible, total, empreinte = nouveau(exe), 0, hashlib.sha256()
    try:
        with _demander(n.adresse, 60) as reponse, open(cible, "wb") as f:
            while bloc := reponse.read(262144):
                if arret is not None and arret.is_set():
                    raise Arrete
                f.write(bloc)
                empreinte.update(bloc)
                total += len(bloc)
                if total > n.taille:
                    break
                if avance is not None:
                    avance(int(total * 100 / n.taille))
        if total != n.taille or empreinte.hexdigest() != n.empreinte:
            raise ValueError("fichier incomplet ou différent de celui publié")
    except BaseException:
        cible.unlink(missing_ok=True)
        raise
    return cible


def _patienter(action, essais: int = 20) -> None:
    """Un antivirus peut retenir un fichier quelques secondes : on réessaie avant d'abandonner."""
    for reste in range(essais - 1, -1, -1):
        try:
            return action()
        except PermissionError:
            if not reste:
                raise
            time.sleep(0.5)


def remplacer(exe: Path, essais: int = 20) -> None:
    """Le nouveau fichier prend la place de l'appli. En cas d'échec, l'ancien est remis et l'erreur est renvoyée.
    À n'appeler qu'une fois tout fermé : ensuite, l'appli en cours ne peut plus lire son propre fichier."""
    neuf, vieux = nouveau(exe), ancien(exe)
    if not neuf.is_file():
        raise FileNotFoundError(neuf.name)
    _patienter(lambda: vieux.unlink(missing_ok=True), essais)
    _patienter(lambda: os.replace(exe, vieux), essais)
    try:
        _patienter(lambda: os.replace(neuf, exe), essais)
    except OSError:
        os.replace(vieux, exe)
        raise


def effacer(fichier: Path) -> None:
    try:
        fichier.unlink(missing_ok=True)
    except OSError:
        pass                                      # encore utilisé : ce sera pour la prochaine fois


# --- Réglages (config.json : rien de personnel) -----------------------------------------------

def automatique() -> bool:
    return chemins.lire_config().get("maj_auto", True) is not False


def definir_automatique(actif: bool) -> None:
    chemins.ecrire_config({**chemins.lire_config(), "maj_auto": bool(actif)})


def plus_tard(version: str) -> None:
    chemins.ecrire_config({**chemins.lire_config(), "maj_plus_tard": {"version": version, "date": time.time()}})


def refusee_recemment(version: str) -> bool:
    dernier = chemins.lire_config().get("maj_plus_tard")
    if not isinstance(dernier, dict) or dernier.get("version") != version:
        return False
    date = dernier.get("date")
    return isinstance(date, (int, float)) and 0 <= time.time() - date < SILENCE
