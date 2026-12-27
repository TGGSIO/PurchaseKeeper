"""Sécurité : mot de passe principal, clé de secours, chiffrement de toutes les données sur le disque.

PRINCIPE (« enveloppes ») :
- une CLÉ DE DONNÉES aléatoire (256 bits) chiffre tout : la base, les factures, les photos, les documents,
  les pièces jointes, les caches, les sauvegardes ;
- cette clé n'est JAMAIS écrite en clair. Le fichier `securite.json` (à côté de la base) en contient deux
  copies chiffrées : l'une avec une clé tirée du mot de passe (Argon2id, coûteux exprès pour freiner les
  essais), l'autre avec une clé tirée de la clé de secours ;
- changer le mot de passe ne fait donc que rechiffrer cette petite enveloppe : les données ne bougent pas ;
- la clé de données ne vit qu'en mémoire, tant que l'appli est déverrouillée ; elle est effacée au
  verrouillage (au mieux de ce que permet Python).
Sans le mot de passe NI la clé de secours, les données sont irrécupérables : personne, pas même l'auteur
de l'appli, ne peut les rouvrir.

CHIFFREMENT : AES-256-GCM (bibliothèque `cryptography`), qui chiffre ET détecte toute modification.
Format d'un fichier chiffré : b"IDE1" + nonce (12 octets) + données chiffrées (avec leur étiquette de 16 octets).
Des sous-clés distinctes sont tirées de la clé de données (HKDF) pour chaque usage.

Pourquoi pas SQLCipher pour la base ? Il faut une bibliothèque compilée (DLL) qui n'existe pas de façon
fiable pour Python 3.14 et qui complique la fabrication du .exe. Ici la base SQLite est chiffrée en un seul
bloc avec la même bibliothèque que tout le reste, et ouverte EN MÉMOIRE pendant que l'appli est déverrouillée
(une base d'inventaire fait quelques mégaoctets) : rien de lisible n'est jamais écrit sur le disque.

SUITE PRÉVUE (consultation depuis l'iPhone, non faite) : un « instantané » en lecture seule (achats,
garanties, colis) serait exporté en JSON, chiffré avec une sous-clé dédiée `instantane` tirée de la clé de
données (format « IDE1 » ci-dessus, données associées = b"instantane-v1"), puis déposé sur un serveur qui ne
voit que des octets chiffrés. L'iPhone recevrait la sous-clé une seule fois (QR code affiché par l'appli),
jamais le mot de passe : il pourrait lire l'instantané, mais ni le modifier ni ouvrir le reste.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sqlite3
import tempfile
import time
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from . import chemins
from .langues import tr

MAGIC = b"IDE1"
NOM_FICHIER = "securite.json"
LONGUEUR_MINIMUM = 10
ARGON2 = {"iterations": 3, "lanes": 4, "memory_cost": 131072}       # 128 Mo de mémoire par essai
PREFIXE_TEXTE = "chiffre:"
ALPHABET_SECOURS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"                 # sans 0/O ni 1/I/L : se recopie sans erreur


class MotDePasseIncorrect(Exception):
    def __init__(self, attente: int = 0):
        super().__init__(tr("mot de passe incorrect"))
        self.attente = attente


class TropDEssais(Exception):
    def __init__(self, attente: int):
        super().__init__(tr("trop d'essais : attendez {0} s", attente))
        self.attente = attente


class Verrouille(Exception):
    """Un fichier chiffré a été demandé alors que l'appli est verrouillée."""


class FichierAbime(OSError):
    """Fichier chiffré devenu illisible (disque en fin de vie, copie coupée)."""


# --- Chiffreur ----------------------------------------------------------------------------

class Chiffreur:
    """AES-256-GCM avec une clé donnée (thread-safe)."""

    def __init__(self, cle: bytes):
        self._aes = AESGCM(bytes(cle))
        self._cle_hmac = bytes(cle)

    def chiffrer(self, donnees: bytes, contexte: bytes = MAGIC) -> bytes:
        nonce = os.urandom(12)
        return MAGIC + nonce + self._aes.encrypt(nonce, donnees, contexte)

    def dechiffrer(self, donnees: bytes, contexte: bytes = MAGIC) -> bytes:
        if not donnees.startswith(MAGIC) or len(donnees) < len(MAGIC) + 28:
            raise ValueError(tr("données non chiffrées par l'appli"))
        return self._aes.decrypt(donnees[4:16], donnees[16:], contexte)

    def chiffrer_texte(self, texte: str) -> str:
        return PREFIXE_TEXTE + base64.b64encode(self.chiffrer(texte.encode("utf-8"))).decode("ascii")

    def dechiffrer_texte(self, texte: str | None) -> str | None:
        if texte is None or not str(texte).startswith(PREFIXE_TEXTE):
            return texte
        return self.dechiffrer(base64.b64decode(texte[len(PREFIXE_TEXTE):])).decode("utf-8")

    def empreinte(self, texte: str) -> str:
        """Identifiant stable d'un texte, sans le révéler (clé de cache)."""
        return hmac.new(self._cle_hmac, texte.encode("utf-8"), hashlib.sha256).hexdigest()


