"""Comment un achat est montré : une ligne de liste, ou une carte (vue « Étiquettes » de la page Achats)."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QRect, QRectF, Qt, Signal
from PySide6.QtGui import QFontMetricsF, QTextLayout, QTextOption
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

from .. import achats
from ..outils import date_fr, euro
from . import theme
from .composants import Rendu, dessiner_jauge
from .controles import _CLAVIER, Surface, dessiner_icone, ecrire, icone_categorie, peintre, rond, anneau
from ..langues import donnee, tr

ECART = 14                   # entre deux cartes
HAUTEUR = 204
LARGEUR_MINI = 200


def part_restante(garantie) -> float | None:
    """Part de la garantie qui reste, de 0 (terminée) à 1 ; None si les dates sont inconnues."""
    if garantie.fin is None or garantie.debut is None:
        return None
    if not garantie.active:
        return 0.0
    return max(0.0, min(1.0, garantie.jours_restants / max((garantie.fin - garantie.debut).days, 1)))


def infos_garantie(achat, jour: date | None = None) -> tuple[str, float | None, str]:
    """(texte, part restante, niveau) à afficher sur une étiquette."""
    if achat["etat"] in ("vendu", "donné"):
        return donnee(achat["etat"]), None, "gris"
    g = achats.garantie(achat, jour)
    if g.fin is None:
        return tr("date d'achat inconnue"), None, "gris"
    if not g.active:
        return tr("garantie terminée"), 0.0, "gris"
    return tr("garantie jusqu'au {0}", date_fr(g.fin)), part_restante(g), g.niveau


def rendu_achat(achat, jour: date | None = None, garantie: bool = True) -> Rendu:
    """Un achat, sur une ligne de liste."""
    nom = " ".join((achat["nom"] or "").split()) + (tr("  (occasion)") if achat["occasion"] else "")
    detail = ", ".join(x for x in (achat["magasin"] or "", date_fr(achat["date_achat"]) if achat["date_achat"] else "")
                       if x)
    texte, _, niveau = infos_garantie(achat, jour)
    if garantie:
        detail = f"{detail}. {texte[:1].upper()}{texte[1:]}" if detail else texte[:1].upper() + texte[1:]
    prix = euro(achat["prix_ttc"]) if achat["prix_ttc"] is not None else tr("prix inconnu")
    return Rendu(icone_categorie(achat["categorie"]), nom, detail, prix,
                 "" if achat["prix_ttc"] is not None else "secondaire",
                 niveau_detail="orange" if garantie and niveau == "orange" else "")


def _lignes(texte: str, fonte, largeur: float, maximum: int = 2) -> list[str]:
    """Coupe un texte en `maximum` lignes ; la dernière finit par « … » s'il en reste."""
    mesure = QTextLayout(texte, fonte)
    option = QTextOption()
    option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    mesure.setTextOption(option)
    mesure.beginLayout()
    lignes, fait = [], 0
    while len(lignes) < maximum:
        ligne = mesure.createLine()
        if not ligne.isValid():
            break
        ligne.setLineWidth(largeur)
        if len(lignes) == maximum - 1:
            lignes.append(QFontMetricsF(fonte).elidedText(texte[fait:], Qt.TextElideMode.ElideRight, largeur))
        else:
            lignes.append(texte[fait:fait + ligne.textLength()].rstrip())
        fait += ligne.textLength()
    mesure.endLayout()
    return lignes


class Jauge(QWidget):
    """Barre de garantie seule (fiche d'un achat)."""

    def __init__(self):
        super().__init__()
        self.part, self.niveau = 0.0, "ok"
        self.setFixedHeight(5)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def definir(self, part: float | None, niveau: str) -> None:
        self.part, self.niveau = part or 0.0, niveau
        self.update()

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        dessiner_jauge(p, QRectF(self.rect()), self.part, self.niveau)
        p.end()


# --- Vue « Étiquettes » : une carte par achat ----------------------------------------------------

