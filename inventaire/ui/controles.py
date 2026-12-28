"""Commandes communes du style « MediaGrabber » : icônes au trait, boutons, interrupteurs, choix à segments, menus
flous affichés DANS la fenêtre, cartes, groupes de réglages, blocs repliables. Rien ici ne connaît les données."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import shiboken6
from PySide6.QtCore import QByteArray, QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QLabel, QLayout, QLineEdit,
                               QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from . import envers, mouvement, theme
from .envers import miroir, redresser
from .. import langues
from ..langues import origine, tr

LARGEUR_PAGE = 700                       # contenu d'une page, au plus

# --- Icônes : dessins de 20 × 20, trait fin, toutes de la même famille ---------------------------

TRACES = {
    "accueil": '<path d="M3.2 9.2L10 3.4l6.8 5.8M5 7.9v7.3c0 .7.5 1.2 1.2 1.2h7.6c.7 0 1.2-.5 1.2-1.2V7.9M8.3 16.4v-4.2'
               'h3.4v4.2"/>',
    "achats": '<path d="M4.3 6.6h11.4l.8 9.1c.1.8-.5 1.4-1.3 1.4H4.8c-.8 0-1.4-.6-1.3-1.4z"/><path d="M7.2 8.8V5.7a2.8 '
              '2.8 0 0 1 5.6 0v3.1"/>',
    "factures": '<path d="M5.6 2.8h5.6l4 4v8.8c0 .9-.7 1.6-1.6 1.6h-8c-.9 0-1.6-.7-1.6-1.6V4.4c0-.9.7-1.6 1.6-1.6z"/>'
                '<path d="M11 3v4h4M7 10.6h6M7 13.4h4"/>',
    "garanties": '<path d="M10 2.6l6.2 2.2v4.6c0 3.8-2.5 6.6-6.2 8-3.7-1.4-6.2-4.2-6.2-8V4.8z"/><path d="M7.3 9.9l2 2 '
                 '3.5-3.9"/>',
    "depenses": '<path d="M4 16.2v-5.6M8 16.2V7.2M12 16.2v-3.8M16 16.2V4"/>',
    "parametres": '<path d="M3 6.2h7.6M15.4 6.2H17M3 13.8h1.6M9.4 13.8H17"/><circle cx="13" cy="6.2" r="2.3"/>'
                  '<circle cx="7" cy="13.8" r="2.3"/>',
    "lune": '<path d="M16.6 12.2A7 7 0 0 1 7.8 3.4a7 7 0 1 0 8.8 8.8z"/>',
    "soleil": '<circle cx="10" cy="10" r="3.4"/><path d="M10 2.2v1.6M10 16.2v1.6M2.2 10h1.6M16.2 10h1.6M4.5 4.5l1.1 1.1'
              'M14.4 14.4l1.1 1.1M4.5 15.5l1.1-1.1M14.4 5.6l1.1-1.1"/>',
    "cadenas": '<rect x="4.4" y="8.8" width="11.2" height="8.2" rx="2"/><path d="M6.9 8.8V6.3a3.1 3.1 0 0 1 6.2 0v2.5"/>',
    "loupe": '<circle cx="8.8" cy="8.8" r="5.3"/><path d="M12.8 12.8l3.8 3.8"/>',
    "plus": '<path d="M10 4v12M4 10h12"/>',
    "croix": '<path d="M5.4 5.4l9.2 9.2M14.6 5.4l-9.2 9.2"/>',
    "points": '<path d="M5 10h.01M10 10h.01M15 10h.01" stroke-width="2.4"/>',
    "coche": '<path d="M4 10.6l4.2 4.2L16 6"/>',
    "okc": '<circle cx="10" cy="10" r="7.6"/><path d="M6.7 10.3l2.3 2.3 4.4-4.9"/>',
    "attention": '<circle cx="10" cy="10" r="7.6"/><path d="M10 6v4.8M10 13.6v.1"/>',
    "droite": '<path d="M7.6 4.4L13.2 10l-5.6 5.6"/>',
    "gauche": '<path d="M12.4 4.4L6.8 10l5.6 5.6"/>',
    "choix": '<path d="M6.6 7.6L10 4.2l3.4 3.4M6.6 12.4l3.4 3.4 3.4-3.4"/>',
    "calendrier": '<rect x="3.4" y="4.4" width="13.2" height="12.2" rx="2"/><path d="M3.4 8.2h13.2M7 2.8v3M13 2.8v3"/>',
    "dossier": '<path d="M2.8 6c0-.8.6-1.4 1.4-1.4h3.6l1.7 1.9h6.3c.8 0 1.4.6 1.4 1.4v6.6c0 .8-.6 1.4-1.4 1.4H4.2c-.8 '
               '0-1.4-.6-1.4-1.4z"/>',
    "disque": '<rect x="3" y="4.6" width="14" height="10.8" rx="2"/><path d="M3 11.4h14M13.6 13.4h.6"/>',
    "photo": '<rect x="2.8" y="4" width="14.4" height="12" rx="2"/><circle cx="7.2" cy="8.2" r="1.4"/>'
             '<path d="M3.2 14l4-3.4 2.8 2.2 3-3 4 3.8"/>',
    "depot": '<path d="M10 3.2v8.6M6.6 8.6L10 12l3.4-3.4M3.6 13v1.8c0 1 .8 1.800 1.800 1.800h9.200c1 0 1.800-.8 1.800'
             '-1.800V13"/>',
    "moins": '<path d="M4 10h12"/>',
    "tri": '<path d="M6.200 4v12M6.200 16l-2.700-2.700M6.200 16l2.700-2.700M13.800 16V4M13.800 4l-2.700 2.700M13.800 4l2.700 '
           '2.700"/>',
    # Catégories d'achats
    "ordinateur": '<rect x="4" y="4.2" width="12" height="8.6" rx="1.5"/><path d="M2.4 15.600h15.200"/>',
    "cable": '<path d="M7 3v3.2M13 3v3.2M5.4 6.2h9.2v2.6a4.6 4.6 0 0 1-9.2 0zM10 13.4v3.800"/>',
    "casque": '<path d="M3.6 12.6V10a6.4 6.4 0 0 1 12.8 0v2.6"/><rect x="3.2" y="11.2" width="3.2" height="5.2" '
              'rx="1.4"/><rect x="13.6" y="11.2" width="3.2" height="5.2" rx="1.4"/>',
    "outil": '<path d="M12.3 7.7a3.7 3.7 0 0 0 4.7-4.5l-2.3 2.2-2-.5-.5-2 2.3-2.2" transform="translate(-.2 1.2)"/>'
             '<path d="M12 9L5.800 15.200a1.500 1.500 0 0 1-2.100-2.100L9.900 6.900"/>',
    "telephone": '<rect x="5.8" y="2.6" width="8.4" height="14.8" rx="2"/><path d="M9.2 14.8h1.6"/>',
    "machine": '<rect x="4" y="3" width="12" height="14" rx="2"/><circle cx="10" cy="11" r="3.400"/>'
               '<path d="M6.600 5.600h2"/>',
    "boite": '<path d="M3.4 6.4L10 3l6.6 3.4v7.2L10 17l-6.6-3.400z"/><path d="M3.4 6.4L10 9.800l6.600-3.400M10 9.800V17"/>',
}

# Mots cherchés dans le nom d'une catégorie (les catégories sont libres) : le premier trouvé donne l'icône.
_CATEGORIES = (("cable", ("câble", "cable", "accessoire", "électricité", "chargeur", "accessor")),
               ("casque", ("audio", "voiture", "musique", "son", "casque", "music", "headphone")),
               ("ordinateur", ("informatique", "ordinateur", "écran", "jeu", "réseau", "stockage", "pc", "computer", "network", "game")),
               ("telephone", ("télépho", "telepho", "mobile", "smartphone", "tablette", "phone", "tablet")),
               ("outil", ("outil", "brico", "jardin", "atelier", "tool", "garden")),
               ("machine", ("ménager", "menager", "cuisine", "maison", "appliance", "kitchen")),
               ("photo", ("photo", "vidéo", "caméra", "image", "camera")))


def icone_categorie(nom: str | None) -> str:
    texte = origine(nom or "").lower()
    return next((i for i, mots in _CATEGORIES if any(m in texte for m in mots)), "boite")


@lru_cache(maxsize=400)
def _image(nom: str, pixels: int, teinte: str, epaisseur: float) -> QPixmap:
    couleur = QColor(teinte)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="none" stroke="{couleur.name()}" '
           f'stroke-opacity="{couleur.alphaF():.3f}" stroke-width="{epaisseur}" stroke-linecap="round" '
           f'stroke-linejoin="round">{TRACES[nom]}</svg>')
    image = QPixmap(pixels, pixels)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, pixels, pixels))
    p.end()
    return image


def image_icone(nom: str, taille: float, teinte: str = "secondaire", epaisseur: float = 1.5,
                ratio: float = 1.0) -> QPixmap:
    couleur = theme.couleurs.get(teinte, teinte)
    if langues.de_droite_a_gauche():
        nom = {"droite": "gauche", "gauche": "droite"}.get(nom, nom)
    image = QPixmap(_image(nom, max(1, round(taille * ratio)), couleur, epaisseur))
    image.setDevicePixelRatio(ratio)
    return image


def dessiner_icone(p: QPainter, nom: str, x: float, y: float, taille: float, teinte: str = "secondaire",
                   epaisseur: float = 1.5) -> None:
    ratio = p.device().devicePixelRatioF()
    p.save()
    redresser(p, QRectF(x, y, taille, taille))
    p.drawPixmap(QPointF(x, y), image_icone(nom, taille, teinte, epaisseur, ratio))
    p.restore()


class Icone(QWidget):
    """Une icône seule, décorative."""

    def __init__(self, nom: str, taille: int = 18, teinte: str = "secondaire", epaisseur: float = 1.5):
        super().__init__()
        self.nom, self.taille, self.teinte, self.epaisseur = nom, taille, teinte, epaisseur
        self.setFixedSize(taille, taille)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, _):                            # noqa: N802
        p = QPainter(self)
        dessiner_icone(p, self.nom, 0, 0, self.taille, self.teinte, self.epaisseur)
        p.end()


# --- Dessin partagé ------------------------------------------------------------------------------

def peintre(widget: QWidget) -> QPainter:
    p = QPainter(widget)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                     | QPainter.RenderHint.SmoothPixmapTransform)
    return p


def rond(p: QPainter, r: QRectF, rayon: float, couleur) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(theme.couleurs.get(couleur, couleur)) if isinstance(couleur, str) else couleur)
    p.drawRoundedRect(QRectF(r), rayon, rayon)


def anneau(p: QPainter, r: QRectF, rayon: float, epaisseur: float = 2) -> None:
    """Contour montrant où l'on est au clavier."""
    m = epaisseur / 2
    p.setPen(QPen(QColor(theme.couleurs["anneau"]), epaisseur))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(r).adjusted(m, m, -m, -m), rayon - m, rayon - m)


