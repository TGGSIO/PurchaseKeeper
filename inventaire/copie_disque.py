"""Sauvegarde automatique sur un autre disque : une fois par semaine, quand l'appli est ouverte et le disque branché.

C'est la même sauvegarde complète que dans les Réglages (chiffrée si le mot de passe est actif). Elle est écrite sous
un nom provisoire, relue en entier, puis seulement mise à sa place. Le disque est reconnu à son numéro : si sa lettre
change, il est retrouvé, et rien n'est écrit sur un autre disque qui aurait pris sa lettre.
"""

from __future__ import annotations

import ctypes
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

from . import chemins, echanges, mac, securite

INTERVALLE = timedelta(days=7)
RETARD = timedelta(days=21)                       # au-delà, on demande de brancher le disque
GARDEES = 8                                       # deux mois de sauvegardes
NOM = re.compile(r"PurchaseKeeper_\d{4}-\d{2}-\d{2}\.zip")
PROVISOIRE = "PurchaseKeeper_en_cours.zip"


# --- Disques --------------------------------------------------------------------------------

def _racine(dossier: Path) -> str:
    return str(mac.racine(dossier)) if mac.ICI else Path(dossier).anchor


def numero_volume(dossier: Path) -> int | str | None:
    """Numéro du disque (donné au formatage), ou None s'il n'est pas branché ou n'en a pas."""
    if mac.ICI:
        return mac.identifiant_volume(dossier)
    numero = ctypes.c_uint32()
    try:
        ok = ctypes.windll.kernel32.GetVolumeInformationW(_racine(dossier), None, 0, ctypes.byref(numero), None, None,
                                                          None, 0)
    except (AttributeError, OSError):
        return None
    return numero.value if ok else None


def _racines() -> list[str]:
    if mac.ICI:
        return [str(d) for d in mac.racines()]
    masque = ctypes.windll.kernel32.GetLogicalDrives()
    return [f"{chr(65 + i)}:\\" for i in range(2, 26) if masque >> i & 1]       # sans A: et B: (disquettes)


def _disque_physique(dossier: Path) -> int | None:
    """Numéro du disque matériel : deux partitions d'un même disque ont le même."""
    if mac.ICI:
        return mac.disque_physique(dossier)
    lettre = Path(dossier).drive
    if not re.fullmatch(r"[A-Za-z]:", lettre):
        return None
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    poignee = k.CreateFileW(f"\\\\.\\{lettre}", 0, 3, None, 3, 0, None)
    if poignee in (None, ctypes.c_void_p(-1).value):
        return None
    try:
        sortie, lu = (ctypes.c_uint32 * 3)(), ctypes.c_uint32()
        ok = k.DeviceIoControl(ctypes.c_void_p(poignee), 0x2D1080, None, 0, sortie, 12, ctypes.byref(lu), None)
        return sortie[1] if ok else None
    finally:
        k.CloseHandle(ctypes.c_void_p(poignee))


def meme_disque(dossier: Path) -> bool:
    ici, la = _disque_physique(chemins.dossier_donnees()), _disque_physique(dossier)
    return ici == la if ici is not None and la is not None else _racine(dossier) == _racine(chemins.dossier_donnees())


# --- Réglage (config.json) ------------------------------------------------------------------

def definir(dossier: Path | None) -> None:
    config = {c: v for c, v in chemins.lire_config().items() if not c.startswith("copie_")}
    if dossier is not None:
        config |= {"copie_dossier": str(dossier), "copie_volume": numero_volume(dossier)}
    chemins.ecrire_config(config)


def choisi() -> Path | None:
    dossier = chemins.lire_config().get("copie_dossier")
    return Path(dossier) if isinstance(dossier, str) and dossier else None


def derniere() -> datetime | None:
    try:
        return datetime.fromisoformat(chemins.lire_config().get("copie_derniere", ""))
    except (TypeError, ValueError):
        return None


def noter_reussie(quand: datetime | None = None) -> None:
    chemins.ecrire_config({**chemins.lire_config(), "copie_derniere": (quand or datetime.now()).isoformat(" ", "seconds")})


def a_faire(maintenant: datetime | None = None) -> bool:
    """Vrai si la dernière a une semaine (ou si l'horloge du PC a reculé)."""
    maintenant, faite = maintenant or datetime.now(), derniere()
    return choisi() is not None and (faite is None or not timedelta(0) <= maintenant - faite < INTERVALLE)


def en_retard(maintenant: datetime | None = None) -> bool:
    faite = derniere()
    return choisi() is not None and faite is not None and (maintenant or datetime.now()) - faite >= RETARD


def trouver() -> Path | None:
    """Le dossier choisi, s'il est accessible, même si la lettre du disque a changé. Jamais créé."""
    dossier, numero = choisi(), chemins.lire_config().get("copie_volume")
    if dossier is None:
        return None
    if numero is None:
        return dossier if dossier.is_dir() else None
    if numero_volume(dossier) == numero:
        return dossier if dossier.is_dir() else None
    if dossier.drive.startswith("\\\\"):
        return None
    for racine in _racines():
        ailleurs = Path(racine) / dossier.relative_to(_racine(dossier))
        if numero_volume(Path(racine)) == numero and ailleurs.is_dir():
            return ailleurs
    return None


# --- Sauvegarde -----------------------------------------------------------------------------

def sauvegarder(dossier: Path, base: bytes | None, coffre) -> Path:
    """Écrit la sauvegarde, la relit en entier, puis la met en place et retire les plus anciennes.
    Peut tourner hors du fil principal : `base` et `coffre` sont pris avant, dans le fil principal."""
    provisoire = dossier / PROVISOIRE
    try:
        echanges.sauvegarde_zip(provisoire, base=base, coffre_=coffre)
        echanges.controler_sauvegarde(provisoire, coffre)
        cible = dossier / f"PurchaseKeeper_{datetime.now():%Y-%m-%d}.zip"
        os.replace(provisoire, cible)
    finally:
        for reste in (provisoire, provisoire.with_name(provisoire.name + ".ecriture")):
            try:
                reste.unlink(missing_ok=True)
            except OSError:
                pass
    anciennes = sorted(f for f in dossier.iterdir() if NOM.fullmatch(f.name) and f != cible)
    for f in anciennes[:max(0, len(anciennes) - GARDEES + 1)]:
        try:
            f.unlink()
        except OSError:
            pass
    return cible


def base_actuelle(db) -> tuple[bytes | None, object]:
    """À appeler dans le fil principal : la base telle qu'elle est maintenant, et la clé en cours."""
    coffre = securite.coffre()
    if securite.configure(chemins.dossier_donnees()) and coffre is None:
        raise securite.Verrouille
    if coffre is None:
        return None, None
    db.sauver()
    return db.cx.serialize(), coffre
