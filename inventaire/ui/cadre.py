"""Cadre de la fenêtre dessiné par l'appli : pas de barre de titre, trois boutons fins en haut à droite.

Windows garde tout le reste : déplacer par le haut, agrandir au bord de l'écran, redimensionner par les côtés, ombre,
coins arrondis, choix d'une disposition en passant sur « Agrandir ». Le Mac garde sa barre de titre. Hors de Windows (essais sans écran), seuls les
boutons sont dessinés."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

from PySide6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPen
from PySide6.QtWidgets import QAbstractButton, QAbstractItemView, QLineEdit, QMainWindow, QScrollBar, QWidget

from . import echelle, theme
from .. import mac
from .controles import Flottant, peintre
from ..langues import de_droite_a_gauche, tr

HAUT = 40                     # bande du haut par laquelle on déplace la fenêtre
BORD = 6                      # épaisseur des bords à saisir pour redimensionner


class _BoutonFenetre(QAbstractButton):
    def __init__(self, genre: str, texte: str, parent: QWidget):
        super().__init__(parent)
        self.genre = genre
        self.survol = False                # « Agrandir » : la souris est suivie par Windows, pas par Qt
        self.setAccessibleName(texte)
        self.setToolTip(texte)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(46, 34)

    def enterEvent(self, evenement):                    # noqa: N802
        self.survol = True
        self.update()

    def leaveEvent(self, evenement):                    # noqa: N802
        self.survol = False
        self.update()

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        fermer = self.genre == "fermer"
        if self.survol:
            p.fillRect(self.rect(), QColor("#c42b1c") if fermer else QColor(theme.couleurs["remplissage"]))
        trait = QPen(QColor("#ffffff" if fermer and self.survol else theme.couleurs["texte"]), 1)
        p.setPen(trait)
        p.setBrush(Qt.BrushStyle.NoBrush)
        x, y = 18.0, 12.0                  # dessin de 10 × 10 au milieu
        if fermer:
            p.drawLine(QPointF(x + .5, y + .5), QPointF(x + 9.5, y + 9.5))
            p.drawLine(QPointF(x + 9.5, y + .5), QPointF(x + .5, y + 9.5))
        elif self.genre == "reduire":
            p.drawLine(QPointF(x, y + 5.5), QPointF(x + 10, y + 5.5))
        elif self.window().isMaximized():
            p.drawRoundedRect(QRectF(x + .5, y + 2.5, 7, 7), 1.2, 1.2)
            p.drawPolyline([QPointF(x + 2.8, y + .5), QPointF(x + 8.5, y + .5), QPointF(x + 9.5, y + 1.5),
                            QPointF(x + 9.5, y + 7.2)])
        else:
            p.drawRoundedRect(QRectF(x + .5, y + .5, 9, 9), 1.3, 1.3)
        p.end()


class BoutonsFenetre(QWidget):
    """Réduire, agrandir, fermer."""

    def __init__(self, fenetre: "FenetreSansBarre"):
        super().__init__(fenetre)
        self.reduire = _BoutonFenetre("reduire", tr("Réduire"), self)
        self.agrandir = _BoutonFenetre("agrandir", tr("Agrandir"), self)
        self.fermer = _BoutonFenetre("fermer", tr("Fermer"), self)
        for i, b in enumerate((self.reduire, self.agrandir, self.fermer)):
            b.move(46 * (2 - i if de_droite_a_gauche() else i), 0)
        self.setFixedSize(138, 34)
        self.reduire.clicked.connect(fenetre.showMinimized)
        self.agrandir.clicked.connect(fenetre.basculer_taille)
        self.fermer.clicked.connect(fenetre.close)


class _Marges(ctypes.Structure):
    _fields_ = [("gauche", ctypes.c_int), ("droite", ctypes.c_int), ("haut", ctypes.c_int), ("bas", ctypes.c_int)]


class _MinMax(ctypes.Structure):
    _fields_ = [(nom, wintypes.POINT) for nom in ("reserve", "taille", "place", "minimum", "maximum")]


class FenetreSansBarre(QMainWindow):
    """Fenêtre principale sans barre de titre."""

    def __init__(self):
        super().__init__()
        self.maison = sys.platform == "win32" and QGuiApplication.platformName() == "windows"
        self._poignee_native = 0
        if self.maison:
            self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
                                | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)
        self.boutons_fenetre = BoutonsFenetre(self)
        self.boutons_fenetre.setVisible(not mac.ICI)               # sur Mac : la barre et les boutons du système

    def basculer_taille(self) -> None:
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def boutons_devant(self) -> None:
        self.boutons_fenetre.move(0 if de_droite_a_gauche() else self.width() - self.boutons_fenetre.width(), 0)
        self.boutons_fenetre.raise_()
        if Flottant.en_cours is not None:
            Flottant.en_cours.raise_()

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        if Flottant.en_cours is not None:
            Flottant.en_cours.fermer()
        self.boutons_devant()

    def changeEvent(self, evenement):                   # noqa: N802
        super().changeEvent(evenement)
        if evenement.type() == QEvent.Type.WindowStateChange and hasattr(self, "boutons_fenetre"):
            self.boutons_fenetre.agrandir.setToolTip(tr("Niveau inférieur") if self.isMaximized() else tr("Agrandir"))
            self.boutons_fenetre.update()

    def showEvent(self, evenement):                     # noqa: N802
        super().showEvent(evenement)
        self.boutons_devant()
        self._preparer_windows()

    # --- Windows --------------------------------------------------------------------------

    def _preparer_windows(self) -> None:
        """Remet les styles que Windows attend d'une vraie fenêtre (ancrage, ombre, animations)."""
        if not self.maison or self._poignee_native == int(self.winId()):
            return
        self._poignee_native = poignee = int(self.winId())
        user32, dwm = ctypes.windll.user32, ctypes.windll.dwmapi
        style = user32.GetWindowLongW(wintypes.HWND(poignee), -16)
        # titre, bord redimensionnable, menu système, réduire et agrandir
        user32.SetWindowLongW(wintypes.HWND(poignee), -16, style | 0x00C00000 | 0x00040000 | 0x00080000 | 0x00020000
                              | 0x00010000)
        dwm.DwmExtendFrameIntoClientArea(wintypes.HWND(poignee), ctypes.byref(_Marges(0, 0, 1, 0)))
        arrondi = ctypes.c_int(2)
        dwm.DwmSetWindowAttribute(wintypes.HWND(poignee), 33, ctypes.byref(arrondi), 4)
        self.teinter_cadre()
        user32.SetWindowPos(wintypes.HWND(poignee), None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)

    def teinter_cadre(self) -> None:
        """Bord de la fenêtre clair ou sombre, comme l'appli."""
        if self.maison and self._poignee_native:
            sombre = ctypes.c_int(int(theme.sombre()))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(self._poignee_native), 20, ctypes.byref(sombre), 4)

    def _deplacable(self, point: QPoint) -> bool:
        """Vrai dans la bande du haut, sauf sur un bouton, un champ, une liste ou un menu ouvert."""
        if point.y() >= HAUT or Flottant.en_cours is not None:
            return False
        w = self.childAt(point)
        while w is not None and w is not self:
            if isinstance(w, (QAbstractButton, QLineEdit, QAbstractItemView, QScrollBar, Flottant)):
                return False
            w = w.parentWidget()
        return True

    def _zone(self, point: QPoint) -> int:
        """Ce que Windows doit voir à cet endroit : bord (10 à 17), titre (2), « Agrandir » (9) ou contenu (1)."""
        x, y, l, h = point.x(), point.y(), self.width(), self.height()
        if not self.isMaximized():
            haut, bas, gauche, droite = y < BORD, y >= h - BORD, x < BORD, x >= l - BORD
            if haut or bas or gauche or droite:
                return {(True, False, True, False): 13, (True, False, False, True): 14, (False, True, True, False): 16,
                        (False, True, False, True): 17, (True, False, False, False): 12, (False, True, False, False): 15,
                        (False, False, True, False): 10}.get((haut, bas, gauche, droite), 11)
        agrandir = self.boutons_fenetre.agrandir
        if Flottant.en_cours is None and agrandir.rect().contains(agrandir.mapFrom(self, point)):
            return 9
        return 2 if self._deplacable(point) else 1

    def _retrecir_agrandie(self, adresse: int) -> None:
        """Agrandie, une fenêtre dépasse de l'écran de l'épaisseur de ses bords : on les retire."""
        user32 = ctypes.windll.user32
        points = user32.GetDpiForWindow(wintypes.HWND(self._poignee_native)) or 96
        bord = user32.GetSystemMetricsForDpi(92, points)
        cote_x = user32.GetSystemMetricsForDpi(32, points) + bord
        cote_y = user32.GetSystemMetricsForDpi(33, points) + bord
        r = wintypes.RECT.from_address(adresse)
        r.left, r.right = r.left + cote_x, r.right - cote_x
        r.top, r.bottom = r.top + cote_y, r.bottom - cote_y

        class Barre(ctypes.Structure):
            _fields_ = [("taille", wintypes.DWORD), ("hwnd", wintypes.HWND), ("message", wintypes.UINT),
                        ("bord", wintypes.UINT), ("rect", wintypes.RECT), ("lparam", wintypes.LPARAM)]
        barre = Barre()
        barre.taille = ctypes.sizeof(Barre)
        if ctypes.windll.shell32.SHAppBarMessage(4, ctypes.byref(barre)) & 1:      # barre des tâches qui se cache :
            r.bottom -= 2                                                          # laisser de quoi la faire revenir

    def _reglage_windows(self) -> float:
        """Agrandissement choisi dans Windows pour cet écran (1.0 = 100 %)."""
        return (ctypes.windll.user32.GetDpiForWindow(wintypes.HWND(self._poignee_native)) or 96) / 96

    def nativeEvent(self, genre, message):              # noqa: N802
        if self.maison and self._poignee_native and genre == b"windows_generic_MSG":
            m = wintypes.MSG.from_address(int(message))
            if m.hWnd == self._poignee_native:
                reponse = self._message(m)
                if reponse is not None:
                    return True, reponse
        return super().nativeEvent(genre, message)

    def _message(self, m) -> int | None:
        if m.message == 0x0083 and m.wParam:                       # WM_NCCALCSIZE : toute la place pour l'appli
            if ctypes.windll.user32.IsZoomed(wintypes.HWND(m.hWnd)):
                self._retrecir_agrandie(m.lParam)
            return 0
        if m.message == 0x0084:                                    # WM_NCHITTEST
            point = wintypes.POINT(ctypes.c_short(m.lParam & 0xFFFF).value, ctypes.c_short(m.lParam >> 16 & 0xFFFF).value)
            ctypes.windll.user32.ScreenToClient(wintypes.HWND(m.hWnd), ctypes.byref(point))
            ratio = self.devicePixelRatioF()
            return self._zone(QPoint(int(point.x / ratio), int(point.y / ratio)))
        if m.message == 0x0024:                                    # WM_GETMINMAXINFO : plus petite taille possible,
            infos, k = _MinMax.from_address(m.lParam), self._reglage_windows()     # sans compter l'agrandissement
            infos.minimum.x = round(self.minimumWidth() * k)
            infos.minimum.y = round(self.minimumHeight() * k)
            return 0
        if m.message == 0x0005 and m.wParam in (0, 2):             # WM_SIZE, avant que Qt mette la page en place
            k = self._reglage_windows()
            echelle.appliquer(self.windowHandle(), echelle.pour_taille((m.lParam & 0xFFFF) / k,
                                                                       (m.lParam >> 16 & 0xFFFF) / k))
        agrandir = self.boutons_fenetre.agrandir
        if m.message == 0x00A0 and agrandir.survol != (m.wParam == 9):              # souris sur « Agrandir »
            agrandir.survol = m.wParam == 9
            agrandir.update()
        elif m.message in (0x02A2, 0x0200) and agrandir.survol:                    # elle en est partie
            agrandir.survol = False
            agrandir.update()
        elif m.message in (0x00A1, 0x00A3) and m.wParam == 9:                      # appui : rien avant de relâcher
            return 0
        elif m.message == 0x00A2 and m.wParam == 9:
            self.basculer_taille()
            return 0
        return None
