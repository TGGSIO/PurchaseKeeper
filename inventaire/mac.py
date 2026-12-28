"""Ce qui change sur Mac : dossiers, notification, reconnaissance des disques, textes. Rien ici ne sert sous Windows."""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
import sys
from pathlib import Path

ICI = sys.platform == "darwin"
VOLUMES = Path("/Volumes")                        # les disques branchés y ont chacun un dossier à leur nom
AGENT = "com.tggsio.purchasekeeper.alerte"


# --- Dossiers et ouverture ----------------------------------------------------------------------

def dossier_applis() -> Path:
    """L'équivalent de %LOCALAPPDATA%."""
    return Path.home() / "Library" / "Application Support"


def application(programme: str | None = None) -> Path | None:
    """« …/PurchaseKeeper.app », quand l'appli est fabriquée (le programme est dans Contents/MacOS)."""
    for dossier in Path(programme or sys.executable).parents:
        if dossier.suffix == ".app":
            return dossier
    return None


def afficher_dans_le_finder(chemin: Path) -> None:
    subprocess.Popen(["open", "-R", str(chemin)])


def relancer(variables: tuple[str, ...] = ()) -> bool:
    """Rouvre l'appli par macOS, pour que la nouvelle fenêtre passe devant. Faux si elle n'est pas fabriquée."""
    appli = application()
    if appli is None:
        return False
    commande = ["open", "-n", str(appli)]
    for nom in variables:                         # « open » ne transmet pas les variables tout seul
        if nom in os.environ:
            commande[2:2] = ["--env", f"{nom}={os.environ[nom]}"]
    subprocess.Popen(commande)
    return True


# --- Alerte de garantie à l'ouverture de session --------------------------------------------------

def fichier_agent() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{AGENT}.plist"


def lancer_a_l_ouverture(actif: bool, commande: list[str]) -> None:
    """Visible et désactivable dans Réglages Système > Général > Ouverture."""
    fichier = fichier_agent()
    if not actif:
        fichier.unlink(missing_ok=True)
        return
    import plistlib
    contenu = plistlib.dumps({"Label": AGENT, "ProgramArguments": commande, "RunAtLoad": True,
                              "ProcessType": "Background"})
    if not fichier.is_file() or fichier.read_bytes() != contenu:
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_bytes(contenu)


def notifier(titre: str, texte: str) -> bool:
    """Par macOS directement : sans fenêtre ni programme qui reste ouvert (sinon, cliquer sur l'appli ne ferait que
    montrer ce programme-là). Le texte est passé à part, jamais mêlé à la commande."""
    return subprocess.run(["osascript", "-e", "on run argv", "-e",
                           "display notification (item 2 of argv) with title (item 1 of argv)", "-e", "end run",
                           titre, texte], capture_output=True, timeout=60).returncode == 0


# --- Disques --------------------------------------------------------------------------------------

def racine(dossier: Path) -> Path:
    """« /Volumes/Nom » pour un disque branché, « / » pour celui du Mac. Lu dans le nom : marche disque débranché."""
    morceaux = Path(dossier).parts
    v = VOLUMES.parts
    return Path(*morceaux[:len(v) + 1]) if morceaux[:len(v)] == v and len(morceaux) > len(v) else Path("/")


def racines() -> list[Path]:
    try:
        return [d for d in sorted(VOLUMES.iterdir()) if os.path.ismount(d)]
    except OSError:
        return []


class _Demande(ctypes.Structure):                 # struct attrlist
    _fields_ = [("nombre", ctypes.c_ushort), ("reserve", ctypes.c_uint16), ("commun", ctypes.c_uint32),
                ("volume", ctypes.c_uint32), ("dossier", ctypes.c_uint32), ("fichier", ctypes.c_uint32),
                ("suite", ctypes.c_uint32)]


class _Reponse(ctypes.Structure):
    _fields_ = [("longueur", ctypes.c_uint32), ("identifiant", ctypes.c_ubyte * 16)]


def identifiant_volume(dossier: Path) -> str | None:
    """Identifiant donné au disque quand il a été formaté, ou None s'il n'est pas branché ou n'en a pas."""
    point = racine(dossier)
    if not os.path.ismount(point):
        return None
    demande, reponse = _Demande(nombre=5, volume=0x80000000 | 0x00040000), _Reponse()      # ATTR_VOL_INFO | UUID
    try:
        rate = ctypes.CDLL(None, use_errno=True).getattrlist(os.fsencode(point), ctypes.byref(demande),
                                                             ctypes.byref(reponse), ctypes.sizeof(reponse), 0)
    except (AttributeError, OSError, TypeError):
        return None
    octets = bytes(reponse.identifiant)
    return octets.hex() if not rate and any(octets) else None


def _numero(infos: dict) -> int | None:
    """Numéro du disque matériel. Un disque APFS est présenté à part : on remonte à celui qui le contient."""
    porteurs = infos.get("APFSPhysicalStores") or []
    nom = porteurs[0].get("APFSPhysicalStore", "") if porteurs else infos.get("ParentWholeDisk", "")
    trouve = re.match(r"disk(\d+)", str(nom))
    return int(trouve[1]) if trouve else None