def ecrire(p: QPainter, r: QRectF, texte: str, fonte, couleur: str = "texte",
           cote=Qt.AlignmentFlag.AlignLeft) -> float:
    """Écrit sur une ligne, avec « … » si c'est trop long. Renvoie la largeur utilisée."""
    mesure = QFontMetricsF(fonte)
    court = mesure.elidedText(texte, Qt.TextElideMode.ElideRight, r.width() + 0.5)
    p.save()
    cote = envers.cote(p, cote, court)
    redresser(p, r)
    p.setFont(fonte)
    p.setPen(theme.couleur(couleur))
    p.drawText(r, cote | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine, court)
    p.restore()
    return min(mesure.horizontalAdvance(court), r.width())


@lru_cache(maxsize=24)
def _ombre(rayon: int, etendue: int, alpha: int, ratio: float) -> QPixmap:
    """Halo sombre très doux autour d'un rectangle arrondi (étiré ensuite à la bonne taille)."""
    cote = 2 * (rayon + etendue) + 8
    image = QPixmap(round(cote * ratio), round(cote * ratio))
    image.setDevicePixelRatio(ratio)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    for i in range(etendue, 0, -1):
        force = alpha * 2.2 * (1 - i / (etendue + 1)) / etendue
        p.setBrush(QColor(0, 0, 0, max(0, min(255, round(force + 0.35)))))
        p.drawRoundedRect(QRectF(etendue - i, etendue - i, cote - 2 * (etendue - i), cote - 2 * (etendue - i)),
                          rayon + i, rayon + i)
    p.end()
    return image


def dessiner_ombre(p: QPainter, r: QRectF, rayon: int, etendue: int = 14, alpha: int = 13, descente: int = 4) -> None:
    ratio = p.device().devicePixelRatioF()
    image = _ombre(rayon, etendue, alpha, ratio)
    b = rayon + etendue                                      # bord fixe ; le milieu est étiré
    cote = image.width() / ratio
    x = (r.left() - etendue, r.left() + rayon, r.right() - rayon, r.right() + etendue)
    y = tuple(v + descente for v in (r.top() - etendue, r.top() + rayon, r.bottom() - rayon, r.bottom() + etendue))
    s = (0, b, cote - b, cote)
    for i in range(3):
        for j in range(3):
            if i == j == 1 and descente < etendue:
                continue                                     # caché par la carte elle-même
            p.drawPixmap(QRectF(x[i], y[j], x[i + 1] - x[i], y[j + 1] - y[j]), image,
                         QRectF(s[i] * ratio, s[j] * ratio, (s[i + 1] - s[i]) * ratio, (s[j + 1] - s[j]) * ratio))