class Coffre:
    """La clé de données en mémoire, et ses sous-clés par usage."""

    USAGES = ("base", "fichiers", "ia", "estimation", "sauvegarde", "instantane")

    def __init__(self, cle: bytes):
        self._cle = bytearray(cle)
        self._chiffreurs: dict[str, Chiffreur] = {}

    def sous_cle(self, usage: str) -> bytes:
        if not self._cle:
            raise Verrouille(tr("appli verrouillée"))
        return HKDF(algorithm=hashes.SHA256(), length=32, salt=None,
                    info=f"inventaire-{usage}-v1".encode()).derive(bytes(self._cle))

    def chiffreur(self, usage: str = "fichiers") -> Chiffreur:
        if usage not in self._chiffreurs:
            self._chiffreurs[usage] = Chiffreur(self.sous_cle(usage))
        return self._chiffreurs[usage]

    def cle_brute(self) -> bytes:
        return bytes(self._cle)

    def oublier(self) -> None:
        for i in range(len(self._cle)):
            self._cle[i] = 0
        self._cle = bytearray()
        self._chiffreurs.clear()


_coffre: Coffre | None = None


def coffre() -> Coffre | None:
    return _coffre


def activer(c: Coffre | None) -> None:
    global _coffre
    _coffre = c


def verrouiller() -> None:
    """Efface la clé de la mémoire et les fichiers déchiffrés temporaires."""
    global _coffre
    if _coffre is not None:
        _coffre.oublier()
    _coffre = None
    nettoyer_temporaires()


# --- Fichiers ------------------------------------------------------------------------------

def est_chiffre(chemin: Path | str) -> bool:
    try:
        with open(chemin, "rb") as f:
            return f.read(4) == MAGIC
    except OSError:
        return False


def lire_octets(chemin: Path | str) -> bytes:
    """Contenu d'un fichier, déchiffré s'il l'est. Lève Verrouille si la clé n'est pas disponible."""
    donnees = Path(chemin).read_bytes()
    if not donnees.startswith(MAGIC):
        return donnees
    if _coffre is None:
        raise Verrouille(tr("appli verrouillée : fichier illisible"))
    try:
        return _coffre.chiffreur("fichiers").dechiffrer(donnees)
    except (InvalidTag, ValueError):
        raise FichierAbime(Path(chemin).name) from None


def ecrire_octets(chemin: Path | str, donnees: bytes) -> None:
    """Écrit un fichier, chiffré si la sécurité est active, de façon atomique (jamais à moitié)."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    contenu = _coffre.chiffreur("fichiers").chiffrer(donnees) if _coffre is not None else donnees
    chemins.ecrire_fichier(chemin, contenu)


def copier(source: Path | str, cible: Path | str) -> None:
    """Copie un fichier dans le dossier de l'appli : déchiffré à la lecture, (re)chiffré à l'écriture."""
    ecrire_octets(cible, lire_octets(source))


# --- Fichiers temporaires déchiffrés (aperçu, « Ouvrir dans Windows ») ---------------------

PREFIXE_TEMPORAIRE = "InventaireDepenses_clair_"


def dossier_temporaire() -> Path:
    """Dossier temporaire de ce processus, dans le profil Windows de l'utilisateur (personne d'autre n'y a accès)."""
    dossier = Path(tempfile.gettempdir()) / f"{PREFIXE_TEMPORAIRE}{os.getpid()}"
    dossier.mkdir(exist_ok=True)
    return dossier


def fichier_clair(chemin: Path | str) -> Path:
    """Chemin lisible par un autre programme : le fichier lui-même s'il n'est pas chiffré, sinon une copie
    déchiffrée dans le dossier temporaire, supprimée au verrouillage et à la fermeture de l'appli."""
    chemin = Path(chemin)
    if not est_chiffre(chemin):
        return chemin
    cible = dossier_temporaire() / chemin.name
    contenu = lire_octets(chemin)
    try:
        cible.write_bytes(contenu)
    except PermissionError:                       # déjà ouvert dans un autre programme, qui le bloque : le même
        if not cible.is_file():
            raise
    return cible


