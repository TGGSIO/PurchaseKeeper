"""Interface plus grande quand la fenêtre est grande : tout grossit ensemble (textes, icônes, espaces), en restant net.

Qt sait déjà le faire pour les écrans réglés à 125 ou 150 % dans Windows. On se sert du même mécanisme, avec un
coefficient calculé d'après la taille de la fenêtre. La fonction de Qt n'existe pas dans PySide6 : elle est appelée
directement dans Qt6Gui.dll. Si elle est introuvable (autre version de Qt), l'appli garde simplement sa taille normale."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

from PySide6.QtGui import QGuiApplication, QWindow

LARGEUR, HAUTEUR = 1400, 860        # à partir de cette taille de fenêtre, l'interface grossit
MAXIMUM = 2.0
PAS = 0.05

_fonctions: tuple | None = None
en_cours = 1.0


def pour_taille(largeur: float, hauteur: float) -> float:
    """Agrandissement pour une fenêtre de cette taille (en pixels, réglage de Windows déjà compté)."""
    k = min(largeur / LARGEUR, hauteur / HAUTEUR, MAXIMUM)
    return max(1.0, round(int(k / PAS + 1e-6) * PAS, 2))


def _charger() -> tuple:
    global _fonctions
    if _fonctions is None:
        _fonctions = ()
        if sys.platform == "win32" and QGuiApplication.platformName() == "windows":
            try:
                noyau = ctypes.WinDLL("kernel32")
                noyau.GetModuleHandleW.argtypes, noyau.GetModuleHandleW.restype = [wintypes.LPCWSTR], wintypes.HMODULE
                poignee = noyau.GetModuleHandleW("Qt6Gui.dll")
                if poignee:
                    qt = ctypes.CDLL("Qt6Gui.dll", handle=poignee)
                    ecran = getattr(qt, "?setScreenFactor@QHighDpiScaling@@SAXPEAVQScreen@@N@Z")
                    ecran.argtypes, ecran.restype = [ctypes.c_void_p, ctypes.c_double], None
                    prevenir = getattr(qt, "??$handleWindowDevicePixelRatioChanged@USynchronousDelivery@"
                                           "QWindowSystemInterface@@@QWindowSystemInterface@@SAXPEAVQWindow@@@Z")
                    prevenir.argtypes, prevenir.restype = [ctypes.c_void_p], None
                    _fonctions = (ecran, prevenir)
            except (OSError, AttributeError):
                pass
    return _fonctions


def disponible() -> bool:
    return bool(_charger())


def appliquer(fenetre: QWindow | None, k: float) -> bool:
    """Change l'agrandissement. Vrai s'il a changé (la fenêtre doit alors recevoir sa taille)."""
    global en_cours
    if fenetre is None or abs(k - en_cours) < 0.001 or not disponible():
        return False
    from shiboken6 import getCppPointer
    ecran_, prevenir = _fonctions
    en_cours = k
    for ecran in QGuiApplication.screens():          # tous : la fenêtre peut passer d'un écran à l'autre
        ecran_(getCppPointer(ecran)[0], k)
    prevenir(getCppPointer(fenetre)[0])
    return True