def flouter(image: QPixmap, force: int = 14) -> QPixmap:
    """Flou léger : l'image est réduite, puis agrandie en douceur."""
    if image.isNull():
        return image
    lisse, tel = Qt.TransformationMode.SmoothTransformation, Qt.AspectRatioMode.IgnoreAspectRatio
    taille, ratio = image.size(), image.devicePixelRatio()
    demi = image.scaled(max(1, taille.width() // force), max(1, taille.height() // force), tel, lisse)
    demi = demi.scaled(max(1, taille.width() // 4), max(1, taille.height() // 4), tel, lisse)
    resultat = demi.scaled(taille, tel, lisse)
    resultat.setDevicePixelRatio(ratio)
    return resultat


# --- Boutons -------------------------------------------------------------------------------------

_CLAVIER = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason)


class Geste:
    """Dernier geste reçu par l'appli, tenu à jour par `Inactivite` (fenetre.py)."""
    souris = False


def au_clavier(evenement) -> bool:
    """Faut-il montrer le contour ? Quand le champ actif disparaît, Qt passe au suivant comme avec Tab : après un
    clic, le contour n'a rien à faire là."""
    return evenement.reason() in _CLAVIER and not Geste.souris


class Bouton(QPushButton):
    """Bouton de l'appli : il se tasse un peu quand on appuie, et montre son contour seulement au clavier."""

    def __init__(self, texte: str = ""):
        super().__init__(texte)
        self.setAutoDefault(False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

    def _contour(self, oui: bool) -> None:
        if bool(self.property("clavier")) != oui:
            self.setProperty("clavier", oui)
            self.style().unpolish(self)
            self.style().polish(self)

    def focusInEvent(self, evenement):                  # noqa: N802
        self._contour(au_clavier(evenement))
        super().focusInEvent(evenement)

    def focusOutEvent(self, evenement):                 # noqa: N802
        self._contour(False)
        super().focusOutEvent(evenement)

    def paintEvent(self, evenement):                    # noqa: N802
        if not self.isDown() or self.property("lien"):
            super().paintEvent(evenement)
            return
        from PySide6.QtWidgets import QStyle, QStyleOptionButton
        option = QStyleOptionButton()
        self.initStyleOption(option)
        p = peintre(self)
        centre = QPointF(self.rect().center())
        p.translate(centre)
        p.scale(0.97, 0.97)
        p.translate(-centre)
        self.style().drawControl(QStyle.ControlElement.CE_PushButton, option, p, self)
        p.end()


class _BoutonMenu(Bouton):
    """Bouton qui ouvre un menu : un double chevron à droite le montre."""

    def __init__(self, texte: str):
        super().__init__(texte)
        self.setStyleSheet("padding-right: 26px;")      # de droite à gauche, Qt change lui-même ce côté

    def paintEvent(self, evenement):                    # noqa: N802
        super().paintEvent(evenement)
        p = peintre(self)
        miroir(p, self.rect())
        dessiner_icone(p, "choix", self.width() - 23, (self.height() - 15) / 2, 15, "secondaire", 1.9)
        p.end()


def bouton_menu(texte: str, action) -> Bouton:
    b = _BoutonMenu(texte)
    b.clicked.connect(lambda _=False: action())
    return b


class BoutonIcone(QAbstractButton):
    """Bouton carré avec une icône. Son texte n'est pas dessiné : il sert de nom et de bulle d'aide."""

    def __init__(self, icone: str, texte: str, action=None, cote: int = 34, taille: int = 18, fond: bool = False,
                 teinte: str = "secondaire", epaisseur: float = 1.5):
        super().__init__()
        self.icone, self.taille, self.fond, self.teinte, self.epaisseur = icone, taille, fond, teinte, epaisseur
        self.setText(texte)
        self.setToolTip(texte)
        self.setAccessibleName(texte)
        self.setFixedSize(cote, cote)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clavier = False
        if action:
            self.clicked.connect(lambda _=False: action())

    def focusInEvent(self, evenement):                  # noqa: N802
        self._clavier = au_clavier(evenement)
        super().focusInEvent(evenement)

    def focusOutEvent(self, evenement):                 # noqa: N802
        self._clavier = False
        super().focusOutEvent(evenement)

    def enterEvent(self, evenement):                    # noqa: N802
        self.update()
        super().enterEvent(evenement)

    def leaveEvent(self, evenement):                    # noqa: N802
        self.update()
        super().leaveEvent(evenement)

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        r, survol = QRectF(self.rect()), self.underMouse() and self.isEnabled()
        rayon = 9 if self.width() >= 34 else 8
        if self.isDown():
            r = r.adjusted(0.5, 0.5, -0.5, -0.5)
        if self.fond or survol:
            rond(p, r, rayon, "remplissage_fort" if self.fond and survol else "remplissage")
        if self._clavier:
            anneau(p, r, rayon)
        teinte = "desactive" if not self.isEnabled() else "texte" if survol else self.teinte
        dessiner_icone(p, self.icone, (self.width() - self.taille) / 2, (self.height() - self.taille) / 2, self.taille,
                       teinte, self.epaisseur)
        p.end()


class BoutonCode(BoutonIcone):
    """Petit bouton de choix : un code court (« FR ») et un double chevron. Le nom complet est dans la bulle."""

    def __init__(self, code: str, nom: str, action):
        super().__init__("choix", code, action, taille=13, epaisseur=1.7)
        self.setToolTip(nom)
        self.setAccessibleName(nom)
        self._fonte = theme.police(13)
        self._large = QFontMetricsF(self._fonte).horizontalAdvance(code)
        self.setFixedSize(round(12 + self._large + 6 + self.taille + 8), 36)

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        r, survol = QRectF(self.rect()), self.underMouse()
        if self.isDown():
            r = r.adjusted(0.5, 0.5, -0.5, -0.5)
        if survol:
            rond(p, r, 9, "remplissage")
        if self._clavier:
            anneau(p, r, 9)
        teinte = "texte" if survol else "secondaire"
        miroir(p, self.rect())
        ecrire(p, QRectF(12, 0, self._large + 1, self.height()), self.text(), self._fonte, teinte)
        dessiner_icone(p, self.icone, 12 + self._large + 6, (self.height() - self.taille) / 2, self.taille, teinte,
                       self.epaisseur)
        p.end()


# --- Interrupteur --------------------------------------------------------------------------------

class Interrupteur(QCheckBox):
    """Case à cocher présentée comme un interrupteur : le texte à gauche (à la ligne si besoin), la commande à
    droite. Toute la ligne se clique."""

    LARGEUR, HAUTEUR = 42, 25

    def __init__(self, texte: str = "", aide: str = ""):
        super().__init__(texte)
        self.aide = aide
        self._place = 0.0
        self._animation = None
        self._clavier = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding if texte else QSizePolicy.Policy.Fixed,
                           QSizePolicy.Policy.Minimum)
        politique = self.sizePolicy()
        politique.setHeightForWidth(bool(texte))
        self.setSizePolicy(politique)
        self.toggled.connect(self._glisser)

    def _glisser(self, oui: bool) -> None:
        depart, but = self._place, 1.0 if oui else 0.0
        mouvement.arreter(self._animation)

        def pas(k: float) -> None:
            self._place = depart + (but - depart) * k
            self.update()
        self._animation = mouvement.animer(self, 320 if self.isVisible() else 0, pas)

    def _hauteur_texte(self, largeur: int) -> tuple[float, float]:
        def mesure(texte, px):
            if not texte:
                return 0.0
            return QFontMetricsF(theme.police(px)).boundingRect(
                QRectF(0, 0, max(60, largeur - self.LARGEUR - 16), 2000), Qt.TextFlag.TextWordWrap, texte).height()
        return mesure(self.text(), 14), mesure(self.aide, 12.5)

    def heightForWidth(self, largeur: int) -> int:      # noqa: N802
        texte, aide = self._hauteur_texte(largeur)
        return max(self.HAUTEUR + 4, round(texte + aide + (3 if aide else 0)) + 4)

    def hasHeightForWidth(self) -> bool:                # noqa: N802
        return bool(self.text())

    def sizeHint(self) -> QSize:                        # noqa: N802
        if not self.text():
            return QSize(self.LARGEUR + 4, self.HAUTEUR + 4)
        large = min(420, round(QFontMetricsF(theme.police(14)).horizontalAdvance(self.text())) + self.LARGEUR + 24)
        return QSize(large, self.heightForWidth(large))

    def minimumSizeHint(self) -> QSize:                 # noqa: N802
        return QSize(self.LARGEUR + (120 if self.text() else 4), self.HAUTEUR + 4)

    @staticmethod
    def _ecrire(p: QPainter, r: QRectF, texte: str, px: float, couleur: str) -> None:
        p.save()
        cote = envers.cote(p, Qt.AlignmentFlag.AlignLeft, texte)
        redresser(p, r)
        p.setFont(theme.police(px))
        p.setPen(theme.couleur(couleur))
        p.drawText(r, cote | Qt.TextFlag.TextWordWrap, texte)
        p.restore()

    def hitButton(self, point: QPoint) -> bool:         # noqa: N802
        return self.rect().contains(point)

    def focusInEvent(self, evenement):                  # noqa: N802
        self._clavier = au_clavier(evenement)
        super().focusInEvent(evenement)

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        miroir(p, self.rect())
        if self.text():
            texte, aide = self._hauteur_texte(self.width())
            y = (self.height() - texte - aide - (3 if aide else 0)) / 2
            large = self.width() - self.LARGEUR - 16
            self._ecrire(p, QRectF(0, y, large, texte + 2), self.text(), 14, "texte" if self.isEnabled() else "desactive")
            if aide:
                self._ecrire(p, QRectF(0, y + texte + 3, large, aide + 2), self.aide, 12.5, "secondaire")
        r = QRectF(self.width() - self.LARGEUR - 2, (self.height() - self.HAUTEUR) / 2, self.LARGEUR, self.HAUTEUR)
        if not self.isEnabled():
            p.setOpacity(0.5)
        rond(p, r, self.HAUTEUR / 2, "remplissage_fort")
        if self._place > 0:
            p.setOpacity(p.opacity() * self._place)
            rond(p, r, self.HAUTEUR / 2, "actif")
            p.setOpacity(1.0 if self.isEnabled() else 0.5)
        x = r.x() + 2 + (self.LARGEUR - 25) * self._place
        rond(p, QRectF(x, r.y() + 2.6, 21, 21), 10.5, "#24000000")
        rond(p, QRectF(x, r.y() + 2, 21, 21), 10.5, "#ffffff")
        if self.hasFocus() and self._clavier:
            anneau(p, r.adjusted(-2, -2, 2, 2), self.HAUTEUR / 2 + 2)
        p.end()


# --- Choix à segments et onglets -----------------------------------------------------------------

class _Segment(QAbstractButton):
    def __init__(self, texte: str):
        super().__init__()
        self.setText(texte)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._clavier = False

    def sizeHint(self) -> QSize:                        # noqa: N802
        return QSize(max(82, round(QFontMetricsF(theme.police(13, 500)).horizontalAdvance(self.text())) + 28), 28)

    def minimumSizeHint(self) -> QSize:                 # noqa: N802
        return QSize(48, 28)

    def focusInEvent(self, evenement):                  # noqa: N802
        self._clavier = au_clavier(evenement)
        super().focusInEvent(evenement)

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        ecrire(p, QRectF(self.rect()).adjusted(6, 0, -6, 0), self.text(), theme.police(13, 500),
               "texte" if self.isChecked() or self.underMouse() else "secondaire", Qt.AlignmentFlag.AlignHCenter)
        if self.hasFocus() and self._clavier:
            anneau(p, QRectF(self.rect()), 7)
        p.end()


class Segments(QWidget):
    """Choix entre quelques possibilités, toutes visibles ; un curseur glisse sous celle qui est choisie."""

    change = Signal(int)

    def __init__(self, *textes: str):
        super().__init__()
        self.boutons: list[_Segment] = []
        self._groupe = QButtonGroup(self)
        self._groupe.idToggled.connect(self._bascule)
        self._curseur: QRectF | None = None
        self._animation = None
        self._ligne = QHBoxLayout(self)
        self._ligne.setContentsMargins(2, 2, 2, 2)
        self._ligne.setSpacing(0)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        for texte in textes:
            self.ajouter(texte)

    def ajouter(self, texte: str) -> _Segment:
        b = _Segment(texte)
        self._groupe.addButton(b, len(self.boutons))
        self.boutons.append(b)
        self._ligne.addWidget(b)
        if len(self.boutons) == 1:
            b.setChecked(True)
        return b

    def index(self) -> int:
        return self._groupe.checkedId()

    def definir(self, index: int) -> None:
        if 0 <= index < len(self.boutons):
            self.boutons[index].setChecked(True)

    def definir_texte(self, index: int, texte: str) -> None:
        if self.boutons[index].text() != texte:
            self.boutons[index].setText(texte)
            self.boutons[index].updateGeometry()

    def _bascule(self, index: int, oui: bool) -> None:
        if oui:
            self._deplacer(self.isVisible())
            self.change.emit(index)

    def _deplacer(self, anime: bool) -> None:
        if self.index() < 0:
            return
        but = QRectF(self.boutons[self.index()].geometry())
        depart = self._curseur or but
        mouvement.arreter(self._animation)
        self._animation = None

        def pas(k: float) -> None:
            self._curseur = QRectF(depart.x() + (but.x() - depart.x()) * k, but.y(),
                                   depart.width() + (but.width() - depart.width()) * k, but.height())
            self.update()
        if anime:
            self._animation = mouvement.animer(self, 340, pas)
        else:
            pas(1.0)

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        self._ligne.activate()
        self._deplacer(False)

    def event(self, evenement):
        if evenement.type() == QEvent.Type.LayoutRequest:
            resultat = super().event(evenement)
            self._ligne.activate()
            self._deplacer(False)
            return resultat
        return super().event(evenement)

    def keyPressEvent(self, evenement):                 # noqa: N802
        pas = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(evenement.key())
        if pas is None:
            super().keyPressEvent(evenement)
            return
        if langues.de_droite_a_gauche():
            pas = -pas
        nouveau = max(0, min(len(self.boutons) - 1, self.index() + pas))
        self.boutons[nouveau].setFocus(Qt.FocusReason.TabFocusReason)
        self.boutons[nouveau].click()

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        rond(p, QRectF(self.rect()), 9, "remplissage")
        if self._curseur is not None:
            rond(p, self._curseur.translated(0, 1).adjusted(-0.5, 0, 0.5, 0.5), 7, "#1c000000")
            rond(p, self._curseur, 7, "segment")
        p.end()


class Onglets(QWidget):
    """Plusieurs vues au même endroit, choisies par des segments. Mêmes noms de fonctions que les onglets de Qt ;
    seule la vue affichée compte dans la hauteur."""

    currentChanged = Signal(int)

    def __init__(self, espace: int = 18):
        super().__init__()
        self.segments = Segments()
        self.segments.change.connect(self._afficher)
        self._vues: list[QWidget] = []
        self._pile = QVBoxLayout(self)
        self._pile.setContentsMargins(0, 0, 0, 0)
        self._pile.setSpacing(espace)
        self._pile.addWidget(self.segments, 0, Qt.AlignmentFlag.AlignLeft)

    def addTab(self, vue: QWidget, texte: str) -> int:  # noqa: N802
        self._vues.append(vue)
        self._pile.addWidget(vue, 1)
        self.segments.ajouter(texte)
        vue.setVisible(len(self._vues) - 1 == self.segments.index())
        return len(self._vues) - 1

    def _afficher(self, index: int) -> None:
        if index >= len(self._vues):
            return
        for i, vue in enumerate(self._vues):
            if i != index:
                vue.hide()
        self._vues[index].show()
        self.currentChanged.emit(index)

    def count(self) -> int:
        return len(self._vues)

    def widget(self, index: int) -> QWidget:
        return self._vues[index]

    def currentIndex(self) -> int:                      # noqa: N802
        return self.segments.index()

    def currentWidget(self) -> QWidget:                 # noqa: N802
        return self._vues[self.segments.index()]

    def setCurrentIndex(self, index: int) -> None:      # noqa: N802
        self.segments.definir(index)

    def tabText(self, index: int) -> str:               # noqa: N802
        return self.segments.boutons[index].text()

    def setTabText(self, index: int, texte: str) -> None:   # noqa: N802
        self.segments.definir_texte(index, texte)


# --- Menus et bulles, dans la fenêtre ------------------------------------------------------------

@dataclass
class Entree:
    """Une ligne de menu. `trait` : séparation, sans texte."""
    texte: str = ""
    action: object = None
    coche: bool = False
    danger: bool = False
    note: str = ""
    trait: bool = False
    actif: bool = True


class Flottant(QWidget):
    """Ce qui s'ouvre au-dessus de la fenêtre (menu, calendrier) : fond flouté, ombre, clic à côté ou Échap pour
    fermer. Ce n'est jamais une fenêtre séparée."""

    en_cours: "Flottant | None" = None
    RAYON = 12
    minimum = 160              # hauteur en dessous de laquelle on ouvre plutôt vers le haut

    def __init__(self, ancre: QWidget, place: QRect | None = None, a_droite: bool = False):
        fenetre = ancre.window()
        super().__init__(fenetre)
        if Flottant.en_cours is not None:
            Flottant.en_cours.fermer()
        self.ancre = ancre
        r = place if place is not None else ancre.rect()
        self._ancre = QRect(ancre.mapTo(fenetre, r.topLeft()), r.size())
        self._a_droite = a_droite != langues.de_droite_a_gauche()
        self.boite = QRect()
        self._fond = QPixmap()
        self._k = 1.0
        self._focus = fenetre.focusWidget()
        self._ferme = False
        self.setGeometry(fenetre.rect())
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

    def placer(self, largeur: int, hauteur: int) -> None:
        """Sous le bouton, ou au-dessus s'il n'y a pas la place ; jamais hors de la fenêtre."""
        marge, a = 8, self._ancre
        largeur = min(largeur, self.width() - 2 * marge)
        dessous, dessus = self.height() - marge - a.bottom() - 6, a.top() - 6 - marge
        self._haut = dessous < min(hauteur, self.minimum) and dessus > dessous
        voulue = min(hauteur, self.minimum)
        hauteur = min(hauteur, max(dessus if self._haut else dessous, 80))
        x = a.right() - largeur + 1 if self._a_droite else a.left()
        x = max(marge, min(x, self.width() - marge - largeur))
        y = a.top() - 5 - hauteur if self._haut else a.bottom() + 6
        if voulue > hauteur:                            # trop peu de place (ou calendrier) : décalé, mais entier
            hauteur = min(voulue, self.height() - 2 * marge)
            y = min(y, self.height() - marge - hauteur)
        self.boite = QRect(x, max(marge, y), largeur, hauteur)

    def ouvrir(self) -> None:
        Flottant.en_cours = self
        self._fond = flouter(self.parentWidget().grab(self.boite))
        self.show()
        self.raise_()
        self.setFocus()

        def pas(k: float) -> None:
            self._k = k
            self.update()
        pas(0.0 if mouvement.actif() else 1.0)
        mouvement.animer(self, 200, pas)

    def fermer(self) -> None:
        if self._ferme:
            return
        self._ferme = True
        if Flottant.en_cours is self:
            Flottant.en_cours = None
        self._fond = QPixmap()
        self.hide()
        import shiboken6
        if self._focus is not None and shiboken6.isValid(self._focus) and self._focus.isVisible():
            self._focus.setFocus(Qt.FocusReason.PopupFocusReason)
        self.deleteLater()

    def event(self, evenement):
        if evenement.type() == QEvent.Type.ShortcutOverride:       # Échap ferme le menu, pas la fiche dessous
            evenement.accept()
            return True
        return super().event(evenement)

    def keyPressEvent(self, evenement):                 # noqa: N802
        if evenement.key() == Qt.Key.Key_Escape:
            self.fermer()

    def mousePressEvent(self, evenement):               # noqa: N802
        if not self.boite.contains(evenement.position().toPoint()):
            self.fermer()

    def _cadre(self, p: QPainter) -> None:
        """Ombre, fond flouté, voile de couleur et bord très fin."""
        c, r = theme.couleurs, QRectF(self.boite)
        p.setOpacity(self._k)
        coin = QPointF(r.right() if self._a_droite else r.left(), r.bottom() if self._haut else r.top())
        p.translate(coin)
        p.scale(0.94 + 0.06 * self._k, 0.94 + 0.06 * self._k)
        p.translate(-coin)
        dessiner_ombre(p, r, self.RAYON, 34, 70 if theme.sombre() else 46, 10)
        forme = QPainterPath()
        forme.addRoundedRect(r, self.RAYON, self.RAYON)
        p.save()
        p.setClipPath(forme)
        p.drawPixmap(r.topLeft(), self._fond)
        p.fillRect(r, QColor(c["menu"]))
        p.restore()
        p.setPen(QPen(QColor(c["bord"]), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), self.RAYON, self.RAYON)


class MenuFlou(Flottant):
    """Menu d'actions ou de choix, à la souris comme au clavier."""

    LIGNE, TRAIT, MARGE, MAXIMUM = 31, 11, 5, 420

    def __init__(self, ancre: QWidget, entrees: list[Entree], place: QRect | None = None, a_droite: bool = False,
                 largeur: int = 200):
        super().__init__(ancre, place, a_droite)
        self.entrees = entrees
        self.courant = next((i for i, e in enumerate(entrees) if e.coche), -1)
        self._gouttiere = 28 if any(e.coche for e in entrees) else 10
        self._defile = 0
        self._bouge = False
        mesure = QFontMetricsF(theme.police(14))
        large = max([mesure.horizontalAdvance(e.texte) + (mesure.horizontalAdvance(e.note) + 24 if e.note else 0)
                     for e in entrees] or [0])
        self._total = sum(self.TRAIT if e.trait else self.LIGNE for e in entrees) + 2 * self.MARGE
        self.placer(max(largeur, min(420, round(large) + self._gouttiere + 24 + 2 * self.MARGE)),
                    min(self._total, self.MAXIMUM))
        self._montrer_courant()

    @classmethod
    def montrer(cls, ancre: QWidget, entrees: list[Entree], **options) -> "MenuFlou | None":
        if not entrees:
            return None
        menu = cls(ancre, entrees, **options)
        menu.ouvrir()
        return menu

    def _place(self, index: int) -> QRect:
        y = self.boite.y() + self.MARGE - self._defile + sum(
            self.TRAIT if e.trait else self.LIGNE for e in self.entrees[:index])
        return QRect(self.boite.x() + self.MARGE, y, self.boite.width() - 2 * self.MARGE,
                     self.TRAIT if self.entrees[index].trait else self.LIGNE)

    def _sous(self, point: QPoint) -> int:
        if not self.boite.contains(point):
            return -1
        return next((i for i, e in enumerate(self.entrees) if not e.trait and e.actif and self._place(i).contains(point)),
                    -1)

    def _defiler(self, valeur: int) -> None:
        self._defile = max(0, min(self._total - self.boite.height(), valeur))
        self.update()

    def _montrer_courant(self) -> None:
        if self.courant >= 0:
            r = self._place(self.courant)
            if r.bottom() > self.boite.bottom() - self.MARGE:
                self._defiler(self._defile + r.bottom() - self.boite.bottom() + self.MARGE)
            elif r.top() < self.boite.top() + self.MARGE:
                self._defiler(self._defile - (self.boite.top() + self.MARGE - r.top()))
            self.setAccessibleName(self.entrees[self.courant].texte)

    def choisir(self, index: int) -> None:
        """Ferme le menu, puis fait l'action."""
        if not 0 <= index < len(self.entrees) or self.entrees[index].trait or not self.entrees[index].actif:
            return
        action = self.entrees[index].action
        self.fermer()
        if action:
            action()

    def _suivant(self, pas: int) -> None:
        i = self.courant if self.courant >= 0 else (-1 if pas > 0 else len(self.entrees))
        while 0 <= i + pas < len(self.entrees):
            i += pas
            if not self.entrees[i].trait and self.entrees[i].actif:
                self.courant = i
                self._bouge = True
                self._montrer_courant()
                self.update()
                return

    def keyPressEvent(self, evenement):                 # noqa: N802
        touche = evenement.key()
        if touche in (Qt.Key.Key_Down, Qt.Key.Key_Tab):
            self._suivant(1)
        elif touche in (Qt.Key.Key_Up, Qt.Key.Key_Backtab):
            self._suivant(-1)
        elif touche in (Qt.Key.Key_Home, Qt.Key.Key_End):
            self.courant = -1 if touche == Qt.Key.Key_Home else len(self.entrees)
            self._suivant(1 if touche == Qt.Key.Key_Home else -1)
        elif touche in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.choisir(self.courant)
        elif evenement.text().strip():                              # une lettre : la ligne suivante qui commence par elle
            n, lettre = len(self.entrees), evenement.text().lower()
            for i in ((self.courant + 1 + k) % n for k in range(n)):
                if self.entrees[i].texte.lower().startswith(lettre):
                    self.courant, self._bouge = i, True
                    self._montrer_courant()
                    self.update()
                    break
        else:
            super().keyPressEvent(evenement)

    def mouseMoveEvent(self, evenement):                # noqa: N802
        index = self._sous(evenement.position().toPoint())
        if index != self.courant or not self._bouge:
            self.courant, self._bouge = index, True
            self.update()

    def mouseReleaseEvent(self, evenement):             # noqa: N802
        index = self._sous(evenement.position().toPoint())
        if index >= 0 and evenement.button() == Qt.MouseButton.LeftButton:
            self.choisir(index)

    def wheelEvent(self, evenement):                    # noqa: N802
        self._defiler(self._defile - evenement.angleDelta().y() // 3)
        evenement.accept()

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        self._cadre(p)
        p.setClipRect(QRectF(self.boite).adjusted(0, 3, 0, -3))
        miroir(p, self.boite)
        for i, e in enumerate(self.entrees):
            r = QRectF(self._place(i))
            if e.trait:
                p.fillRect(QRectF(r.x() + 8, r.center().y(), r.width() - 16, 1), QColor(theme.couleurs["bord"]))
                continue
            choisi = i == self.courant and self._bouge
            if choisi:
                rond(p, r, 7, "accent")
            couleur = "sur_accent" if choisi else "desactive" if not e.actif else "rouge" if e.danger else "texte"
            if e.coche:
                dessiner_icone(p, "coche", r.x() + 8, r.y() + 8.5, 14, "sur_accent" if choisi else "texte", 2.4)
            droite = 12.0
            if e.note:
                droite += ecrire(p, r.adjusted(0, 0, -12, 0), e.note, theme.police(12.5),
                                 "sur_accent" if choisi else "secondaire", Qt.AlignmentFlag.AlignRight) + 16
            ecrire(p, r.adjusted(self._gouttiere, 0, -droite, 0), e.texte, theme.police(14), couleur)
        if self._total > self.boite.height():
            haut = self.boite.height() - 12
            h = haut * self.boite.height() / self._total
            y = self.boite.y() + 6 + (haut - h) * self._defile / (self._total - self.boite.height())
            rond(p, QRectF(self.boite.right() - 6, y, 4, h), 2, "remplissage_fort")
        p.end()


class Bulle(Flottant):
    """Un morceau d'interface (calendrier) dans une bulle, au-dessus de la fenêtre."""

    def __init__(self, ancre: QWidget, contenu: QWidget, a_droite: bool = False):
        super().__init__(ancre, None, a_droite)
        self.contenu = contenu
        contenu.setParent(self)
        taille = contenu.sizeHint()
        self.minimum = taille.height() + 16
        self.placer(taille.width() + 16, taille.height() + 16)
        contenu.setGeometry(self.boite.adjusted(8, 8, -8, -8))

    def ouvrir(self) -> None:
        super().ouvrir()
        self.contenu.show()
        self.contenu.setFocus()

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        self._cadre(p)
        p.end()


# --- Cartes et groupes de lignes -----------------------------------------------------------------

class Surface(QFrame):
    """Fond d'une carte : arrondi, bord très fin. Son ombre est dessinée par le `Fond` qui la contient (une carte ne
    peut pas dessiner hors de sa place)."""

    def __init__(self, rayon: int = 14, couleur: str = "carte"):
        super().__init__()
        self.setObjectName("surface")
        self.rayon, self.couleur = rayon, couleur
        self.contour = 0.0                      # anneau autour de la carte (champ de recherche en cours de saisie)

    def rafraichir_ombre(self) -> None:
        fond = self.parentWidget()
        while fond is not None and not isinstance(fond, Fond):
            fond = fond.parentWidget()
        if fond is not None:
            fond.update()

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        self.rafraichir_ombre()

    def moveEvent(self, evenement):                     # noqa: N802
        super().moveEvent(evenement)
        self.rafraichir_ombre()

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        r = QRectF(self.rect())
        rond(p, r, self.rayon, self.couleur)
        p.setPen(QPen(QColor(theme.couleurs["contour"]), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), self.rayon, self.rayon)
        self.dessiner(p)
        p.end()

    def dessiner(self, p: QPainter) -> None:
        """À compléter par les cartes qui dessinent autre chose."""


class Fond(QWidget):
    """Contenu qui défile : il garde toujours la hauteur de tout son contenu et dessine les ombres des cartes.
    `centre` : contenu de 700 pixels au plus, au milieu."""

    def __init__(self, centre: bool = False, haut: int = 0, bas: int = 0):
        super().__init__()
        self.centre, self.haut, self.bas = centre, haut, bas

    def _marges(self) -> None:
        disposition = self.layout()
        if self.centre and disposition is not None:
            large = min(LARGEUR_PAGE, self.width() - 78)
            gauche = 44 + max(0, (self.width() - 78 - LARGEUR_PAGE) // 2)
            disposition.setContentsMargins(gauche, self.haut, max(0, self.width() - gauche - large), self.bas)

    def ajuster(self) -> None:
        disposition = self.layout()
        if disposition is None:
            return
        hauteur = disposition.totalHeightForWidth(self.width()) if disposition.hasHeightForWidth() else -1
        if hauteur < 0:
            hauteur = disposition.totalSizeHint().height()
        if hauteur != self.minimumHeight():
            self.setMinimumHeight(hauteur)

    def minimumSizeHint(self) -> QSize:                 # noqa: N802
        return QSize(super().minimumSizeHint().width() if not self.centre else 380, self.minimumHeight())

    def resizeEvent(self, evenement):                   # noqa: N802
        self._marges()
        super().resizeEvent(evenement)
        self.ajuster()

    def event(self, evenement):
        resultat = super().event(evenement)
        if evenement.type() == QEvent.Type.LayoutRequest:
            self.ajuster()
            self.update()
        return resultat

    @staticmethod
    def _fond_de(surface: QWidget) -> QWidget | None:
        """Le fond le plus proche : lui seul dessine l'ombre (une feuille contient d'autres zones qui défilent)."""
        parent = surface.parentWidget()
        while parent is not None and not isinstance(parent, Fond):
            parent = parent.parentWidget()
        return parent

    def paintEvent(self, evenement):                    # noqa: N802
        p = peintre(self)
        for s in self.findChildren(Surface):
            if not s.isVisible() or self._fond_de(s) is not self:
                continue
            r = QRectF(QRect(s.mapTo(self, QPoint(0, 0)), s.size()))
            if not r.adjusted(-20, -20, 20, 24).intersects(QRectF(evenement.rect())):
                continue
            dessiner_ombre(p, r, s.rayon, 14, 34 if theme.sombre() else 13)
            if s.contour > 0:
                couleur = QColor(theme.couleurs["accent"])
                couleur.setAlphaF(0.38 * s.contour)
                rond(p, r.adjusted(-3, -3, 3, 3), s.rayon + 3, couleur)
        p.end()


class Defilement(QScrollArea):
    """Zone qui défile de haut en bas seulement."""

    def __init__(self, contenu: QWidget, nom: str = ""):
        super().__init__()
        if nom:
            self.setObjectName(nom)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.verticalScrollBar().setSingleStep(24)
        self.setWidget(contenu)

    def minimumSizeHint(self) -> QSize:                 # noqa: N802
        return QSize(self.widget().minimumSizeHint().width() + self.verticalScrollBar().sizeHint().width(), 120)

    def sizeHint(self) -> QSize:                        # noqa: N802
        contenu = self.widget()
        return QSize(contenu.sizeHint().width(), max(contenu.minimumHeight(), contenu.sizeHint().height()))


class Carte(QWidget):
    """Une carte, avec son titre au-dessus. On y empile ce qu'on veut."""

    def __init__(self, titre: str = "", marge: int = 16, lien: tuple[str, object] | None = None):
        super().__init__()
        self.setObjectName("carte")
        pile = QVBoxLayout(self)
        pile.setContentsMargins(0, 0, 0, 0)
        pile.setSpacing(7)
        self.titre = None
        if titre:
            self.titre = QLabel(titre)
            self.titre.setObjectName("sousTitre")
            self.titre.setFont(theme.police_du_texte("sousTitre"))
            ligne = QHBoxLayout()
            ligne.setContentsMargins(16, 0, 8, 0)
            ligne.addWidget(self.titre, 1)
            if lien:
                b = Bouton(lien[0])
                b.setProperty("lien", True)
                b.clicked.connect(lambda _=False: lien[1]())
                ligne.addWidget(b)
            else:
                self.titre.setMinimumHeight(28)
            self.ligne_titre = ligne
            pile.addLayout(ligne)
        self.surface = Surface()
        self.corps = QVBoxLayout(self.surface)
        self.corps.setContentsMargins(marge, marge - 2, marge, marge)
        self.corps.setSpacing(8)
        pile.addWidget(self.surface, 1)

    def ajouter(self, element, etirement: int = 0):
        if isinstance(element, QWidget):
            self.corps.addWidget(element, etirement)
        else:
            self.corps.addLayout(element, etirement)
        return element

    def vider(self) -> None:
        """Retire tout sauf le titre."""
        while self.corps.count():
            vider_element(self.corps.takeAt(0))


def elements(disposition) -> list[QWidget]:
    """Les éléments posés dans une mise en page, dans l'ordre. À utiliser à la place de `itemAt` : Qt détruit une
    place (QWidgetItem) avec son élément sans prévenir Python, qui garderait son adresse ; le prochain élément créé à
    cette adresse serait confondu avec elle, et l'appli se fermerait d'un coup."""
    trouves = []
    for i in range(disposition.count()):
        place = disposition.itemAt(i)
        widget = place.widget()
        if not isinstance(place, QLayout):
            shiboken6.invalidate(place)                 # Python oublie la place, pas l'élément
        if widget is not None:
            trouves.append(widget)
    return trouves


def vider_element(element) -> None:
    widget = element.widget()
    if widget is not None:
        widget.hide()
        widget.setParent(None)
        widget.deleteLater()
    elif element.layout():
        while element.layout().count():
            vider_element(element.layout().takeAt(0))


class _LigneGroupe(QWidget):
    """Une ligne de réglage. Elle disparaît avec ce qu'elle contient."""

    def __init__(self):
        super().__init__()
        self._suivi = None

    def suivre(self, widget: QWidget | None) -> None:
        """À appeler une fois l'élément posé : le changement de parent le cache un instant."""
        self._suivi = widget
        if widget is not None:
            widget.installEventFilter(self)
            if widget.isHidden() and widget.testAttribute(Qt.WidgetAttribute.WA_WState_ExplicitShowHide):
                self.hide()

    def eventFilter(self, objet, evenement):            # noqa: N802
        if objet is self._suivi and evenement.type() in (QEvent.Type.ShowToParent, QEvent.Type.HideToParent):
            self.setVisible(not objet.isHidden())
        return False


class Groupe(Carte):
    """Réglages comme sur un Mac : des lignes dans une carte, séparées par un trait fin ; le nom à gauche, la
    commande à droite. `addRow` s'utilise comme celui d'un formulaire de Qt."""

    def __init__(self, titre: str = "", lien: tuple[str, object] | None = None):
        super().__init__(titre, 0, lien)
        self.corps.setContentsMargins(0, 0, 0, 0)
        self.corps.setSpacing(0)
        self.surface.dessiner = self._traits

    def _traits(self, p: QPainter) -> None:
        visibles = [w for w in elements(self.corps) if not w.isHidden()]
        miroir(p, self.surface.rect())
        for w in visibles[1:]:
            p.fillRect(QRectF(16, w.y(), self.surface.width() - 16, 1), QColor(theme.couleurs["bord"]))

    def _poser(self, ligne: QWidget) -> QWidget:
        self.corps.addWidget(ligne)
        return ligne

    def addRow(self, libelle, element=None, aide="", dessous: bool = False):            # noqa: N802
        """`libelle` vide : l'élément prend toute la ligne. `dessous` : le nom au-dessus, l'élément en dessous.
        `aide` : un petit texte sous le nom (ou un QLabel, pour pouvoir le changer ensuite)."""
        if element is None:
            libelle, element = "", libelle
        widget = element if isinstance(element, QWidget) else None
        ligne = _LigneGroupe()
        ligne.setMinimumHeight(48)
        dessous = dessous or isinstance(element, QPlainTextEdit)
        disposition = QVBoxLayout(ligne) if dessous else QHBoxLayout(ligne)
        disposition.setContentsMargins(16, 10 if dessous else 7, 14, 12 if dessous else 7)
        disposition.setSpacing(6 if dessous else 14)
        if libelle:
            noms = QVBoxLayout()
            noms.setSpacing(1)
            nom = QLabel(libelle)
            nom.setWordWrap(not dessous and len(libelle) > 26)
            noms.addWidget(nom)
            if aide:
                detail = aide if isinstance(aide, QLabel) else QLabel(aide)
                detail.setObjectName("aide")
                detail.setFont(theme.police_du_texte("aide"))
                detail.setWordWrap(True)
                noms.addWidget(detail)
            large = self._large(element)
            if not dessous and large:
                nom.setMinimumWidth(150)
            disposition.addLayout(noms, 0 if large or dessous else 1)
        else:
            large = True
        if widget is not None:
            disposition.addWidget(widget, 1 if large else 0)
        else:
            disposition.addLayout(element, 1 if large else 0)
        ligne.suivre(widget)
        return self._poser(ligne)

    @staticmethod
    def _large(element) -> bool:
        """Un champ de texte prend toute la place ; un choix, une date ou un nombre reste à droite."""
        if isinstance(element, QWidget):
            return isinstance(element, (QPlainTextEdit, QLabel)) or \
                isinstance(element, QLineEdit) and element.maximumWidth() > 5000
        return any(Groupe._large(w) and not isinstance(w, QLabel) for w in elements(element))


# --- Bloc repliable ------------------------------------------------------------------------------

class _TeteRepli(QAbstractButton):
    def __init__(self, texte: str):
        super().__init__()
        self.setText(texte)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34)
        self.angle = 0.0
        self._clavier = False

    def sizeHint(self) -> QSize:                        # noqa: N802
        return QSize(round(QFontMetricsF(theme.police(14, 500)).horizontalAdvance(self.text())) + 44, 34)

    def focusInEvent(self, evenement):                  # noqa: N802
        self._clavier = au_clavier(evenement)
        super().focusInEvent(evenement)

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        miroir(p, self.rect())
        if self.underMouse():
            rond(p, QRectF(self.rect()), 8, "remplissage")
        p.save()
        p.translate(18, self.height() / 2)
        p.rotate(90 * self.angle)
        dessiner_icone(p, "droite", -7, -7, 14, "secondaire", 2)
        p.restore()
        ecrire(p, QRectF(34, 0, self.width() - 40, self.height()), self.text(), theme.police(14, 500))
        if self.hasFocus() and self._clavier:
            anneau(p, QRectF(self.rect()), 8)
        p.end()


class Repli(QWidget):
    """Options moins courantes, repliées sous une ligne. Un clic les montre."""

    def __init__(self, texte: str, contenu: QWidget, ouvert: bool = False):
        super().__init__()
        self.tete, self.contenu = _TeteRepli(texte), contenu
        self.tete.setChecked(ouvert)
        self.tete.angle = 1.0 if ouvert else 0.0
        self.tete.toggled.connect(self._basculer)
        pile = QVBoxLayout(self)
        pile.setContentsMargins(0, 0, 0, 0)
        pile.setSpacing(6)
        pile.addWidget(self.tete, 0, Qt.AlignmentFlag.AlignLeft)
        pile.addWidget(contenu)
        contenu.setVisible(ouvert)
        self._animation, self._minimum = None, 0

    def ouvrir(self, oui: bool = True) -> None:
        self.tete.setChecked(oui)

    def _basculer(self, oui: bool) -> None:
        fin = 16777215
        en_route = self._animation is not None         # deux clics rapides : on repart d'où en est le bloc
        mouvement.arreter(self._animation)
        self._animation = None
        depart = self.contenu.height() if en_route or not oui else 0
        if not en_route:
            self._minimum = self.contenu.minimumHeight()
        if oui:
            self.contenu.show()
            large = self.contenu.width() if self.contenu.width() > 100 else self.width()
            but = self.contenu.heightForWidth(large) if self.contenu.hasHeightForWidth() else \
                self.contenu.sizeHint().height()
            but = max(but, self._minimum)
        else:
            but = 0
        angle = self.tete.angle
        self.contenu.setMinimumHeight(0)

        def pas(k: float) -> None:
            self.tete.angle = angle + ((1.0 if oui else 0.0) - angle) * k
            self.tete.update()
            self.contenu.setMaximumHeight(max(0, round(depart + (but - depart) * k)))

        def fini() -> None:
            self._animation = None
            self.contenu.setMaximumHeight(fin)
            self.contenu.setMinimumHeight(self._minimum)
            self.contenu.setVisible(oui)
        self._animation = mouvement.animer(self, 450 if self.isVisible() else 0, pas, fini)


# --- Champ de recherche --------------------------------------------------------------------------

class ChampRecherche(Surface):
    """Le champ principal d'une page : 48 pixels de haut, avec sa loupe. `champ` est la vraie zone de saisie."""

    def __init__(self, indication: str):
        super().__init__(13)
        self.setFixedHeight(48)
        self.champ = QLineEdit()
        self.champ.setObjectName("nu")
        self.champ.setFont(theme.police(15))
        self.champ.setPlaceholderText(indication)
        self.champ.setAccessibleName(tr("Rechercher"))
        self.b_vider = BoutonIcone("croix", tr("Effacer la recherche"), self.champ.clear, cote=28, taille=15)
        self.b_vider.hide()
        self.champ.textChanged.connect(lambda t: self.b_vider.setVisible(bool(t)))
        self.champ.installEventFilter(self)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        ligne = QHBoxLayout(self)
        ligne.setContentsMargins(44, 0, 10, 0)
        ligne.addWidget(self.champ, 1)
        ligne.addWidget(self.b_vider)

    def eventFilter(self, objet, evenement):            # noqa: N802
        if objet is self.champ and evenement.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            depart, but = self.contour, 1.0 if evenement.type() == QEvent.Type.FocusIn else 0.0

            def pas(k: float) -> None:
                self.contour = depart + (but - depart) * k
                self.rafraichir_ombre()
            mouvement.animer(self, 200, pas)
        return False

    def mousePressEvent(self, evenement):               # noqa: N802
        self.champ.setFocus()

    def dessiner(self, p: QPainter) -> None:
        miroir(p, self.rect())
        dessiner_icone(p, "loupe", 15, 14.5, 19)
