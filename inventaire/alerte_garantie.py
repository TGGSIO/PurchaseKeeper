"""Alerte avant la fin d'une garantie : une notification Windows à l'ouverture de session, même appli fermée.

À ce moment-là, la base est fermée par le mot de passe. L'appli laisse donc dans config.json les dates de fin des
garanties, et RIEN d'autre (ni nom, ni prix) : la notification dit « une garantie se termine dans 14 jours ».
Windows lance « PurchaseKeeper.exe --alerte », qui prévient s'il le faut puis s'arrête. Éteint par défaut.
"""

from __future__ import annotations

import ctypes
import os
import sys
import time
from datetime import date
from pathlib import Path

from . import chemins, mac
from .langues import tr
from .outils import date_fr, pluriel

CHOIX = (0, 7, 30, 90)                            # jours avant la fin ; 0 = jamais
RAPPEL = 7                                        # et une seconde fois une semaine avant
OPTION = "--alerte"
CLE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOM_VALEUR = "PurchaseKeeper"


_MEMOIRES = ("alertes_faites", "alertes_vues")     # dit par Windows ; dit dans l'appli, avec le nom de l'objet


def _memoire(config: dict, nom: str) -> dict:
    valeur = config.get(nom)
    return dict(valeur) if isinstance(valeur, dict) else {}


def delai() -> int:
    valeur = chemins.lire_config().get("alerte_garantie", 0)
    return valeur if valeur in CHOIX and valeur is not True else 0


def definir_delai(jours: int, fins: list[date]) -> None:
    config = {c: v for c, v in chemins.lire_config().items() if c not in ("alerte_garantie", "garanties_fins", *_MEMOIRES)}
    if jours:
        config |= {"alerte_garantie": jours, "garanties_fins": [f.isoformat() for f in sorted(fins)]}
    chemins.ecrire_config(config)
    lancer_avec_windows(bool(jours))


def noter_fins(fins: list[date]) -> None:
    """Dates à jour après chaque modification des achats (rien n'est écrit si elles n'ont pas changé)."""
    config = chemins.lire_config()
    textes = [f.isoformat() for f in sorted(fins)]
    if delai() and config.get("garanties_fins") != textes:
        memoires = {nom: {f: p for f, p in _memoire(config, nom).items() if f in textes} for nom in _MEMOIRES}
        chemins.ecrire_config({**config, "garanties_fins": textes, **memoires})


def a_prevenir(jour: date | None = None, dans_appli: bool = False) -> list[date]:
    """Dates de fin proches dont on n'a pas encore parlé (une fois au délai choisi, une fois une semaine avant).

    L'appli redit ce que Windows a déjà annoncé : elle seule peut donner le nom, et la notification a pu être ratée."""
    jour, config, seuil = jour or date.today(), chemins.lire_config(), delai()
    faites = _memoire(config, "alertes_vues" if dans_appli else "alertes_faites")
    proches = []
    for texte in config.get("garanties_fins") or []:
        try:
            fin = date.fromisoformat(texte)
        except (TypeError, ValueError):
            continue
        reste = (fin - jour).days
        if 0 <= reste <= seuil:
            deja = faites.get(texte)
            if not isinstance(deja, int) or deja > _palier(reste, seuil):
                proches.append(fin)
    return sorted(proches)


def _palier(reste: int, seuil: int) -> int:
    return RAPPEL if reste <= RAPPEL else seuil


def noter_faites(fins: list[date], jour: date | None = None, dans_appli: bool = False) -> None:
    jour, config, seuil = jour or date.today(), chemins.lire_config(), delai()
    dites = {f.isoformat(): _palier((f - jour).days, seuil) for f in fins}
    noms = _MEMOIRES if dans_appli else _MEMOIRES[:1]
    chemins.ecrire_config({**config, **{nom: _memoire(config, nom) | dites for nom in noms}})


def quand(fin: date, jour: date | None = None) -> str:
    reste = (fin - (jour or date.today())).days
    return tr("aujourd'hui") if reste <= 0 else tr("demain") if reste == 1 else tr("dans {0}", pluriel(reste, "jour"))


def texte(fins: list[date], jour: date | None = None) -> tuple[str, str]:
    if len(fins) == 1:
        titre = tr("Une garantie se termine {0}", quand(fins[0], jour))
        return titre, tr("Le {0}. Ouvrez PurchaseKeeper pour voir laquelle.", date_fr(fins[0]))
    return (tr("{0} garanties se terminent bientôt", len(fins)),
            tr("La première se termine {0}. Ouvrez PurchaseKeeper pour les voir.", quand(fins[0], jour)))


