"""Comment un achat est montré : une ligne de liste, ou une carte (vue « Étiquettes » de la page Achats)."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QFontMetricsF, QTextLayout, QTextOption
from PySide6.QtWidgets import QAbstractButton, QScrollArea, QSizePolicy, QWidget

from .. import achats
from ..outils import date_fr, euro
from . import theme
from .envers import miroir
from .composants import Rendu, dessiner_jauge
from .controles import Surface, au_clavier, dessiner_icone, ecrire, icone_categorie, peintre, rond, anneau
from ..langues import de_droite_a_gauche, donnee, suite, tr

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


class Rendus(dict):
    """Les lignes d'une liste d'achats, préparées seulement quand elles sont dessinées."""

    def __init__(self, lignes, **options):
        super().__init__()
        self._achats, self._options = {a["id"]: a for a in lignes}, options

    def __missing__(self, ident: int) -> Rendu:
        self[ident] = rendu_achat(self._achats[ident], **self._options)
        return self[ident]

    def __bool__(self) -> bool:
        return bool(self._achats)

    def get(self, ident, defaut=None):
        return self[ident] if ident in self or ident in self._achats else defaut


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
        miroir(p, self.rect())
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
        self.setAccessibleName(f"{(achat['nom'] or '').strip()}, {self.prix}, {suite(self.garantie)}")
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
        self._clavier = au_clavier(evenement)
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
        miroir(p, self.rect())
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
    """Les cartes, rangées en grille. Seules celles qui se voient existent (plus une rangée au-dessus et en dessous) :
    avec des milliers d'achats, tout reste immédiat. Elles changent de place et de contenu quand la page défile."""

    active = Signal(int)
    menu = Signal(int, object)               # (achat, endroit du clic droit)

    def __init__(self):
        super().__init__()
        self._achats: list = []
        self._jour: date | None = None
        self._cartes: dict[int, Etiquette] = {}     # place dans la grille -> carte
        self._libres: list[Etiquette] = []          # cachées, prêtes à resservir
        self._colonnes, self._largeur = 1, float(LARGEUR_MINI)
        self._zone: QScrollArea | None = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def remplir(self, lignes: list, jour: date | None = None) -> None:
        self._achats, self._jour = list(lignes), jour
        for i, e in self._cartes.items():
            if i < len(self._achats):
                e.definir(self._achats[i], jour)
        self._placer()

    def idents(self) -> list[int]:
        return [a["id"] for a in self._achats]

    def visibles(self) -> list[Etiquette]:
        return [self._cartes[i] for i in sorted(self._cartes)]

    def _place(self, i: int) -> QRect:
        x = round((i % self._colonnes) * (self._largeur + ECART))
        if de_droite_a_gauche():
            x = self.width() - x - round(self._largeur)
        return QRect(x, (i // self._colonnes) * (HAUTEUR + ECART), round(self._largeur), HAUTEUR)

    def _placer(self) -> None:
        self._colonnes = max(1, (self.width() + ECART) // (LARGEUR_MINI + ECART))
        self._largeur = (self.width() - ECART * (self._colonnes - 1)) / self._colonnes
        hauteur = max(0, -(-len(self._achats) // self._colonnes) * (HAUTEUR + ECART) - ECART)
        if hauteur != self.minimumHeight():
            self.setFixedHeight(hauteur)
        for i, e in self._cartes.items():
            e.setGeometry(self._place(i))
        self._montrer()

    def _a_montrer(self) -> range:
        """Les places qui se voient dans la page, avec une rangée de marge de chaque côté."""
        if not self.isVisible():
            return range(0)
        if self._zone is None:
            return range(len(self._achats))
        vue, pas = self._zone.viewport(), HAUTEUR + ECART
        haut = self.mapFrom(vue, QPoint(0, 0)).y()
        premiere, derniere = max(0, haut // pas - 1), max(0, (haut + vue.height()) // pas + 1)
        return range(premiere * self._colonnes, min(len(self._achats), (derniere + 1) * self._colonnes))

    def _montrer(self, *_) -> None:
        voulues = self._a_montrer()
        if not voulues and not self.isVisible() and len(self._cartes) <= len(self._achats):
            return                                              # cachée : rien à faire avant qu'on la montre
        choisie = self.window().focusWidget()
        for i in [i for i in self._cartes if i not in voulues]:
            if i < len(self._achats) and self._cartes[i] is choisie:
                continue                                        # choisie au clavier : elle garde sa place
            e = self._cartes.pop(i)
            e.hide()
            self._libres.append(e)
        nouvelles = [i for i in voulues if i not in self._cartes]
        for i in nouvelles:
            e = self._libres.pop() if self._libres else self._creer()
            e.definir(self._achats[i], self._jour)
            e.setGeometry(self._place(i))
            e.show()
            self._cartes[i] = e
        if nouvelles:                                           # la touche Tab suit l'ordre de la grille
            suite_ = self.visibles()
            for avant, apres in zip(suite_, suite_[1:]):
                QWidget.setTabOrder(avant, apres)

    def _creer(self) -> Etiquette:
        e = Etiquette(self)
        e.active.connect(self.active)
        e.menu.connect(self.menu)
        return e

    def showEvent(self, evenement):                     # noqa: N802
        super().showEvent(evenement)
        if self._zone is None:
            zone = self.parentWidget()
            while zone is not None and not isinstance(zone, QScrollArea):
                zone = zone.parentWidget()
            if zone is not None:
                self._zone = zone
                zone.verticalScrollBar().valueChanged.connect(self._montrer)
                zone.verticalScrollBar().rangeChanged.connect(self._montrer)
        self._montrer()

    def moveEvent(self, evenement):                     # noqa: N802
        super().moveEvent(evenement)
        self._montrer()

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        self._placer()