def nettoyer_temporaires(tous_les_processus: bool = False) -> int:
    """Supprime les copies déchiffrées (de ce processus, ou de tous, au démarrage). Renvoie le nombre de dossiers."""
    racine = Path(tempfile.gettempdir())
    motif = f"{PREFIXE_TEMPORAIRE}*" if tous_les_processus else f"{PREFIXE_TEMPORAIRE}{os.getpid()}"
    supprimes = 0
    for dossier in racine.glob(motif):
        shutil.rmtree(dossier, ignore_errors=True)
        supprimes += 1
    return supprimes


# --- Configuration (securite.json) --------------------------------------------------------

def chemin_config(dossier: Path) -> Path:
    return Path(dossier) / NOM_FICHIER


def configure(dossier: Path) -> bool:
    return chemin_config(dossier).is_file()


def lire_config(dossier: Path) -> dict:
    return json.loads(chemin_config(dossier).read_text(encoding="utf-8"))


def ecrire_config(dossier: Path, config: dict) -> None:
    chemin = chemin_config(dossier)
    chemins.ecrire_fichier(chemin, json.dumps(config, indent=1).encode("utf-8"))


def _b64(x: bytes) -> str:
    return base64.b64encode(x).decode("ascii")


def _d64(x: str) -> bytes:
    return base64.b64decode(x)


def _cle_mot_de_passe(mot_de_passe: str, sel: bytes, parametres: dict) -> bytes:
    if parametres.get("kdf", "argon2id") == "argon2id":
        from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
        return Argon2id(salt=sel, length=32, iterations=parametres["iterations"], lanes=parametres["lanes"],
                        memory_cost=parametres["memory_cost"]).derive(mot_de_passe.encode("utf-8"))
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    return Scrypt(salt=sel, length=32, n=2 ** 17, r=8, p=1).derive(mot_de_passe.encode("utf-8"))


def _cle_secours(cle_secours: str, sel: bytes) -> bytes:
    brute = normaliser_cle_secours(cle_secours).encode("ascii")
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=sel, info=b"inventaire-secours-v1").derive(brute)


def _envelopper(cle_enveloppe: bytes, cle_donnees: bytes, nom: str) -> str:
    nonce = os.urandom(12)
    return _b64(nonce + AESGCM(cle_enveloppe).encrypt(nonce, cle_donnees, f"enveloppe-{nom}-v1".encode()))


def _ouvrir_enveloppe(cle_enveloppe: bytes, enveloppe: str, nom: str) -> bytes:
    brut = _d64(enveloppe)
    return AESGCM(cle_enveloppe).decrypt(brut[:12], brut[12:], f"enveloppe-{nom}-v1".encode())


def nouvelle_cle_secours() -> str:
    """26 caractères faciles à recopier, en groupes de 4 (environ 130 bits de hasard)."""
    brute = "".join(secrets.choice(ALPHABET_SECOURS) for _ in range(28))
    return "-".join(brute[i:i + 4] for i in range(0, len(brute), 4))


def normaliser_cle_secours(texte: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (texte or "").upper()).replace("0", "O").replace("1", "I")


def preparer(mot_de_passe: str) -> tuple[dict, bytes, str]:
    """Nouvelle configuration : (config à écrire, clé de données, clé de secours à montrer). N'écrit rien."""
    cle_donnees = os.urandom(32)
    secours = nouvelle_cle_secours()
    sel_mdp, sel_secours = os.urandom(16), os.urandom(16)
    parametres = {"kdf": "argon2id", **ARGON2}
    config = {
        "version": 1, "chiffrement": "AES-256-GCM", "parametres": parametres,
        "sel_mot_de_passe": _b64(sel_mdp),
        "cle_par_mot_de_passe": _envelopper(_cle_mot_de_passe(mot_de_passe, sel_mdp, parametres), cle_donnees, "mdp"),
        "sel_secours": _b64(sel_secours),
        "cle_par_secours": _envelopper(_cle_secours(secours, sel_secours), cle_donnees, "secours"),
        "echecs": 0, "dernier_echec": 0,
    }
    return config, cle_donnees, secours


def attente_restante(config: dict, maintenant: float | None = None) -> int:
    """Secondes à attendre avant un nouvel essai (délai croissant après 3 erreurs)."""
    echecs = int(config.get("echecs", 0))
    if echecs < 3:
        return 0
    delai = min(300, 2 ** (echecs - 2))
    ecoule = (maintenant or time.time()) - config.get("dernier_echec", 0)
    return max(0, int(delai - ecoule)) if ecoule >= 0 else 0      # horloge du PC reculée : pas d'attente sans fin


def _noter_echecs(dossier: Path, config: dict, nombre: int) -> None:
    config["echecs"], config["dernier_echec"] = nombre, time.time() if nombre else 0
    try:
        ecrire_config(dossier, config)
    except OSError:
        pass                                      # disque plein : le bon mot de passe doit ouvrir quand même


