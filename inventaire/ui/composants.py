"""Éléments d'interface réutilisés par toutes les pages."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from PySide6.QtCore import QDate, QEvent, QLocale, QPoint, QPointF, QRect, QRectF, QSize, QTime, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QIcon, QPainter, QTextCharFormat
from PySide6.QtWidgets import (QAbstractItemView, QBoxLayout, QCalendarWidget, QCheckBox, QComboBox, QDateEdit,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QProgressBar, QScrollArea,
                               QSizePolicy, QStyledItemDelegate, QTableWidget, QTableWidgetItem, QTimeEdit, QToolButton,
                               QVBoxLayout, QWidget,
                               QStyle, QStyleOptionComboBox, QStylePainter)

from ..outils import date_fr, decimal, en_date, euro, lire_saisie
from . import mouvement, theme
from .envers import miroir
from .controles import (Bouton, BoutonIcone, Bulle, Carte, Defilement, Entree, Fond, Groupe, Interrupteur, MenuFlou,
                        anneau, dessiner_icone, ecrire, image_icone, peintre, rond, au_clavier)      # noqa: F401
from .hote import Panneau, hote
from .hote import message as afficher_message
from ..langues import de_droite_a_gauche, region, tr


# --- Textes et boutons --------------------------------------------------------------------

def etiquette(texte: str = "", nom: str = "", niveau: str = "", retour_ligne: bool = False) -> QLabel:
    label = QLabel(texte)
    if nom:
        label.setObjectName(nom)
        label.setFont(theme.police_du_texte(nom))
    if niveau:
        label.setProperty("niveau", niveau)
    label.setWordWrap(retour_ligne)
    return label


class EtiquetteSouple(QLabel):
    """Texte à la ligne qui garde toujours la hauteur de TOUT son texte, même dans une zone qui défile : Qt n'y
    recalcule pas seul la hauteur d'un texte à la ligne quand la largeur change (dernières lignes coupées)."""

    def __init__(self, texte: str = "", nom: str = "", niveau: str = ""):
        super().__init__(texte)
        if nom:
            self.setObjectName(nom)
            self.setFont(theme.police_du_texte(nom))
        if niveau:
            self.setProperty("niveau", niveau)
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)

    def _ajuster(self) -> None:
        hauteur = self.heightForWidth(max(1, self.width()))
        if hauteur > 0 and hauteur != self.minimumHeight():
            self.setMinimumHeight(hauteur)

    def setText(self, texte: str) -> None:                  # noqa: N802
        super().setText(texte)
        self._ajuster()

    def resizeEvent(self, evenement) -> None:               # noqa: N802
        super().resizeEvent(evenement)
        self._ajuster()


def definir_niveau(widget: QWidget, niveau: str) -> None:
    """Change la couleur d'un texte ou d'une barre (ok, orange, rouge, gris)."""
    widget.setProperty("niveau", niveau)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def definir_douteux(widget: QWidget, douteux: bool) -> None:
    """Encadre (ou non) un champ en ambre : valeur à vérifier."""
    widget.setProperty("douteux", douteux)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def bouton(texte: str, action=None, principal: bool = False, danger: bool = False, lien: bool = False,
           aide: str = "", court: bool = False) -> Bouton:
    b = Bouton(texte)
    if principal:
        b.setProperty("principal", True)
    if danger:
        b.setProperty("danger", True)
    if lien:
        b.setProperty("lien", True)
    if court:
        b.setProperty("court", True)
    if aide:
        b.setToolTip(aide)
    if action:
        b.clicked.connect(lambda _=False: action())
    return b


def rangee(*elements, marge: int = 0, espace: int = 8) -> QHBoxLayout:
    """Disposition horizontale. Un entier ajoute un espace extensible, None aussi."""
    ligne = QHBoxLayout()
    ligne.setContentsMargins(marge, marge, marge, marge)
    ligne.setSpacing(espace)
    for e in elements:
        if e is None:
            ligne.addStretch(1)
        elif isinstance(e, int):
            ligne.addSpacing(e)
        elif isinstance(e, QWidget):
            ligne.addWidget(e)
        else:
            ligne.addLayout(e)
    return ligne


class MessageBas(QLabel):
    """Message rouge en bas d'une page : il prend la place de la phrase d'aide, qui revient quand il s'efface."""

    def __init__(self, aide: QLabel):
        super().__init__()
        self._aide = aide
        self.setProperty("niveau", "rouge")
        self.setWordWrap(True)
        self.hide()

    def setText(self, texte: str) -> None:                  # noqa: N802
        super().setText(texte)
        self.setVisible(bool(texte))
        self._aide.setVisible(not texte)


class RangeeSouple(QWidget):
    """Deux petites rangées côte à côte, ou l'une sous l'autre quand la place manque. La place en trop va à la fin,
    ou entre les deux (`ecartees`)."""

    def __init__(self, debut: QHBoxLayout, suite: QHBoxLayout, espace: int = 5, ecartees: bool = False):
        super().__init__()
        self._rangs = debut, suite
        self.pile = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self.pile.setContentsMargins(0, 0, 0, 0)
        self.pile.setSpacing(espace)
        self.pile.addLayout(debut, 1 if ecartees else 0)
        self.pile.addLayout(suite, 0 if ecartees else 1)

    def minimumSizeHint(self) -> QSize:                 # noqa: N802
        m = self.contentsMargins()
        return QSize(max(r.minimumSize().width() for r in self._rangs) + m.left() + m.right(),
                     super().minimumSizeHint().height())

    def _ranger(self) -> None:
        voulu = sum(r.minimumSize().width() for r in self._rangs) + self.pile.spacing()
        sens = QBoxLayout.Direction.LeftToRight if voulu <= self.contentsRect().width() \
            else QBoxLayout.Direction.TopToBottom
        if sens != self.pile.direction():
            self.pile.setDirection(sens)

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        self._ranger()

    def event(self, evenement):
        if evenement.type() == QEvent.Type.LayoutRequest:       # « Page 1 / 3 » vient d'apparaître, par exemple
            self._ranger()
        return super().event(evenement)


