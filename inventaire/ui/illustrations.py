"""Images des écrans sans contenu et du verrouillage (ressources/illustrations) : un carré bleu arrondi, un objet blanc."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QWidget

from .. import chemins
from .composants import colonne, etiquette, rangee
from .controles import peintre

TAILLE = 148


@lru_cache(maxsize=32)
def image(nom: str) -> QPixmap:
    return QPixmap(str(chemins.ressource(f"ressources/illustrations/{nom}.png")))


class Illustration(QWidget):
    """Une image, purement décorative."""

    def __init__(self, nom: str, taille: int = TAILLE):
        super().__init__()
        self.nom, self.taille = nom, taille
        self.setFixedSize(taille, taille)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def definir(self, nom: str) -> None:
        self.nom = nom
        self.update()

    def changeEvent(self, evenement):                   # noqa: N802
        if evenement.type() in (QEvent.Type.StyleChange, QEvent.Type.PaletteChange):
            self.update()
        super().changeEvent(evenement)

    def paintEvent(self, _):                            # noqa: N802
        dessin = image(self.nom)
        if dessin.isNull():
            return
        ratio = self.devicePixelRatioF()
        reduit = dessin.scaled(QSize(round(self.taille * ratio), round(self.taille * ratio)),
                               Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        reduit.setDevicePixelRatio(ratio)
        p = peintre(self)
        p.drawPixmap(0, 0, reduit)
        p.end()


class EcranVide(QWidget):
    """Écran sans contenu : une image, un titre court, une phrase, et le bouton utile s'il y en a un."""

    def __init__(self, nom: str, titre: str, phrase: str = "", *boutons: QWidget, taille: int = TAILLE):
        super().__init__()
        self.illustration = Illustration(nom, taille)
        self.titre = etiquette(titre, "titre2")
        self.phrase = etiquette(phrase, "discret", retour_ligne=True)
        self.phrase.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.phrase.setFixedWidth(380)
        lignes = [rangee(None, self.illustration, None), 6, rangee(None, self.titre, None),
                  rangee(None, self.phrase, None)]
        if boutons:
            lignes += [6, rangee(None, *boutons, None)]
        self.setLayout(colonne(*lignes, espace=6))
        self.layout().setContentsMargins(0, 44, 0, 24)

    def definir(self, nom: str, titre: str, phrase: str = "") -> None:
        self.illustration.definir(nom)
        self.titre.setText(titre)
        self.phrase.setText(phrase)