def deverrouiller(dossier: Path, mot_de_passe: str) -> Coffre:
    """Clé de données à partir du mot de passe. Lève TropDEssais ou MotDePasseIncorrect."""
    config = lire_config(dossier)
    attente = attente_restante(config)
    if attente:
        raise TropDEssais(attente)
    try:
        cle = _ouvrir_enveloppe(_cle_mot_de_passe(mot_de_passe, _d64(config["sel_mot_de_passe"]), config["parametres"]),
                                config["cle_par_mot_de_passe"], "mdp")
    except InvalidTag:
        _noter_echecs(dossier, config, int(config.get("echecs", 0)) + 1)
        raise MotDePasseIncorrect(attente_restante(config)) from None
    if config.get("echecs"):
        _noter_echecs(dossier, config, 0)
    return Coffre(cle)


def deverrouiller_secours(dossier: Path, cle_secours: str) -> Coffre:
    config = lire_config(dossier)
    attente = attente_restante(config)
    if attente:
        raise TropDEssais(attente)
    try:
        cle = _ouvrir_enveloppe(_cle_secours(cle_secours, _d64(config["sel_secours"])), config["cle_par_secours"],
                                "secours")
    except (InvalidTag, ValueError):
        _noter_echecs(dossier, config, int(config.get("echecs", 0)) + 1)
        raise MotDePasseIncorrect(attente_restante(config)) from None
    return Coffre(cle)


def changer_mot_de_passe(dossier: Path, coffre_: Coffre, nouveau: str) -> None:
    """Nouveau mot de passe (l'ancien a été vérifié avant) : seule l'enveloppe change, pas les données."""
    config = lire_config(dossier)
    sel = os.urandom(16)
    config["sel_mot_de_passe"] = _b64(sel)
    config["cle_par_mot_de_passe"] = _envelopper(_cle_mot_de_passe(nouveau, sel, config["parametres"]),
                                                 coffre_.cle_brute(), "mdp")
    config["echecs"], config["dernier_echec"] = 0, 0
    ecrire_config(dossier, config)


def changer_cle_secours(dossier: Path, coffre_: Coffre) -> str:
    """Nouvelle clé de secours (l'ancienne ne marche plus). Renvoie la clé à noter."""
    config = lire_config(dossier)
    secours, sel = nouvelle_cle_secours(), os.urandom(16)
    config["sel_secours"] = _b64(sel)
    config["cle_par_secours"] = _envelopper(_cle_secours(secours, sel), coffre_.cle_brute(), "secours")
    ecrire_config(dossier, config)
    return secours


def ouvrir_avec(config: dict, secret: str) -> Coffre:
    """Clé de données d'une configuration (par exemple celle d'une sauvegarde) avec un mot de passe OU une clé de
    secours. Lève MotDePasseIncorrect."""
    try:
        return Coffre(_ouvrir_enveloppe(_cle_mot_de_passe(secret, _d64(config["sel_mot_de_passe"]), config["parametres"]),
                                        config["cle_par_mot_de_passe"], "mdp"))
    except InvalidTag:
        pass
    try:
        return Coffre(_ouvrir_enveloppe(_cle_secours(secret, _d64(config["sel_secours"])), config["cle_par_secours"],
                                        "secours"))
    except (InvalidTag, ValueError):
        raise MotDePasseIncorrect() from None


def solidite(mot_de_passe: str) -> tuple[int, str]:
    """(0 à 4, conseil) : indicateur simple, sans jargon."""
    m = mot_de_passe or ""
    if len(m) < LONGUEUR_MINIMUM:
        return 0, tr("Trop court : au moins {0} caractères.", LONGUEUR_MINIMUM)
    familles = sum(bool(re.search(p, m)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    score = 1 + (len(m) >= 14) + (len(m) >= 20) + (familles >= 3)
    if len(set(m)) <= 3 or m.lower() in ("motdepasse", "azertyuiop", "1234567890", "password12"):
        score = 1
    conseils = {1: tr("Faible : allongez-le, ou ajoutez des chiffres et des symboles."),
                2: tr("Correct. Une phrase de plusieurs mots est encore mieux."),
                3: tr("Bon."), 4: tr("Très bon.")}
    return min(4, score), conseils[min(4, score)]


# --- Base chiffrée --------------------------------------------------------------------------

def chiffrer_base(cx: sqlite3.Connection, c: Coffre) -> bytes:
    return c.chiffreur("base").chiffrer(cx.serialize(), b"base-v1")


def dechiffrer_base(donnees: bytes, c: Coffre) -> bytes:
    return c.chiffreur("base").dechiffrer(donnees, b"base-v1")
