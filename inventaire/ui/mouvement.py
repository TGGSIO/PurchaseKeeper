"""Animations de l'appli : courtes, jamais bloquantes, coupées si Windows est réglé pour les réduire.

L'état final est toujours posé tout de suite dans la logique ; une animation ne fait que le montrer. `tout_arreter`
(verrouillage) termine tout et détruit les images de transition, qui peuvent montrer des données.
"""

from __future__ import annotations

import sys

import shiboken6
from PySide6.QtCore import QEasingCurve, QObject, QPointF, Qt, QVariantAnimation
from PySide6.QtGui import QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

SURVOL, PAGE, OUVRIR, FERMER, THEME = 200, 220, 400, 200, 300        # millisecondes


def _courbe(x1: float, y1: float, x2: float, y2: float) -> QEasingCurve:
    courbe = QEasingCurve(QEasingCurve.Type.BezierSpline)
    courbe.addCubicBezierSegment(QPointF(x1, y1), QPointF(x2, y2), QPointF(1, 1))
    return courbe


SORTIE = _courbe(0.32, 0.72, 0, 1)               # ce qui arrive : part vite, se pose doucement
FORME = _courbe(0.77, 0, 0.175, 1)               # ce qui change de forme ou de couleur
LINEAIRE = QEasingCurve(QEasingCurve.Type.Linear)

force: bool | None = None                        # essais : True ou False pour imposer un choix
_en_cours: dict[QVariantAnimation, object] = {}  # animation -> ce qu'il faut faire à la fin


def _sans_ecran() -> bool:
    return QGuiApplication.platformName() == "offscreen"


def _windows_anime() -> bool:
    """Réglage Windows « Effets d'animation » (Paramètres > Accessibilité > Effets visuels)."""
    if sys.platform != "win32":
        return True
    import ctypes
    reponse = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(reponse), 0)    # SPI_GETCLIENTAREAANIMATION
    return bool(reponse.value)


def actif() -> bool:
    return force if force is not None else not _sans_ecran() and _windows_anime()


def etape(k: float, debut: float, duree: float, courbe: QEasingCurve = SORTIE) -> float:
    """Avancement (0 à 1) d'une partie d'une animation plus longue : sert à décaler plusieurs éléments."""
    return courbe.valueForProgress(min(max((k - debut) / duree, 0.0), 1.0))


def animer(proprio: QObject, ms: int, pas, fini=None, courbe: QEasingCurve = SORTIE) -> QVariantAnimation | None:
    """Appelle `pas(k)` avec k de 0 à 1, puis `fini()`. Animations coupées : va droit à l'état final."""
    if not actif() or ms <= 0:
        pas(1.0)
        if fini:
            fini()
        return None
    animation = QVariantAnimation(proprio)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setDuration(ms)
    animation.setEasingCurve(courbe)
    animation.valueChanged.connect(pas)
    _en_cours[animation] = fini
    animation.finished.connect(lambda: _terminer(animation))
    animation.destroyed.connect(lambda *_: _en_cours.pop(animation, None))
    animation.start()
    return animation


def _terminer(animation: QVariantAnimation) -> None:
    fini = _en_cours.pop(animation, None)
    if shiboken6.isValid(animation):
        animation.deleteLater()
    if fini:
        fini()


def arreter(animation: QVariantAnimation | None) -> None:
    """Abandonne une animation remplacée par une autre (son état de fin n'est pas appliqué)."""
    if animation is not None and _en_cours.pop(animation, animation) is not animation and shiboken6.isValid(animation):
        animation.stop()
        animation.deleteLater()


def tout_arreter() -> None:
    """Termine tout de suite les animations en cours et détruit leurs images."""
    for animation in list(_en_cours):
        if not shiboken6.isValid(animation):
            _en_cours.pop(animation, None)
            continue
        animation.stop()
        animation.setCurrentTime(animation.duration())
        _terminer(animation)


def en_cours() -> int:
    return sum(1 for a in _en_cours if shiboken6.isValid(a))


class Image(QWidget):
    """Image de transition posée par-dessus un widget. Elle laisse passer la souris : ce qui est dessous marche."""

    def __init__(self, parent: QWidget, dessin):
        super().__init__(parent)
        self._dessin, self._k = dessin, 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setGeometry(parent.rect())
        self.show()
        self.raise_()

    def avancer(self, k: float) -> None:
        self._k = k
        self.update()

    def paintEvent(self, _):                            # noqa: N802
        if self._dessin is None:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self._dessin(p, self._k)
        p.end()

    def finir(self) -> None:
        self._dessin = None                             # l'image, qui peut montrer des données, est libérée
        self.hide()
        self.deleteLater()


def transition(parent: QWidget, ms: int, dessin, courbe: QEasingCurve = SORTIE) -> None:
    """`dessin(peintre, k)` par-dessus `parent` pendant `ms`, puis plus rien."""
    if not actif():
        return
    image = Image(parent, dessin)
    animer(image, ms, image.avancer, image.finir, courbe)


def fondu(parent: QWidget, avant: QPixmap | None, ms: int) -> None:
    """L'ancien aspect de `parent` s'efface et laisse voir le nouveau, déjà en place."""
    if avant is None or avant.isNull():
        return

    def dessin(p: QPainter, k: float) -> None:
        p.setOpacity(1 - k)
        p.drawPixmap(0, 0, avant)
    transition(parent, ms, dessin, FORME if ms >= THEME else SORTIE)


def photo(widget: QWidget) -> QPixmap | None:
    """Aspect actuel d'un widget, seulement si une animation peut s'en servir."""
    if not actif() or not widget.isVisible():
        return None
    tout_arreter()
    return widget.grab()
