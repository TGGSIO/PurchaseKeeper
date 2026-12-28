"""Arabe, persan et ourdou : l'appli se lit de droite à gauche.

Qt retourne lui-même les mises en page. Ce fichier retourne le reste : les marges, et ce que l'appli dessine à la main.
Dans une autre langue, rien ne change.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QApplication, QLayout, QWidget

from ..langues import de_droite_a_gauche, se_lit_a_l_envers

_GAUCHE, _DROITE, _FIXE = Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignRight, Qt.AlignmentFlag.AlignAbsolute


def installer(appli: QApplication) -> None:
    """Au lancement, avant de fabriquer la fenêtre."""
    if not de_droite_a_gauche():
        return
    appli.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    for classe in (QLayout, QWidget):
        _retourner_marges(classe)


def _retourner_marges(classe) -> None:
    """Qt ne retourne pas les marges : celle de gauche devient celle de droite."""
    origine = classe.setContentsMargins
    if getattr(origine, "retournee", False):
        return

    def poser(self, *marges):
        if len(marges) == 4:
            marges = (marges[2], marges[1], marges[0], marges[3])
        origine(self, *marges)
    poser.retournee = True
    classe.setContentsMargins = poser


def numero(champ):
    """Champ qui contient un numéro : « 2026-1234 » se lirait « 1234-2026 » de droite à gauche."""
    if de_droite_a_gauche():
        champ.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        champ.setAlignment(_DROITE | _FIXE | Qt.AlignmentFlag.AlignVCenter)
    return champ


def miroir(p: QPainter, r) -> None:
    """À appeler avant de dessiner dans `r` : tout ce qui suit est dessiné en miroir. Les textes et les icônes, eux,
    restent à l'endroit (voir « ecrire » et « dessiner_icone »)."""
    if de_droite_a_gauche():
        r = QRectF(r)
        p.translate(r.left() + r.right(), 0)
        p.scale(-1, 1)


def en_miroir(p: QPainter) -> bool:
    return p.worldTransform().determinant() < 0


def redresser(p: QPainter, r: QRectF) -> None:
    """Dans un dessin en miroir : remet `r` à l'endroit, à la même place. Entre save() et restore()."""
    if en_miroir(p):
        p.translate(r.left() + r.right(), 0)
        p.scale(-1, 1)


def cote(p: QPainter, alignement, texte: str):
    """Le côté où écrire un texte, et le sens de lecture de ce texte (un nom d'article reste de gauche à droite)."""
    if not de_droite_a_gauche():
        return alignement
    p.setLayoutDirection(Qt.LayoutDirection.RightToLeft if se_lit_a_l_envers(texte) else Qt.LayoutDirection.LeftToRight)
    return retourne(alignement) | _FIXE if en_miroir(p) else alignement


def retourne(alignement):
    """Gauche devient droite, et l'inverse."""
    if alignement & _GAUCHE:
        return alignement & ~_GAUCHE | _DROITE
    return alignement & ~_DROITE | _GAUCHE if alignement & _DROITE else alignement