class Etiquette(QAbstractButton):
    """Un achat, dans une carte. Clic, Entrée ou Espace : ouvre sa fiche. Clic droit : les autres actions."""

    active = Signal(int)
    menu = Signal(int, object)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.ident: int | None = None
        self.nom = self.categorie = self.prix = self.origine = self.garantie = ""
        self.part: float | None = None
        self.niveau = "ok"
        self._clavier = False
        self.surface = Surface()
        self.surface.setParent(self)
        self.surface.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.surface.dessiner = self._dessiner
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.clicked.connect(self._ouvrir)

    def definir(self, achat, jour: date | None = None) -> None:
        self.ident = achat["id"]
        self.nom = " ".join((achat["nom"] or "").split()) + (tr("  (occasion)") if achat["occasion"] else "")
        self.categorie = donnee(achat["categorie"]) or tr("Sans catégorie")
        self.prix = euro(achat["prix_ttc"]) if achat["prix_ttc"] is not None else tr("prix inconnu")
        self.origine = ", ".join(x for x in (achat["magasin"] or "",
                                             date_fr(achat["date_achat"]) if achat["date_achat"] else "") if x)
        self.garantie, self.part, self.niveau = infos_garantie(achat, jour)
        self.garantie = self.garantie[:1].upper() + self.garantie[1:]
        self.setAccessibleName(f"{(achat['nom'] or '').strip()}, {self.prix}, {self.garantie[:1].lower() + self.garantie[1:]}")
        self.setToolTip(self.nom if len(self.nom) > 45 else "")
        self.surface.update()

    def _ouvrir(self) -> None:
        if self.ident is not None:
            self.active.emit(self.ident)

    def keyPressEvent(self, evenement):                 # noqa: N802
        if evenement.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._ouvrir()
        else:
            super().keyPressEvent(evenement)

    def focusInEvent(self, evenement):                  # noqa: N802
        self._clavier = evenement.reason() in _CLAVIER
        super().focusInEvent(evenement)
        self.surface.update()

    def focusOutEvent(self, evenement):                 # noqa: N802
        super().focusOutEvent(evenement)
        self.surface.update()

    def contextMenuEvent(self, evenement):              # noqa: N802
        if self.ident is not None:
            self.menu.emit(self.ident, evenement.pos())

    def enterEvent(self, evenement):                    # noqa: N802
        super().enterEvent(evenement)
        self.surface.update()

    def leaveEvent(self, evenement):                    # noqa: N802
        super().leaveEvent(evenement)
        self.surface.update()

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        self.surface.setGeometry(self.rect())

    def paintEvent(self, _):                            # noqa: N802
        """Tout est dessiné par la carte (`_dessiner`)."""

    def _dessiner(self, p) -> None:
        w, h = self.width(), self.height()
        if self.underMouse():
            rond(p, QRectF(5, 5, w - 10, h - 10), 10, "remplissage")
        if self.hasFocus() and self._clavier:
            anneau(p, QRectF(0, 0, w, h), 14)
        rond(p, QRectF(14, 14, 38, 38), 9, "remplissage")
        dessiner_icone(p, icone_categorie(self.categorie), 23, 23, 20)
        petit, large = theme.police(12.5), w - 32
        ecrire(p, QRectF(62, 14, w - 76, 38), self.categorie, petit, "secondaire")
        fonte = theme.police(14, 500)
        for i, morceau in enumerate(_lignes(self.nom, fonte, large)):
            ecrire(p, QRectF(16, 62 + 19 * i, large, 19), morceau, fonte)
        ecrire(p, QRectF(16, 106, large, 26), self.prix, theme.police(19, 600))
        ecrire(p, QRectF(16, 132, large, 18), self.origine, petit, "secondaire")
        if self.part is not None:
            dessiner_jauge(p, QRectF(16, h - 42, large, 4), self.part, self.niveau)
        ecrire(p, QRectF(16, h - 32, large, 18), self.garantie, petit,
               "orange" if self.niveau == "orange" else "secondaire")


class GrilleEtiquettes(QWidget):
    """Les cartes, rangées en grille."""

    active = Signal(int)
    menu = Signal(int, object)               # (achat, endroit du clic droit)

    def __init__(self):
        super().__init__()
        self._etiquettes: list[Etiquette] = []      # réutilisées d'un affichage à l'autre
        self._nombre = 0
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def remplir(self, lignes: list, jour: date | None = None) -> None:
        self._nombre = len(lignes)
        while len(self._etiquettes) < self._nombre:
            e = Etiquette(self)
            e.active.connect(self.active)
            e.menu.connect(self.menu)
            if self._etiquettes:
                QWidget.setTabOrder(self._etiquettes[-1], e)
            self._etiquettes.append(e)
        for e, achat in zip(self._etiquettes, lignes):
            e.definir(achat, jour)
        self._placer()

    def idents(self) -> list[int]:
        return [e.ident for e in self._etiquettes[:self._nombre]]

    def visibles(self) -> list[Etiquette]:
        return [e for e in self._etiquettes if not e.isHidden()]

    def _placer(self) -> None:
        colonnes = max(1, (self.width() + ECART) // (LARGEUR_MINI + ECART))
        largeur = (self.width() - ECART * (colonnes - 1)) / colonnes
        for i, e in enumerate(self._etiquettes):
            if i < self._nombre:
                x = round((i % colonnes) * (largeur + ECART))
                e.setGeometry(QRect(x, (i // colonnes) * (HAUTEUR + ECART), round(largeur), HAUTEUR))
            e.setVisible(i < self._nombre)
        hauteur = max(0, -(-self._nombre // colonnes) * (HAUTEUR + ECART) - ECART)
        if hauteur != self.minimumHeight():
            self.setFixedHeight(hauteur)

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        self._placer()