def colonne(*elements, marge: int = 0, espace: int = 8) -> QVBoxLayout:
    pile = QVBoxLayout()
    pile.setContentsMargins(marge, marge, marge, marge)
    pile.setSpacing(espace)
    for e in elements:
        if e is None:
            pile.addStretch(1)
        elif isinstance(e, int):
            pile.addSpacing(e)
        elif isinstance(e, QWidget):
            pile.addWidget(e)
        else:
            pile.addLayout(e)
    return pile


def executer(panneau: Panneau) -> bool:
    """Affiche un panneau DANS la fenêtre principale, attend sa fermeture, puis le détruit.

    Renvoie vrai s'il a été validé.
    """
    try:
        return panneau.exec() == Panneau.Accepted
    finally:
        panneau.deleteLater()


def confirmer(parent: QWidget, titre: str, message: str, oui: str = tr("Confirmer"), non: str = tr("Annuler")) -> bool:
    """Question posée dans une petite feuille au milieu de la fenêtre, sans boîte de dialogue."""
    h = hote()
    if h is None:
        return False
    return h.confirmer(titre, message, oui, non)


def informer(parent: QWidget, titre: str, message: str, erreur: bool = False) -> None:
    """Message discret dans l'appli : il disparaît seul et reste dans l'historique des messages."""
    texte = f"{titre} : {message}" if titre else message
    afficher_message(texte.replace("\n\n", "\n"), "rouge" if erreur else "info")


# --- Cartes -------------------------------------------------------------------------------

class Indicateur(Carte):
    """Carte « chiffre clé » : petit titre, grande valeur, ligne de détail colorée."""

    def __init__(self, titre: str):
        super().__init__(marge=16)
        self.ajouter(etiquette(titre, "discret"))
        self.valeur = self.ajouter(etiquette("—", "valeur"))
        self.detail = self.ajouter(etiquette("", "petit", retour_ligne=True))
        self.setMinimumWidth(170)

    def definir(self, valeur: str, detail: str = "", niveau: str = "") -> None:
        self.valeur.setText(valeur)
        self.detail.setText(detail)
        self.detail.setObjectName("petit" if not niveau else "")
        definir_niveau(self.detail, niveau)


# --- Tableaux -----------------------------------------------------------------------------

@dataclass
class Cel:
    """Cellule de tableau : texte affiché, clé de tri, couleur, alignement."""
    texte: str
    tri: object = None
    niveau: str = ""
    droite: bool = False
    aide: str = ""


def cel_euro(montant: float | None) -> Cel:
    return Cel(euro(montant) if montant is not None else "", montant if montant is not None else -1e18, droite=True)


def cel_date(valeur) -> Cel:
    d = en_date(valeur)
    return Cel(date_fr(d) if d else "", d.isoformat() if d else "")


class _Case(QTableWidgetItem):
    def __lt__(self, autre):
        a, b = self.data(Qt.ItemDataRole.UserRole + 1), autre.data(Qt.ItemDataRole.UserRole + 1)
        try:
            return a < b
        except TypeError:
            return str(a) < str(b)