# --- Démarrage avec Windows -------------------------------------------------------------------

def _commande_mac() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, OPTION]
    return [sys.executable, str(Path(__file__).resolve().parent.parent / "main.py"), OPTION]


def commande() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" {OPTION}'
    python = Path(sys.executable).with_name("pythonw.exe")
    return f'"{python}" "{Path(__file__).resolve().parent.parent / "main.py"}" {OPTION}'


def lancer_avec_windows(actif: bool) -> None:
    """Visible et désactivable dans Paramètres de Windows > Applications > Démarrage. Jamais touché par les essais."""
    if os.environ.get(chemins.VAR_DOSSIER_TEST):
        return
    if mac.ICI:
        try:
            mac.lancer_a_l_ouverture(actif, _commande_mac())
        except OSError:
            pass
        return
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE_RUN) as cle:
            if actif:
                winreg.SetValueEx(cle, NOM_VALEUR, 0, winreg.REG_SZ, commande())
            else:
                winreg.DeleteValue(cle, NOM_VALEUR)
    except (ImportError, OSError):
        pass


# --- Notification (« --alerte ») ----------------------------------------------------------------

def notifications_visibles() -> bool:
    """Faux pendant un jeu ou une vidéo en plein écran, ou session verrouillée : Windows efface alors la notification
    aussitôt, sans la garder."""
    etat = ctypes.c_int()
    try:
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(etat)) != 0:
            return True
    except (AttributeError, OSError):
        return True
    return etat.value == 5                        # QUNS_ACCEPTS_NOTIFICATIONS


def executer(duree_ms: int = 300_000, pas_ms: int = 5000, attente_max: int = 12 * 3600) -> int:
    """Prévient s'il le faut, au bon moment, reste assez longtemps pour qu'un clic ouvre l'appli, puis s'arrête."""
    if not a_prevenir():
        return 0
    if mac.ICI:                                   # macOS garde la notification : rien à attendre
        fins = a_prevenir()
        if mac.notifier(*texte(fins)):
            noter_faites(fins)
        return 0
    from PySide6.QtCore import QProcess, QTimer
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication, QSystemTrayIcon
    appli = QApplication.instance() or QApplication(sys.argv[:1])
    appli.setApplicationDisplayName("PurchaseKeeper")
    appli.setQuitOnLastWindowClosed(False)
    image = QIcon(str(chemins.ressource("ressources/icone.ico")))
    icone = QSystemTrayIcon(image)
    icone.setToolTip("PurchaseKeeper")
    debut, calme = time.monotonic(), [0]

    def ouvrir(*_) -> None:
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        arguments = [] if getattr(sys, "frozen", False) else [str(Path(__file__).resolve().parent.parent / "main.py")]
        QProcess.startDetached(sys.executable, arguments)
        appli.quit()

    def attendre() -> None:
        """Trois contrôles bons de suite : barre des tâches prête et pas de plein écran."""
        if time.monotonic() - debut > attente_max:
            appli.quit()                          # rien n'est noté : nouvel essai à la prochaine ouverture de session
            return
        pret = QSystemTrayIcon.isSystemTrayAvailable() and notifications_visibles()
        calme[0] = calme[0] + 1 if pret else 0
        if calme[0] < 3:
            QTimer.singleShot(pas_ms, attendre)
            return
        fins = a_prevenir()                       # l'appli, ouverte entre-temps, a pu déjà prévenir
        if not fins:
            appli.quit()
            return
        icone.show()
        icone.showMessage(*texte(fins), image, 15000)
        QTimer.singleShot(pas_ms, lambda: controler(fins))

    def controler(fins: list[date]) -> None:
        if notifications_visibles():
            noter_faites(fins)
            QTimer.singleShot(duree_ms, appli.quit)
        else:                                     # un jeu a été lancé juste à ce moment : on recommencera après
            icone.hide()
            calme[0] = 0
            QTimer.singleShot(pas_ms, attendre)

    icone.messageClicked.connect(ouvrir)
    icone.activated.connect(ouvrir)
    QTimer.singleShot(0, attendre)
    code = appli.exec()
    icone.hide()
    return code
