"""Passage des données existantes (en clair) au format chiffré, sans risque.

1. Copie de sécurité de l'état actuel, NON chiffrée, dans « copie_avant_chiffrement_<date> » (pour revenir
   en arrière si besoin) ;
2. chiffrement de la base et de chaque fichier dans un dossier à part (« chiffrement_en_cours ») ;
3. vérification : chaque fichier chiffré est relu, déchiffré et comparé octet par octet à l'original ;
4. seulement si TOUT est identique : bascule (les fichiers chiffrés remplacent les originaux).
Si quelque chose échoue avant la bascule, rien n'est modifié ; pendant la bascule, tout est remis comme avant
à partir de la copie. Les anciennes copies non chiffrées ne sont supprimées qu'avec l'accord de l'utilisateur
(page Sécurité).
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import chemins, securite
from .langues import tr

DOSSIERS = ("factures", "photos", "pieces", chemins.ATTENTE)


class MigrationEchouee(Exception):
    pass


@dataclass
class Rapport:
    fichiers: int = 0
    base: bool = False
    copie: Path | None = None
    caches_vides: list[str] = field(default_factory=list)


def a_chiffrer(dossier: Path) -> tuple[bool, list[Path]]:
    """(la base est-elle en clair ?, fichiers en clair) dans le dossier des données."""
    base = Path(dossier) / chemins.NOM_BASE
    base_claire = base.is_file() and base.stat().st_size > 0 and not securite.est_chiffre(base)
    fichiers = [f for nom in DOSSIERS for f in sorted((Path(dossier) / nom).rglob("*"))
                if f.is_file() and not f.name.endswith(".ecriture") and not securite.est_chiffre(f)]
    return base_claire, fichiers


def migrer(dossier: Path, coffre: securite.Coffre, progression=None) -> Rapport:
    """Chiffre tout ce qui est encore en clair. La base ne doit pas être ouverte. Lève MigrationEchouee."""
    dossier = Path(dossier)
    base_claire, fichiers = a_chiffrer(dossier)
    rapport = Rapport(fichiers=len(fichiers), base=base_claire)
    if not base_claire and not fichiers:
        return rapport
    total = len(fichiers) + 1
    copie = dossier / f"copie_avant_chiffrement_{datetime.now():%Y-%m-%d_%H%M%S}"
    attente = dossier / "chiffrement_en_cours"
    shutil.rmtree(attente, ignore_errors=True)
    remplaces: list[Path] = []
    try:
        # 1. Copie de sécurité non chiffrée.
        copie.mkdir()
        base = dossier / chemins.NOM_BASE
        if base_claire:
            from .base import copier_base
            copier_base(base, copie / chemins.NOM_BASE)
        for f in fichiers:
            cible = copie / f.relative_to(dossier)
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, cible)
        rapport.copie = copie

        # 2 et 3. Chiffrement à part, puis vérification par relecture.
        attente.mkdir()
        prets: list[tuple[Path, Path]] = []
        if base_claire:
            donnees = (copie / chemins.NOM_BASE).read_bytes()
            chiffre = coffre.chiffreur("base").chiffrer(donnees, b"base-v1")
            (attente / chemins.NOM_BASE).write_bytes(chiffre)
            if securite.dechiffrer_base((attente / chemins.NOM_BASE).read_bytes(), coffre) != donnees:
                raise MigrationEchouee(tr("la base chiffrée ne se relit pas à l'identique"))
            cx = sqlite3.connect(":memory:")
            cx.deserialize(donnees)
            if cx.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise MigrationEchouee(tr("la base actuelle est abîmée : rien n'a été chiffré"))
            cx.close()
            prets.append((attente / chemins.NOM_BASE, base))
        for rang, f in enumerate(fichiers, start=1):
            if progression:
                progression(rang, total, f.name)
            donnees = f.read_bytes()
            cible = attente / f.relative_to(dossier)
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(coffre.chiffreur("fichiers").chiffrer(donnees))
            relu = coffre.chiffreur("fichiers").dechiffrer(cible.read_bytes())
            if hashlib.sha256(relu).digest() != hashlib.sha256(donnees).digest():
                raise MigrationEchouee(tr("le fichier « {0} » ne se relit pas à l'identique", f.name))
            prets.append((cible, f))

        # 4. Bascule.
        for chiffre, original in prets:
            chiffre.replace(original)
            remplaces.append(original)
    except MigrationEchouee:
        _annuler(dossier, copie, remplaces)
        shutil.rmtree(attente, ignore_errors=True)
        raise
    except Exception as exc:  # noqa: BLE001 - disque plein, fichier verrouillé... : on remet tout comme avant
        _annuler(dossier, copie, remplaces)
        shutil.rmtree(attente, ignore_errors=True)
        raise MigrationEchouee(tr("{0} pendant le chiffrement", type(exc).__name__)) from None
    shutil.rmtree(attente, ignore_errors=True)
    rapport.caches_vides = vider_caches_en_clair(dossier)
    return rapport


def _annuler(dossier: Path, copie: Path, remplaces: list[Path]) -> None:
    """Remet les originaux en clair à partir de la copie (si la bascule avait commencé)."""
    for original in remplaces:
        source = copie / original.relative_to(dossier)
        if source.is_file():
            shutil.copy2(source, original)
    if not remplaces:
        shutil.rmtree(copie, ignore_errors=True)       # rien n'a bougé : la copie ne sert à rien


def vider_caches_en_clair(dossier: Path) -> list[str]:
    """Les caches écrits avant la sécurité (textes lus par l'IA, annonces) sont simplement effacés."""
    vides = []
    ia = Path(dossier) / "ia.db"
    if ia.is_file():
        cx = sqlite3.connect(str(ia))
        try:
            with cx:
                for table in ("cache", "journal"):
                    try:
                        cx.execute(f"DELETE FROM {table} WHERE {'reponse' if table == 'cache' else 'message'} "
                                   f"NOT LIKE '{securite.PREFIXE_TEXTE}%'")
                    except sqlite3.Error:
                        pass
            cx.execute("VACUUM")
        except sqlite3.Error:
            pass                                  # cache abîmé : l'IA le refera, vos données sont déjà chiffrées
        finally:
            cx.close()
        vides.append(tr("cache de l'IA locale"))
    for cache in (Path(dossier) / "estimation").glob("cache.db"):
        try:
            cache.unlink(missing_ok=True)
        except OSError:
            continue
        vides.append(tr("cache des estimations"))
    return vides


# --- Anciennes copies non chiffrées -------------------------------------------------------

def anciennes_copies(dossier: Path) -> list[tuple[Path, str, int]]:
    """Copies en clair restées sur le disque : (chemin, description, taille en octets). Rien n'est supprimé ici."""
    dossier = Path(dossier)
    trouves = []

    def taille(p: Path) -> int:
        return p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*") if f.is_file())

    for p in sorted(dossier.glob("copie_avant_chiffrement_*")):
        trouves.append((p, tr("copie faite juste avant le chiffrement (base, factures, photos en clair)"), taille(p)))
    for p in sorted(dossier.glob("avant_restauration_*")):
        base = p / chemins.NOM_BASE
        if base.is_file() and not securite.est_chiffre(base):
            trouves.append((p, tr("données mises de côté lors d'une restauration (en clair)"), taille(p)))
    for p in sorted((dossier / "sauvegardes").glob("inventaire_*.db")):
        if not securite.est_chiffre(p):
            trouves.append((p, tr("sauvegarde automatique ancienne (en clair)"), taille(p)))
    return trouves


def supprimer(chemins_: list[Path]) -> int:
    supprimes = 0
    for p in chemins_:
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        else:
            p.unlink(missing_ok=True)
        supprimes += 0 if p.exists() else 1
    return supprimes