def disque_physique(dossier: Path) -> int | None:
    """Deux partitions d'un même disque ont le même numéro."""
    import plistlib
    try:
        sortie = subprocess.run(["diskutil", "info", "-plist", str(racine(dossier))], capture_output=True, timeout=20)
        return _numero(plistlib.loads(sortie.stdout))
    except Exception:  # noqa: BLE001 - commande absente, trop lente, ou réponse inattendue : on ne sait pas
        return None


# --- Textes ----------------------------------------------------------------------------------------

_PRECIS = {                                       # phrases qui parlent de Windows : (fr, en, es, de, it) ; ailleurs, « MAC »
    "Notification au démarrage de Windows, même appli fermée. Le nom de l'objet n'y figure pas.": (
        "Notification à l'ouverture de votre session, même appli fermée. Le nom de l'objet n'y figure pas.",
        "Notification when you log in, even if the app is closed. It does not show the name of the object.",
        "Notificación al iniciar sesión, incluso con la aplicación cerrada. No muestra el nombre del objeto.",
        "Benachrichtigung bei der Anmeldung, auch wenn die App geschlossen ist. Der Name des Gegenstands steht nicht darin.",
        "Notifica all'accesso, anche con l'app chiusa. Non mostra il nome dell'oggetto."),
    "Automatique (suit Windows)": (
        "Automatique (suit le Mac)", "Automatic (like the Mac)", "Automático (como el Mac)", "Automatisch (wie der Mac)",
        "Automatico (come il Mac)"),
    "Ouvrir dans Windows": (
        "Ouvrir dans une autre appli", "Open in another app", "Abrir en otra aplicación", "In anderer App öffnen",
        "Apri in un'altra app"),
    "Aperçu impossible pour ce type de fichier.\nUtilisez « Ouvrir dans Windows ».": (
        "Aperçu impossible pour ce type de fichier.\nUtilisez « Ouvrir dans une autre appli ».",
        "This type of file cannot be previewed.\nUse “Open in another app”.",
        "No hay vista previa para este tipo de archivo.\nUsa «Abrir en otra aplicación».",
        "Keine Vorschau für diesen Dateityp möglich.\nVerwenden Sie „In anderer App öffnen“.",
        "Anteprima non disponibile per questo tipo di file.\nUsa «Apri in un'altra app»."),
    "Le CSV sera rangé dans un fichier ZIP protégé (chiffrement AES-256) : il s'ouvre avec 7-Zip, WinRAR ou l'Explorateur "
    "de Windows 11 récent, qui demandent le mot de passe.": (
        "Le CSV sera rangé dans un fichier ZIP protégé (chiffrement AES-256) : il s'ouvre avec Keka ou The Unarchiver, "
        "qui demandent le mot de passe.",
        "The CSV will be put in a protected ZIP file (AES-256 encryption): it opens with Keka or The Unarchiver, which "
        "ask for the password.",
        "El CSV se guardará en un archivo ZIP protegido (cifrado AES-256): se abre con Keka o The Unarchiver, que piden "
        "la contraseña.",
        "Die CSV-Datei kommt in eine geschützte ZIP-Datei (AES-256): Sie lässt sich mit Keka oder The Unarchiver öffnen, "
        "die nach dem Passwort fragen.",
        "Il CSV verrà messo in un file ZIP protetto (cifratura AES-256): si apre con Keka o The Unarchiver, che chiedono "
        "la password."),
    "Téléchargez-la sur sa page, puis remplacez l'ancien fichier.": (
        "Téléchargez-la sur sa page, puis glissez-la dans Applications à la place de l'ancienne.",
        "Download it from its page, then drag it into Applications to replace the old one.",
        "Descárgala desde su página y arrástrala a Aplicaciones para reemplazar la anterior.",
        "Laden Sie sie von ihrer Seite herunter und ziehen Sie sie in „Programme“, um die alte zu ersetzen.",
        "Scaricala dalla sua pagina, poi trascinala in Applicazioni al posto di quella vecchia."),
}
_TOUCHE = re.compile(r"\b(?:Ctrl|Strg)(?= ?\+)")


def adapter(textes: dict[str, str], cles, langue: str, precis=None) -> dict[str, str]:
    """Les textes de l'appli pour un Mac : « Cmd » au lieu de « Ctrl », « Mac » au lieu de « PC ».
    `cles` : tous les textes français de l'appli (`textes` est vide quand la langue est le français).
    `precis` : les phrases de _PRECIS dans une langue qui n'est pas ici, prises dans son fichier."""
    if precis is None:
        rang = ("fr", "en", "es", "de", "it").index(langue)
        precis = [phrases[rang] for phrases in _PRECIS.values()]
    phrases = dict(zip(_PRECIS, precis, strict=True))
    adaptes = dict(textes)
    for cle in cles:
        avant = textes.get(cle, cle)
        apres = phrases[cle] if cle in phrases else re.sub(r"\bPC\b", "Mac", _TOUCHE.sub("Cmd", avant))
        if apres != avant:
            adaptes[cle] = apres
    return adaptes