class Tableau(QTableWidget):
    """Tableau en lecture seule : tri par colonne, une ligne = un identifiant."""

    active = Signal(int)           # double-clic ou Entrée sur une ligne
    selection_changee = Signal()

    def __init__(self, colonnes: list[str], etirer: int = 0, largeurs: dict[int, int] | None = None):
        super().__init__(0, len(colonnes))
        self.setHorizontalHeaderLabels(colonnes)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(40)        # lignes aérées
        self.setSortingEnabled(True)
        self.setWordWrap(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        entete = self.horizontalHeader()
        entete.setHighlightSections(False)
        entete.setFont(theme.police(12.5))
        entete.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        entete.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        entete.setSectionResizeMode(etirer, QHeaderView.ResizeMode.Stretch)
        entete.setSortIndicatorShown(True)
        # Aucun tri au départ : les lignes restent dans l'ordre fourni, jusqu'au clic sur un en-tête.
        entete.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        for index, largeur in (largeurs or {}).items():
            self.setColumnWidth(index, largeur)
        self.itemDoubleClicked.connect(lambda item: self._activer(item.row()))
        self.itemSelectionChanged.connect(self.selection_changee)

    def keyPressEvent(self, evenement):
        if evenement.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.currentRow() >= 0:
            self._activer(self.currentRow())
        else:
            super().keyPressEvent(evenement)

    def _activer(self, ligne: int) -> None:
        item = self.item(ligne, 0)
        if item is not None:
            self.active.emit(item.data(Qt.ItemDataRole.UserRole))

    def remplir(self, lignes: list[tuple[int, list]]) -> None:
        """`lignes` : (identifiant, [cellules]) ; une cellule est un texte ou un Cel."""
        garde = self.ident()
        self.setSortingEnabled(False)
        self.setRowCount(len(lignes))
        role_ident, role_tri = int(Qt.ItemDataRole.UserRole), int(Qt.ItemDataRole.UserRole) + 1
        a_droite, poser = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self.setItem
        for r, (ident, cellules) in enumerate(lignes):
            for c, cellule in enumerate(cellules):
                if not isinstance(cellule, Cel):
                    cellule = Cel("" if cellule is None else str(cellule))
                item = _Case(cellule.texte)
                item.setData(role_ident, ident)
                item.setData(role_tri, cellule.tri if cellule.tri is not None else cellule.texte.lower())
                if cellule.droite:
                    item.setTextAlignment(a_droite)
                if cellule.niveau:
                    item.setForeground(theme.couleur(cellule.niveau))
                if cellule.aide:
                    item.setToolTip(cellule.aide)
                poser(r, c, item)
        self.setSortingEnabled(True)
        if garde is not None:
            self.selectionner(garde)

    def selectRow(self, ligne: int) -> None:            # noqa: N802
        if de_droite_a_gauche():                        # celui de Qt n'y trouve pas la première colonne
            self.setCurrentCell(ligne, next(c for c in range(self.columnCount()) if not self.isColumnHidden(c)))
        else:
            super().selectRow(ligne)

    def ident(self) -> int | None:
        """Identifiant de la ligne sélectionnée."""
        ligne = self.currentRow()
        if ligne < 0 or not self.selectedItems():
            return None
        item = self.item(ligne, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def idents(self) -> list[int]:
        """Identifiants de toutes les lignes sélectionnées (sélection multiple : Ctrl + clic, Maj + clic)."""
        lignes = sorted({i.row() for i in self.selectedIndexes()})
        return [self.item(r, 0).data(Qt.ItemDataRole.UserRole) for r in lignes if self.item(r, 0)]

    def selectionner(self, ident: int) -> None:
        for r in range(self.rowCount()):
            if self.item(r, 0) and self.item(r, 0).data(Qt.ItemDataRole.UserRole) == ident:
                self.selectRow(r)
                return


class TableauEntier(Tableau):
    """Petit tableau de chiffres montré en entier : c'est la page qui défile, pas lui."""

    def __init__(self, colonnes: list[str], largeurs: dict[int, int] | None = None):
        super().__init__(colonnes, 0, largeurs)
        self.setObjectName("liste")
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for i in range(1, len(colonnes)):
            self.horizontalHeaderItem(i).setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def remplir(self, lignes) -> None:
        super().remplir(lignes)
        self.setFixedHeight(36 + 40 * len(lignes) + 2)

    def wheelEvent(self, evenement):                    # noqa: N802
        evenement.ignore()


@dataclass
class Rendu:
    """Ce qui est dessiné pour une ligne de liste : une icône, un nom, un détail, et une valeur à droite."""
    icone: str
    nom: str
    detail: str = ""
    droite: str = ""
    niveau: str = ""                 # couleur de la valeur de droite
    note: str = ""                   # petit texte sous la valeur
    part: float | None = None        # jauge (part de garantie qui reste), sous la valeur
    niveau_detail: str = ""


def dessiner_jauge(p: QPainter, r: QRectF, part: float, niveau: str) -> None:
    """Part de garantie qui reste (0 à 1), sur une barre arrondie."""
    rayon = r.height() / 2
    rond(p, r, rayon, "remplissage")
    if part > 0:
        rond(p, QRectF(r.x(), r.y(), max(r.width() * min(part, 1.0), r.height()), r.height()), rayon,
             theme.couleur("orange") if niveau == "orange" else QColor(theme.couleurs["actif"]))


class _DessinLigne(QStyledItemDelegate):
    def paint(self, p, option, index):
        self.parent().dessiner(p, option.rect, index.row())


class Liste(Tableau):
    """Liste de lignes comme sur un Mac. C'est toujours un tableau (mêmes colonnes, même tri), mais chaque ligne est
    dessinée d'un bloc. Un clic ouvre ; « … », le clic droit ou la touche Menu montrent les autres actions."""

    HAUTEUR, TEXTE = 58, 63

    def __init__(self, colonnes: list[str], actions=None):
        super().__init__(colonnes)
        self.setObjectName("lignes")
        self.actions = actions                   # fonction : identifiant -> lignes du menu
        self.rendus: dict[int, Rendu] = {}
        self._survol, self._appui, self._clavier = -1, -1, False
        self._page_suivie = False
        self.horizontalHeader().hide()
        for i in range(1, len(colonnes)):
            self.setColumnHidden(i, True)
        self.verticalHeader().setDefaultSectionSize(self.HAUTEUR)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setItemDelegate(_DessinLigne(self))
        self.itemDoubleClicked.disconnect()
        self.setMouseTracking(True)
        self.setFixedHeight(0)
        self.selection_changee.connect(self._suivre)

    def remplir(self, lignes: list[tuple[int, list]], rendus: dict[int, Rendu] | None = None) -> None:
        self.rendus = rendus or {}
        self._survol = -1
        super().remplir(lignes)
        self.setFixedHeight(self.HAUTEUR * len(lignes))

    def trier(self, colonne: int, decroissant: bool = False) -> None:
        self.horizontalHeader().setSortIndicator(
            colonne, Qt.SortOrder.DescendingOrder if decroissant else Qt.SortOrder.AscendingOrder)

    def _ident_ligne(self, ligne: int) -> int | None:
        item = self.item(ligne, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    # --- souris et clavier ----------------------------------------------------------------

    def _zone_menu(self, ligne: int) -> QRect:
        y = self.rowViewportPosition(ligne)
        return QRect(12 if de_droite_a_gauche() else self.viewport().width() - 42, y + 14, 30, 30)

    def mouseMoveEvent(self, evenement):                # noqa: N802
        ligne = self.rowAt(evenement.position().toPoint().y())
        self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if ligne >= 0 else Qt.CursorShape.ArrowCursor)
        self._survol = ligne
        self.viewport().update()

    def leaveEvent(self, evenement):                    # noqa: N802
        self._survol = -1
        self.viewport().update()
        super().leaveEvent(evenement)

    def showEvent(self, evenement):                     # noqa: N802
        super().showEvent(evenement)
        zone = None if self._page_suivie else self._page_qui_defile()
        if zone is not None:
            self._page_suivie = True
            zone.verticalScrollBar().valueChanged.connect(self._sous_la_souris)

    def _sous_la_souris(self) -> None:
        """La page défile et la souris ne bouge pas : la ligne grisée est celle qui est arrivée sous la souris."""
        if not self.isVisible():
            return
        vue = self.viewport()
        point = vue.mapFromGlobal(QCursor.pos())
        ligne = self.rowAt(point.y()) if vue.visibleRegion().contains(point) else -1
        if ligne != self._survol:
            self._survol = ligne
            vue.update()

    def mousePressEvent(self, evenement):               # noqa: N802
        self._clavier = False
        self._appui = self.rowAt(evenement.position().toPoint().y())
        super().mousePressEvent(evenement)

    def mouseReleaseEvent(self, evenement):             # noqa: N802
        super().mouseReleaseEvent(evenement)
        point = evenement.position().toPoint()
        ligne, self._appui = self._appui, -1
        if evenement.button() != Qt.MouseButton.LeftButton or ligne < 0 or self.rowAt(point.y()) != ligne:
            return
        if self.actions and self._zone_menu(ligne).adjusted(-12, -10, 12, 10).contains(point):
            self.menu(ligne)
        else:
            ident = self._ident_ligne(ligne)
            QTimer.singleShot(0, self, lambda: self.active.emit(ident))

    def mouseDoubleClickEvent(self, evenement):         # noqa: N802
        evenement.accept()

    def contextMenuEvent(self, evenement):              # noqa: N802
        point = evenement.pos()
        ligne = self.rowAt(point.y()) if evenement.reason() == evenement.Reason.Mouse else self.currentRow()
        if ligne >= 0:
            self.selectRow(ligne)
            self.menu(ligne, point if evenement.reason() == evenement.Reason.Mouse else None)

    def menu(self, ligne: int, point=None) -> MenuFlou | None:
        ident = self._ident_ligne(ligne)
        if self.actions is None or ident is None:
            return None
        self.selectRow(ligne)
        place = QRect(point, point) if point is not None else self._zone_menu(ligne)
        return MenuFlou.montrer(self.viewport(), self.actions(ident), place=place, a_droite=point is None)

    def keyPressEvent(self, evenement):                 # noqa: N802
        self._clavier = True
        super().keyPressEvent(evenement)

    def focusInEvent(self, evenement):                  # noqa: N802
        self._clavier = au_clavier(evenement)
        super().focusInEvent(evenement)
        if self._clavier and self.currentRow() < 0 and self.rowCount():
            self.selectRow(0)

    def _page_qui_defile(self) -> QScrollArea | None:
        zone = self.parentWidget()
        while zone is not None and not isinstance(zone, QScrollArea):
            zone = zone.parentWidget()
        return zone

    def _suivre(self) -> None:
        """La ligne choisie au clavier reste visible dans la page qui défile."""
        zone = self._page_qui_defile()
        if zone is not None and self._clavier and self.currentRow() >= 0:
            y = self.mapTo(zone.widget(), QPoint(0, self.rowViewportPosition(self.currentRow()))).y()
            zone.ensureVisible(0, y + self.HAUTEUR // 2, 0, self.HAUTEUR + 20)
        self.viewport().update()

    def wheelEvent(self, evenement):                    # noqa: N802
        evenement.ignore()                       # c'est la page qui défile

    # --- dessin ---------------------------------------------------------------------------

    def dessiner(self, p: QPainter, place: QRect, ligne: int) -> None:
        ident = self._ident_ligne(ligne)
        d = self.rendus.get(ident) or Rendu("boite", self.item(ligne, 0).text())
        r, x0 = QRectF(place), self.TEXTE
        p.save()
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        miroir(p, r)
        if ligne:
            p.fillRect(QRectF(x0, r.y(), r.width() - x0, 1), QColor(theme.couleurs["bord"]))
        if ligne in (self._survol, self._appui) or self.selectionModel().isRowSelected(ligne):
            rond(p, r.adjusted(4, 4, -4, -3), 10, "remplissage")
        if self.hasFocus() and self._clavier and ligne == self.currentRow():
            anneau(p, r.adjusted(4, 4, -4, -3), 10)
        rond(p, QRectF(12, r.y() + 10, 38, 38), 9, "remplissage")
        dessiner_icone(p, d.icone, 21, r.y() + 19, 20)
        droite = r.right() - 16
        if self.actions:
            zone = QRectF(r.right() - 42, r.y() + 14, 30, 30)
            souris = self.viewport().mapFromGlobal(QCursor.pos())
            if ligne == self._survol and self._zone_menu(ligne).contains(souris):
                rond(p, zone, 8, "remplissage")
            dessiner_icone(p, "points", zone.x() + 6, zone.y() + 6, 18)
            droite = zone.x() - 8
        large = 0.0
        if d.droite or d.part is not None:
            maxi = r.width() * 0.42
            zone = QRectF(droite - maxi, r.y(), maxi, r.height())
            if d.part is not None:
                large = max(ecrire(p, QRectF(zone.x(), r.y() + 11, maxi, 20), d.droite, theme.police(14), d.niveau or
                                   "texte", Qt.AlignmentFlag.AlignRight), 96.0)
                dessiner_jauge(p, QRectF(droite - 96, r.y() + 38, 96, 4), d.part, d.niveau)
            elif d.note:
                large = ecrire(p, QRectF(zone.x(), r.y() + 10, maxi, 20), d.droite, theme.police(14), d.niveau or
                               "texte", Qt.AlignmentFlag.AlignRight)
                large = max(large, ecrire(p, QRectF(zone.x(), r.y() + 30, maxi, 18), d.note, theme.police(12.5),
                                          "secondaire", Qt.AlignmentFlag.AlignRight))
            else:
                large = ecrire(p, zone, d.droite, theme.police(14), d.niveau or "texte", Qt.AlignmentFlag.AlignRight)
        reste = droite - x0 - (large + 18 if large else 0)
        if d.detail:
            ecrire(p, QRectF(x0, r.y() + 10, reste, 20), d.nom, theme.police(14))
            ecrire(p, QRectF(x0, r.y() + 30, reste, 18), d.detail, theme.police(12.5), d.niveau_detail or "secondaire")
        else:
            ecrire(p, QRectF(x0, r.y(), reste, r.height()), d.nom, theme.police(14))
        p.restore()


def carte_liste(liste: QWidget, titre: str = "", lien: tuple[str, object] | None = None) -> Carte:
    """La carte qui contient une liste de lignes, avec son titre au-dessus."""
    carte = Carte(titre, 0, lien)
    carte.corps.setContentsMargins(0, 0, 0, 0)
    carte.ajouter(liste)
    return carte


# --- Champs de saisie ---------------------------------------------------------------------

class ChampMontant(QLineEdit):
    """Montant en euros ; accepte « 12,5 », « 12.50 », « 1 299 € ». Vide = pas de montant."""

    def __init__(self, valeur: float | None = None, indication: str = ""):
        super().__init__()
        self.setPlaceholderText(indication or decimal(0.0))
        self.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.setMaxLength(14)
        self.setMaximumWidth(140)
        self.definir(valeur)
        self.editingFinished.connect(lambda: self.definir(self.valeur()))

    def valeur(self) -> float | None:
        return lire_saisie(self.text())

    def definir(self, valeur: float | None) -> None:
        self.setText(decimal(valeur))


class ChampEntier(QLineEdit):
    def __init__(self, valeur: int | None = None, indication: str = ""):
        super().__init__()
        self.setPlaceholderText(indication)
        self.setMaxLength(6)
        self.setMaximumWidth(100)
        self.definir(valeur)

    def valeur(self) -> int | None:
        chiffres = "".join(c for c in self.text() if c.isdigit())
        return int(chiffres) if chiffres else None

    def definir(self, valeur: int | None) -> None:
        self.setText("" if valeur is None else str(valeur))


class Calendrier(QCalendarWidget):
    """Calendrier avec le jour choisi en pastille ronde."""

    def __init__(self):
        super().__init__()
        self.setLocale(QLocale(region()))      # mois et jours dans la langue de l'appli

    def paintCell(self, p, r, jour) -> None:            # noqa: N802
        choisi = jour == self.selectedDate()
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(r, theme.couleur("carte"))
        if choisi:
            cote = min(r.width(), r.height()) - 1
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(theme.couleur("accent"))
            p.drawEllipse(QRectF(r.center().x() + 0.5 - cote / 2, r.center().y() + 0.5 - cote / 2, cote, cote))
        dans_le_mois = jour.month() == self.monthShown()
        p.setPen(theme.couleur("sur_accent" if choisi else "texte" if dans_le_mois else "desactive"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, str(jour.day()))
        p.restore()


class ChampDate(QWidget):
    """Date avec calendrier, qui peut rester vide (bouton ✕ pour effacer)."""

    changee = Signal()
    _VIDE = QDate(1900, 1, 1)

    def __init__(self, valeur=None):
        super().__init__()
        self.edition = QDateEdit()
        self.edition.setButtonSymbols(QDateEdit.ButtonSymbols.NoButtons)
        if de_droite_a_gauche():                               # sinon Qt écrit l'année en premier
            self.edition.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            self.edition.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.edition.setLocale(QLocale.c())                    # des chiffres, dans toutes les langues
        self.edition.setDisplayFormat("dd/MM/yyyy")
        self.edition.setMinimumDate(self._VIDE)
        self.edition.setSpecialValueText("—")
        self.edition.setFixedWidth(112)
        self.edition.lineEdit().setTextMargins(*((0, 0, 10, 0) if de_droite_a_gauche() else (10, 0, 0, 0)))
        self.edition.dateChanged.connect(lambda _: self.changee.emit())
        self.b_calendrier = BoutonIcone("calendrier", tr("Choisir dans le calendrier"), self.ouvrir_calendrier, 32, 17)
        disposition = rangee(self.edition, self.b_calendrier, espace=4)
        self.setLayout(disposition)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.definir(valeur)

    def ouvrir_calendrier(self) -> Bulle:
        """Le calendrier, dans une bulle au-dessus de la fenêtre, avec « Aujourd'hui » et « Effacer »."""
        contenu, calendrier = QWidget(), Calendrier()
        calendrier.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        calendrier.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        calendrier.setHorizontalHeaderFormat(QCalendarWidget.HorizontalHeaderFormat.ShortDayNames)
        normal = QTextCharFormat()
        normal.setForeground(theme.couleur("texte"))
        for jour in (Qt.DayOfWeek.Saturday, Qt.DayOfWeek.Sunday):
            calendrier.setWeekdayTextFormat(jour, normal)
        for nom, icone in (("qt_calendar_prevmonth", "gauche"), ("qt_calendar_nextmonth", "droite")):
            fleche = calendrier.findChild(QToolButton, nom)
            fleche.setIcon(QIcon(image_icone(icone, 16, "texte", 1.8, self.devicePixelRatioF())))
        calendrier.setSelectedDate(QDate.currentDate() if self.valeur() is None else self.edition.date())
        calendrier.setMinimumSize(300, 230)
        self._bulle = None

        def choisir(valeur) -> None:
            self._bulle.fermer()
            self.definir(valeur)
        calendrier.clicked.connect(lambda d: choisir(d.toPython()))
        calendrier.activated.connect(lambda d: choisir(d.toPython()))
        contenu.setLayout(colonne(calendrier, rangee(
            bouton(tr("Aujourd'hui"), lambda: choisir(date.today()), lien=True), None,
            bouton(tr("Effacer la date"), lambda: choisir(None), lien=True)), espace=4))
        self._bulle = Bulle(self, contenu, a_droite=True)
        self._bulle.ouvrir()
        calendrier.setFocus()
        return self._bulle

    def valeur(self) -> str | None:
        """Date au format AAAA-MM-JJ, ou None si le champ est vide."""
        d = self.edition.date()
        return None if d == self._VIDE else d.toString("yyyy-MM-dd")

    def definir(self, valeur) -> None:
        d = en_date(valeur)
        self.edition.setDate(QDate(d.year, d.month, d.day) if d else self._VIDE)


class ChampChoix(QComboBox):
    """Liste déroulante de (valeur, libellé)."""

    def __init__(self, choix: list[tuple], valeur=None, modifiable: bool = False):
        super().__init__()
        self.setEditable(modifiable)
        self.definir_choix(choix)
        self.definir(valeur)
        self.setMinimumWidth(110)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.setMaximumWidth(320)

    def showPopup(self) -> None:                        # noqa: N802
        """La liste s'ouvre dans la fenêtre, comme tous les menus de l'appli."""
        MenuFlou.montrer(self, [Entree(self.itemText(i) or tr("Aucun"), lambda i=i: self._choisir(i), i == self.currentIndex())
                                for i in range(self.count())], a_droite=True, largeur=max(200, self.width()))

    def _choisir(self, index: int) -> None:
        self.setCurrentIndex(index)
        self.activated.emit(index)

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        if self.isEditable() and not self.lineEdit().hasFocus():
            self.lineEdit().setCursorPosition(0)        # montre le début du nom, pas la fin

    def paintEvent(self, evenement):                    # noqa: N802
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        q = QStylePainter(self)
        q.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        q.end()
        p = peintre(self)
        miroir(p, self.rect())
        if not self.isEditable():                       # un texte trop long finit par « … » au lieu d'être coupé net
            ecrire(p, QRectF(11, 0, self.width() - 37, self.height()), self.currentText(), self.font(),
                   "texte" if self.isEnabled() else "desactive")
        dessiner_icone(p, "choix", self.width() - 22, (self.height() - 15) / 2, 15, "secondaire", 1.9)
        p.end()

    def definir_choix(self, choix: list[tuple]) -> None:
        """Remplace la liste en gardant le choix en cours, sans émettre de signal de changement."""
        actuelle = self.valeur() if self.count() else None
        self.blockSignals(True)
        self.clear()
        for valeur, libelle in choix:
            self.addItem(libelle, valeur)
        if actuelle is not None:
            self.definir(actuelle)
        self.blockSignals(False)

    def valeur(self):
        if self.isEditable():
            texte = self.currentText().strip()
            index = self.findText(texte, Qt.MatchFlag.MatchFixedString)
            return self.itemData(index) if index >= 0 else texte
        return self.currentData()

    def definir(self, valeur) -> None:
        index = self.findData(valeur)
        if index >= 0:
            self.setCurrentIndex(index)
        elif self.isEditable():
            self.setEditText("" if valeur is None else str(valeur))
        elif self.count():
            self.setCurrentIndex(0)

    def wheelEvent(self, evenement):
        # La molette ne doit pas changer une valeur par accident en faisant défiler la page.
        evenement.ignore()


# --- Formulaire générique -----------------------------------------------------------------

@dataclass
class Champ:
    cle: str
    libelle: str
    type: str = "texte"       # texte, long, montant, entier, date, heure, choix, choix_libre, case
    choix: list | None = None
    aide: str = ""
    obligatoire: bool = False


class Formulaire(Panneau):
    """Formulaire construit à partir d'une liste de champs, affiché dans un panneau latéral."""

    def __init__(self, parent: QWidget, titre: str, champs: list[Champ], valeurs: dict | None = None,
                 texte_bouton: str = tr("Enregistrer"), introduction: str = "", largeur: int = 460):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.setMinimumWidth(largeur)
        self.champs = champs
        self.widgets: dict[str, QWidget] = {}
        valeurs = valeurs or {}
        grille = Groupe()
        for champ in champs:
            widget = self._creer(champ, valeurs.get(champ.cle))
            self.widgets[champ.cle] = widget
            grille.addRow("" if champ.type == "case" else champ.libelle + (" *" if champ.obligatoire else ""), widget,
                          aide="" if champ.type == "case" else champ.aide)
        self.message = etiquette("", niveau="rouge", retour_ligne=True)
        self.message.hide()
        self.b_valider = bouton(texte_bouton, self._valider, principal=True)
        contenu = colonne(espace=14)
        contenu.setContentsMargins(22, 4, 22, 20)
        if introduction:
            contenu.addWidget(etiquette(introduction, "discret", retour_ligne=True))
        contenu.addWidget(grille)
        contenu.addWidget(self.message)
        contenu.addStretch(1)
        contenu.addLayout(rangee(None, bouton(tr("Annuler"), self.reject), self.b_valider))
        self.setLayout(contenu)

    @staticmethod
    def _creer(champ: Champ, valeur) -> QWidget:
        if champ.type == "long":
            w = QPlainTextEdit(valeur or "")
            w.setMinimumHeight(80)
            w.setMaximumHeight(140)
            w.setTabChangesFocus(True)
            return w
        if champ.type == "montant":
            return ChampMontant(valeur)
        if champ.type == "entier":
            return ChampEntier(valeur)
        if champ.type == "date":
            return ChampDate(valeur)
        if champ.type == "heure":
            w = QTimeEdit()
            w.setDisplayFormat("HH:mm")
            w.setButtonSymbols(QTimeEdit.ButtonSymbols.NoButtons)
            w.setMaximumWidth(80)
            w.setTime(QTime.fromString(valeur or "09:00", "HH:mm"))
            return w
        if champ.type in ("choix", "choix_libre"):
            return ChampChoix(champ.choix or [], valeur, modifiable=champ.type == "choix_libre")
        if champ.type == "case":
            w = Interrupteur(champ.libelle, champ.aide)
            w.setChecked(bool(valeur))
            return w
        return QLineEdit("" if valeur is None else str(valeur))

    def valeur(self, cle: str):
        w = self.widgets[cle]
        if isinstance(w, QPlainTextEdit):
            return w.toPlainText().strip()
        if isinstance(w, (ChampMontant, ChampEntier, ChampDate, ChampChoix)):
            return w.valeur()
        if isinstance(w, QTimeEdit):
            return w.time().toString("HH:mm")
        if isinstance(w, QCheckBox):
            return w.isChecked()
        return w.text().strip()

    def valeurs(self) -> dict:
        return {champ.cle: self.valeur(champ.cle) for champ in self.champs}

    def controler(self, valeurs: dict) -> str:
        """À redéfinir : renvoie un message d'erreur, ou une chaîne vide si tout va bien."""
        return ""

    def _valider(self) -> None:
        valeurs = self.valeurs()
        manquants = [c.libelle for c in self.champs if c.obligatoire and valeurs[c.cle] in (None, "")]
        erreur = tr("À remplir : {0}.", ', '.join(manquants)) if manquants else self.controler(valeurs)
        if erreur:
            self.message.setText(erreur)
            self.message.show()
            return
        self.accept()

    @classmethod
    def demander(cls, parent, titre, champs, valeurs=None, **options) -> dict | None:
        """Affiche le formulaire et renvoie les valeurs saisies, ou None si annulé."""
        dialogue = cls(parent, titre, champs, valeurs, **options)
        try:
            if dialogue.exec() == Panneau.Accepted:
                return dialogue.valeurs()
            return None
        finally:
            dialogue.deleteLater()


# --- Page de base -------------------------------------------------------------------------

class Page(QWidget):
    """Page du menu : se met à jour quand elle est affichée et que les données ont changé."""

    titre = ""
    sous_titre = ""
    montrer_titre = True               # l'Accueil construit le sien (avec la recherche)

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.db = ctx.db
        self._a_jour = False
        self.fond = Fond(centre=True, haut=56, bas=40)
        self.disposition = colonne(espace=18)
        self.fond.setLayout(self.disposition)
        self.defilement = Defilement(self.fond, "page")
        self.setLayout(colonne(self.defilement, espace=0))
        self.b_chercher = BoutonIcone("loupe", tr("Rechercher un achat"), self._vers_recherche)
        self.b_ajouter = BoutonIcone("plus", tr("Ajouter"), self._menu_ajouter)
        self.l_titre = etiquette(self.titre, "titre")
        self.l_sous_titre = etiquette(self.sous_titre, "discret", retour_ligne=True)
        self.l_sous_titre.setVisible(bool(self.sous_titre))
        self.entete = rangee(colonne(self.l_titre, self.l_sous_titre, espace=4), None, espace=8)
        self.entete.setStretch(0, 1)
        if self.montrer_titre:
            self.disposition.addLayout(self.entete)
        self.construire()
        if self.montrer_titre:
            self.entete.addWidget(self.b_chercher, 0, Qt.AlignmentFlag.AlignTop)
            self.entete.addWidget(self.b_ajouter, 0, Qt.AlignmentFlag.AlignTop)
        self.disposition.addStretch(1)
        ctx.modifie.connect(self.perimer)

    def _vers_recherche(self) -> None:
        fenetre = self.window()
        if hasattr(fenetre, "chercher"):
            fenetre.chercher()

    def _menu_ajouter(self) -> None:
        fenetre = self.window()
        if hasattr(fenetre, "ajouter_achat"):
            MenuFlou.montrer(self.b_ajouter, [Entree(tr("Ajouter un achat"), fenetre.ajouter_achat),
                                              Entree(tr("Ajouter une facture"), fenetre.ajouter_facture)], a_droite=True)

    def sous_titrer(self, texte: str) -> None:
        self.l_sous_titre.setText(texte)
        self.l_sous_titre.setVisible(bool(texte))

    def construire(self) -> None:
        raise NotImplementedError

    def rafraichir(self) -> None:
        raise NotImplementedError

    def action_entete(self, *boutons: QWidget) -> None:
        for b in boutons:
            self.entete.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)

    def perimer(self) -> None:
        self._a_jour = False
        if self.isVisible():
            self._mettre_a_jour()

    def showEvent(self, evenement):
        super().showEvent(evenement)
        if not self._a_jour:
            self._mettre_a_jour()

    def _mettre_a_jour(self) -> None:
        self._a_jour = True
        self.rafraichir()


def zone_defilante(contenu: QWidget) -> Defilement:
    """Met un contenu dans une zone qui défile de haut en bas ; rien n'y est jamais coupé en largeur."""
    if isinstance(contenu, Fond):
        return Defilement(contenu)
    fond = Fond()
    fond.setLayout(colonne(contenu, espace=0))
    return Defilement(fond)


# --- Graphiques ---------------------------------------------------------------------------

class GraphiqueBarres(QWidget):
    """Barres verticales (dépenses par mois), avec une série de comparaison en retrait."""

    def __init__(self, hauteur: int = 230):
        super().__init__()
        self.setMinimumHeight(hauteur)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMouseTracking(True)
        self.etiquettes: list[str] = []
        self.valeurs: list[float] = []
        self.comparaison: list[float] | None = None
        self.legende = ("", "")
        self.surligne: int | None = None
        self.avance = 1.0                  # les barres montent au lancement de l'appli
        self._zones: list[tuple[QRectF, str]] = []

    def definir(self, etiquettes: list[str], valeurs: list[float], comparaison: list[float] | None = None,
                legende: tuple[str, str] = ("", ""), surligne: int | None = None) -> None:
        self.etiquettes, self.valeurs, self.comparaison = etiquettes, valeurs, comparaison
        self.legende, self.surligne = legende, surligne
        self.update()

    def entree(self) -> None:
        """Lancement de l'appli : les barres montent."""
        def pas(k: float) -> None:
            self.avance = mouvement.etape(k, 0.1, 0.6)
            self.update()
        mouvement.animer(self, 1000, pas, courbe=mouvement.LINEAIRE)

    def paintEvent(self, _):
        p = peintre(self)
        miroir(p, self.rect())
        largeur, hauteur = self.width(), self.height()
        gauche, droite, haut, bas = 58, 4, 32 if any(self.legende) else 10, 28
        zone_l, zone_h = largeur - gauche - droite, hauteur - haut - bas
        self._zones = []
        if not self.valeurs or zone_l <= 0 or zone_h <= 0:
            return
        maxi = max(self.valeurs + (self.comparaison or [0]) + [0])
        echelle = _echelle_ronde(maxi)
        petit, a_droite = theme.police(12.5), Qt.AlignmentFlag.AlignRight
        for i in range(5):                                      # lignes horizontales et graduations
            y = haut + zone_h - zone_h * i / 4
            p.fillRect(QRectF(gauche, y, zone_l, 1), QColor(theme.couleurs["bord"]))
            ecrire(p, QRectF(0, y - 9, gauche - 10, 18), euro(echelle * i / 4, decimales=False), petit, "secondaire",
                   a_droite)
        x = largeur - droite
        for texte, couleur in ((self.legende[1], "remplissage_fort"), (self.legende[0], "accent")):
            if texte:
                x -= ecrire(p, QRectF(x - 120, 0, 120, 18), texte, petit, "secondaire", a_droite) + 16
                rond(p, QRectF(x, 4, 10, 10), 3, couleur)
                x -= 18
        pas = zone_l / len(self.valeurs)
        barre = min(12.0 if self.comparaison else 18.0, pas * (0.34 if self.comparaison else 0.45))
        base = haut + zone_h
        for i, valeur in enumerate(self.valeurs):
            centre = gauche + pas * (i + 0.5)
            series = [(valeur, centre + 1 if self.comparaison else centre - barre / 2, "accent")]
            if self.comparaison:
                series.insert(0, (self.comparaison[i], centre - barre - 1, "remplissage_fort"))
            for montant, gauche_barre, couleur in series:
                h = zone_h * self.avance * montant / echelle if echelle else 0
                if h > 0:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(theme.couleurs[couleur]))
                    h = max(h, 2.5)
                    _barre(p, QRectF(gauche_barre, base - h, barre, h))
            courant = i == self.surligne
            ecrire(p, QRectF(centre - pas / 2 - 4, base + 8, pas + 8, 18), self.etiquettes[i],
                   theme.police(12.5, 500) if courant else petit, "texte" if courant else "secondaire",
                   Qt.AlignmentFlag.AlignHCenter)
            aide = f"{self.etiquettes[i]} : {euro(valeur)}"
            if self.comparaison:
                aide += f"\n{self.legende[1] or tr('Avant')} : {euro(self.comparaison[i])}"
            self._zones.append((QRectF(centre - pas / 2, haut, pas, zone_h + bas), aide))
        p.end()

    def mouseMoveEvent(self, evenement):
        x, y = evenement.position().x(), evenement.position().y()
        for zone, aide in self._zones:
            if zone.contains(self.width() - x if de_droite_a_gauche() else x, y):
                self.setToolTip(aide)
                return
        self.setToolTip("")


def _barre(p: QPainter, r: QRectF) -> None:
    """Barre aux coins arrondis en haut, posée bien à plat sur l'axe."""
    if r.height() <= 0:
        return
    rayon = min(3.0, r.height() / 2)
    p.save()
    p.setClipRect(r)
    p.drawRoundedRect(r.adjusted(0, 0, 0, rayon), rayon, rayon)
    p.restore()


def _echelle_ronde(maxi: float) -> float:
    """Arrondit le haut de l'axe à une valeur lisible (50, 100, 200, 500...)."""
    if maxi <= 0:
        return 100.0
    puissance = 10 ** (len(str(int(maxi))) - 1)
    for facteur in (1, 2, 4, 5, 8, 10):
        if maxi <= facteur * puissance:
            return float(facteur * puissance)
    return float(10 * puissance)


class Repartition(QWidget):
    """Liste « libellé — barre — montant » (dépenses par catégorie ou par magasin)."""

    def __init__(self, maximum_lignes: int = 8):
        super().__init__()
        self.maximum_lignes = maximum_lignes
        self.donnees: list[tuple[str, float]] = []
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(40)

    def definir(self, donnees: list[tuple[str, float]]) -> None:
        visibles = donnees[:self.maximum_lignes]
        if len(donnees) > self.maximum_lignes:
            visibles[-1] = (tr("Autres"), round(sum(v for _, v in donnees[self.maximum_lignes - 1:]), 2))
        self.donnees = visibles
        self.setFixedHeight(max(40, 34 * len(visibles)))
        self.update()

    def paintEvent(self, _):
        p = peintre(self)
        miroir(p, self.rect())
        if not self.donnees:
            ecrire(p, QRectF(self.rect()), tr("Aucune dépense."), theme.police(14), "secondaire")
            p.end()
            return
        maxi = max(v for _, v in self.donnees) or 1
        largeur = self.width()
        l_nom, l_montant = min(200, int(largeur * 0.34)), 100
        l_barre = max(20, largeur - l_nom - l_montant - 16)
        for i, (nom, valeur) in enumerate(self.donnees):
            y = i * 34
            ecrire(p, QRectF(0, y, l_nom - 6, 34), nom, theme.police(14))
            rond(p, QRectF(l_nom + 8, y + 14, l_barre, 6), 3, "remplissage")
            rond(p, QRectF(l_nom + 8, y + 14, max(6.0, l_barre * max(0.0, valeur) / maxi), 6), 3, "accent")
            ecrire(p, QRectF(largeur - l_montant, y, l_montant, 34), euro(valeur), theme.police(14), "texte",
                   Qt.AlignmentFlag.AlignRight)
        p.end()


class BarreBudget(QWidget):
    """Ligne de budget : nom, barre de progression, « dépensé / budget »."""

    def __init__(self, etat: dict):
        super().__init__()
        barre = QProgressBar()
        barre.setRange(0, 100)
        barre.setValue(int(min(100, etat["pct"])))
        barre.setTextVisible(False)
        barre.setProperty("niveau", etat["niveau"])
        niveau = {"alerte": "orange", "depasse": "rouge"}.get(etat["niveau"], "")
        texte = tr("{0} sur {1} ({2} %)", euro(etat['depense']), euro(etat['budget']), f"{etat['pct']:.0f}")
        if etat["niveau"] == "depasse":
            texte += tr(" — dépassé")
        elif etat["niveau"] == "alerte":
            texte += tr(" — bientôt atteint")
        nom = etiquette(etat["nom"])
        nom.setMinimumWidth(170)
        self.setLayout(rangee(nom, barre, etiquette(texte, "petit" if not niveau else "", niveau)))
        self.layout().setStretch(1, 1)
