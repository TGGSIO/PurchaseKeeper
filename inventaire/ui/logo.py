"""Logo de l'appli : une étiquette cochée (objet suivi, en règle). Dessiné au trait, donc net à toutes les tailles."""

from __future__ import annotations

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap

BLEU, BLANC = "#0071e3", "#ffffff"
TAILLES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def dessiner(taille: int, fond: bool = True) -> QPixmap:
    """`fond` : le carré arrondi bleu de l'icône ; sans lui, l'étiquette seule.
    Aux petites tailles (24 pixels et moins), le dessin est simplifié : droit, sans œillet ni ficelle."""
    image = QPixmap(taille, taille)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(taille / 256, taille / 256)
    petit = taille <= 24
    if fond:
        marge = 0 if petit else 8
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(BLEU))
        p.drawRoundedRect(QRectF(marge, marge, 256 - 2 * marge, 256 - 2 * marge), 56, 56)
    p.translate(128, 128)
    if not petit:
        p.rotate(-10)
    if petit or not fond:
        p.scale(1.14, 1.14)
    gauche, haut, droite, bas, coin, rayon = -62, -72, 62, 86, 46, 16
    forme = QPainterPath(QPointF(gauche + coin, haut))
    forme.lineTo(droite - rayon, haut)
    forme.quadTo(droite, haut, droite, haut + rayon)
    forme.lineTo(droite, bas - rayon)
    forme.quadTo(droite, bas, droite - rayon, bas)
    forme.lineTo(gauche + rayon, bas)
    forme.quadTo(gauche, bas, gauche, bas - rayon)
    forme.lineTo(gauche, haut + coin)
    forme.closeSubpath()
    oeillet = QPointF(gauche + 41, haut + 41)
    if not petit:
        trou = QPainterPath()
        trou.addEllipse(oeillet, 11, 11)
        forme = forme.subtracted(trou)
    trait = (Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(QPen(QColor(BLANC), 6, *trait))
    p.setBrush(QColor(BLANC))
    p.drawPath(forme)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if taille >= 48:
        ficelle = QPainterPath(oeillet)
        ficelle.cubicTo(oeillet + QPointF(-14, -26), oeillet + QPointF(-2, -46), oeillet + QPointF(26, -58))
        p.setPen(QPen(QColor(BLANC), 8, *trait))
        p.drawPath(ficelle)
    coche = QPainterPath(QPointF(-28, 26))
    coche.lineTo(-6, 48)
    coche.lineTo(34, 0)
    p.setPen(QPen(QColor(BLEU), 26 if petit else 19, *trait))
    p.drawPath(coche)
    p.end()
    return image


def ecrire_ico(chemin: Path) -> None:
    """Icône Windows contenant toutes les tailles, chacune dessinée pour elle-même."""
    images = []
    for taille in TAILLES:
        tampon = QBuffer()
        tampon.open(QIODevice.OpenModeFlag.WriteOnly)
        dessiner(taille).save(tampon, "PNG")
        images.append(bytes(tampon.data()))
    position = 6 + 16 * len(images)
    entete = struct.pack("<HHH", 0, 1, len(images))
    for taille, donnees in zip(TAILLES, images):
        entete += struct.pack("<BBBBHHII", taille % 256, taille % 256, 0, 0, 1, 32, len(donnees), position)
        position += len(donnees)
    Path(chemin).write_bytes(entete + b"".join(images))


def ecrire_icns(chemin: Path) -> None:
    """Icône Mac : le même dessin, avec la marge que macOS laisse autour de ses icônes."""
    morceaux = b""
    for code, taille in ((b"ic11", 32), (b"ic12", 64), (b"ic07", 128), (b"ic13", 256), (b"ic08", 256), (b"ic14", 512),
                         (b"ic09", 512), (b"ic10", 1024)):
        image = QPixmap(taille, taille)
        image.fill(Qt.GlobalColor.transparent)
        cote = round(taille * 0.86)
        p = QPainter(image)
        p.drawPixmap((taille - cote) // 2, (taille - cote) // 2, dessiner(cote))
        p.end()
        tampon = QBuffer()
        tampon.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(tampon, "PNG")
        donnees = bytes(tampon.data())
        morceaux += code + struct.pack(">I", len(donnees) + 8) + donnees
    Path(chemin).write_bytes(b"icns" + struct.pack(">I", len(morceaux) + 8) + morceaux)
