"""Tout dans la fenêtre principale : panneaux, questions de confirmation, messages discrets, rappels.

L'appli n'ouvre aucune fenêtre par-dessus elle-même. Ce qui était une boîte de dialogue devient un `Panneau` :
- « latéral » (nom gardé, il date d'un ancien style) : une feuille arrondie au milieu de la page, sur un voile ;
- « page » : il occupe toute la zone des pages (écran de vérification d'une facture), avec « Retour ».

Un panneau garde l'interface des anciennes boîtes de dialogue (`exec`, `accept`, `reject`,
`finished`) : le code qui les ouvrait n'a presque pas changé. Pendant qu'un panneau attend une
réponse, le reste de l'appli reste utilisable (menu compris) ; il réapparaît quand on revient sur
la page d'où il a été ouvert. Échap ferme le panneau du dessus.

Les confirmations sont de petites feuilles au milieu de la fenêtre. Les messages courts sont des pastilles en bas au
centre ; ceux qui proposent une action, ou qui sont longs, sont de petites cartes en bas à droite.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime

from PySide6.QtCore import QEventLoop, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from . import mouvement, theme
from .controles import (Bouton, BoutonIcone, Flottant, Fond, Icone, dessiner_ombre, ecrire, elements, flouter, peintre,
                        rond)
from ..langues import de_droite_a_gauche, defaire, revenir, tr

_hote: "Hote | None" = None
HISTORIQUE_MAX = 300
MARGE_PANNEAU, RAYON_PANNEAU = 30, 16


def hote() -> "Hote | None":
    """L'hôte de la fenêtre principale (None tant qu'elle n'existe pas, par exemple dans certains tests)."""
    return _hote


def _etiquette(texte: str, nom: str = "", retour_ligne: bool = True) -> QLabel:
    label = QLabel(texte)
    if nom:
        label.setObjectName(nom)
        label.setFont(theme.police_du_texte(nom))
    label.setWordWrap(retour_ligne)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


class _Titre(QLabel):
    """Titre d'un panneau : un nom trop long finit par « … » au lieu d'élargir le panneau."""

    def __init__(self):
        super().__init__("")
        self.setObjectName("titre2")
        self.setFont(theme.police(17, 600))

    def setText(self, texte: str) -> None:              # noqa: N802
        super().setText(texte)
        self.setToolTip(texte if len(texte) > 40 else "")

    def minimumSizeHint(self) -> QSize:                 # noqa: N802
        return QSize(60, super().minimumSizeHint().height())

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        ecrire(p, QRectF(self.rect()), self.text(), self.font())
        p.end()


def _bouton(texte: str, action=None, principal: bool = False) -> Bouton:
    b = Bouton(texte)
    if principal:
        b.setProperty("principal", True)
    if action:
        b.clicked.connect(lambda _=False: action())
    return b


# --- Panneau : remplace les boîtes de dialogue ---------------------------------------------

class Panneau(Fond):
    """Remplaçant d'une boîte de dialogue, affiché DANS la fenêtre principale."""

    Accepted, Rejected = 1, 0
    finished = Signal(int)
    accepted = Signal()
    rejected = Signal()
    mode = "lateral"                  # « lateral » ou « page »
    passager = False                  # simple question (choix d'un fichier) : fermée quand on change de page

    def __init__(self, parent: QWidget | None = None):
        super().__init__()
        self.setObjectName("panneau")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setProperty("mode", self.mode)
        self._titre = ""
        self._largeur, self._hauteur = 560, 0
        self._resultat = Panneau.Rejected
        self._boucle: QEventLoop | None = None
        self._ouvert = False
        self.page = ""                # page du menu d'où il a été ouvert
        self.entete = QWidget(self)
        self.entete.setObjectName("entetePanneau")
        self.libelle_titre = _Titre()
        self.b_retour = BoutonIcone("gauche", revenir(), self.reject, taille=17, epaisseur=1.8)
        self.b_fermer = BoutonIcone("croix", tr("Fermer (Échap)"), self.reject, cote=30, taille=15, fond=True)
        ligne = QHBoxLayout(self.entete)
        if self.mode == "lateral":
            ligne.setContentsMargins(22, 16, 16, 12)
        else:
            ligne.setContentsMargins(16, 12, 150, 8)          # place des boutons de la fenêtre, en haut à droite
        ligne.addWidget(self.b_retour)
        ligne.addWidget(self.libelle_titre, 1)
        ligne.addWidget(self.b_fermer)
        self.b_retour.setVisible(self.mode == "page")
        self.b_fermer.setVisible(self.mode != "page")
        self.contenu = QWidget(self)
        self._disposition = QVBoxLayout(self)
        self._disposition.setContentsMargins(0, 0, 0, 0)
        self._disposition.setSpacing(0)
        self._disposition.addWidget(self.entete)
        self._disposition.addWidget(self.contenu, 1)
        self.hide()

    # -- ce que faisaient les boîtes de dialogue --

    def setLayout(self, disposition) -> None:          # noqa: N802 - même nom que Qt
        self.contenu.setLayout(disposition)

    def layout(self):
        return self.contenu.layout()

    def setWindowTitle(self, titre: str) -> None:      # noqa: N802
        self._titre = titre
        self.libelle_titre.setText(titre)
        super().setWindowTitle(titre)

    def windowTitle(self) -> str:                       # noqa: N802
        return self._titre

    def setMinimumWidth(self, largeur: int) -> None:    # noqa: N802 - largeur souhaitée du panneau
        self._largeur = max(self._largeur, largeur)

    def setMinimumSize(self, largeur: int, hauteur: int = 0) -> None:   # noqa: N802
        self._largeur, self._hauteur = max(self._largeur, largeur), max(self._hauteur, hauteur)

    def resize(self, largeur, hauteur=None) -> None:
        if isinstance(largeur, int):
            self._largeur = max(self._largeur, largeur)

    def setWindowFlag(self, *_) -> None:                # noqa: N802
        pass

    def largeur_souhaitee(self) -> int:
        return self._largeur

    def hauteur_souhaitee(self, largeur: int) -> int:
        """Hauteur de tout le contenu, ou plus si le panneau l'a demandé."""
        disposition = self._disposition
        disposition.activate()
        hauteur = disposition.totalHeightForWidth(largeur) if disposition.hasHeightForWidth() else 0
        return max(hauteur, disposition.totalSizeHint().height(), self._hauteur)

    def minimumSizeHint(self) -> QSize:                 # noqa: N802
        return self._disposition.totalMinimumSize()

    def ajuster(self) -> None:
        """La feuille suit la hauteur de son contenu (un bloc déplié, un message d'erreur...)."""
        h = hote()
        if self._ouvert and h is not None and self.mode == "lateral":
            h.placer()

    def result(self) -> int:
        return self._resultat

    def ouvert(self) -> bool:
        return self._ouvert

    def exec(self) -> int:
        """Affiche le panneau dans la fenêtre et attend « Valider » ou « Fermer » (sans nouvelle fenêtre)."""
        self.ouvrir()
        if self._ouvert:
            self._boucle = QEventLoop()
            self._boucle.exec()
            self._boucle = None
        return self._resultat

    def show(self) -> None:
        """Sécurité : un panneau montré sans place dans la fenêtre ne devient jamais une fenêtre séparée."""
        if self.parent() is None and hote() is not None and not self._ouvert:
            self.ouvrir()
        elif self.parent() is not None:
            super().show()

    def ouvrir(self) -> None:
        """Affiche le panneau sans attendre (visionneuse, historique des messages...)."""
        self._resultat = Panneau.Rejected
        h = hote()
        if h is None:
            return                        # pas de fenêtre principale (certains tests) : rien à afficher
        self._ouvert = True
        h.empiler(self)

    def done(self, code: int) -> None:
        if not self._ouvert and self._boucle is None:
            self._resultat = code
            self.finished.emit(code)
            return
        self._resultat = code
        self._ouvert = False
        h = hote()
        if h is not None:
            h.retirer(self)
        self.hide()
        self.finished.emit(code)
        (self.accepted if code == Panneau.Accepted else self.rejected).emit()
        if self._boucle is not None:
            self._boucle.quit()

    def accept(self) -> None:
        self.done(Panneau.Accepted)

    def reject(self) -> None:
        self.done(Panneau.Rejected)

    def close(self) -> bool:
        if self._ouvert or self._boucle is not None:
            self.reject()
        else:
            self.hide()
        return True

    def paintEvent(self, evenement):                    # noqa: N802
        if self.mode == "lateral":
            p = peintre(self)
            rond(p, QRectF(self.rect()), RAYON_PANNEAU, "fond")
            p.setPen(QPen(QColor(theme.couleurs["contour"]), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), RAYON_PANNEAU, RAYON_PANNEAU)
            p.end()
        else:
            p = peintre(self)
            p.fillRect(self.rect(), QColor(theme.couleurs["fond"]))
            p.end()
        super().paintEvent(evenement)                    # ombres des cartes

    def keyPressEvent(self, evenement):                 # noqa: N802
        if evenement.key() == Qt.Key.Key_Escape:
            self.reject()
        else:
            super().keyPressEvent(evenement)


class PanneauPage(Panneau):
    """Panneau qui prend toute la zone des pages, avec « Retour » (écran de vérification d'une facture)."""

    mode = "page"


# --- Hôte : la zone des pages et tout ce qui s'affiche par-dessus --------------------------

class Voile(QWidget):
    """Assombrit la page sous une feuille, et dessine l'ombre de celle-ci. Un clic dessus ne ferme rien (Échap ou la
    croix pour fermer) : une saisie ne se perd pas par accident."""

    def __init__(self, parent):
        super().__init__(parent)
        self.force = 1.0
        self.feuille: QRect | None = None
        self.hide()

    def avancer(self, k: float) -> None:
        self.force = k
        self.update()

    @staticmethod
    def couleur(k: float = 1.0) -> QColor:
        couleur = QColor(theme.couleurs["voile"])
        couleur.setAlphaF(couleur.alphaF() * k)
        return couleur

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        p.fillRect(self.rect(), self.couleur(self.force))
        if self.feuille is not None:
            p.setOpacity(self.force)
            dessiner_ombre(p, QRectF(self.feuille), RAYON_PANNEAU, 40, 80 if theme.sombre() else 50, 14)
        p.end()


class Toast(QFrame):
    """Message discret. Court et sans action : une pastille en bas au centre. Sinon : une petite carte en bas à
    droite, avec ses boutons. Léger flou derrière, comme les menus."""

    ICONES = {"ok": ("okc", "vert"), "orange": ("attention", "orange"), "rouge": ("attention", "rouge"),
              "erreur": ("attention", "rouge")}

    def __init__(self, parent, texte: str, niveau: str, action: tuple[str, object] | None, duree: int, quand_ferme):
        super().__init__(parent)
        self.setProperty("niveau", niveau)
        # Une action (libellé, fonction) ou plusieurs : [(libellé, fonction), ...] ; aucune n'est mise en avant.
        liste = [action] if isinstance(action, tuple) else list(action or [])
        self.court = not liste and "\n" not in texte and len(texte) <= 62
        self._derriere = QPixmap()
        colonne = QVBoxLayout(self)
        colonne.setContentsMargins(14, 0 if self.court else 12, 8, 0 if self.court else 12)
        colonne.setSpacing(8)
        ligne = QHBoxLayout()
        ligne.setSpacing(9)
        self.texte = _etiquette(texte, retour_ligne=not self.court)
        self.texte.setFont(theme.police(13.5))
        icone = self.ICONES.get(niveau)
        if icone:
            ligne.addWidget(Icone(icone[0], 18, icone[1]), 0,
                            Qt.AlignmentFlag.AlignVCenter if self.court else Qt.AlignmentFlag.AlignTop)
        ligne.addWidget(self.texte, 1)
        self.action = None
        self.actions: dict[str, Bouton] = {}
        # Les boutons vont sur une ligne à eux, sous le texte : ils ne le recouvrent jamais, même longs.
        boutons = QHBoxLayout()
        boutons.setSpacing(8)
        boutons.setContentsMargins(0, 0, 6, 0)
        boutons.addStretch(1)
        for libelle, rappel in liste:
            # Fermé d'abord : l'action peut ouvrir une fiche, que le message ne doit pas recouvrir.
            b = _bouton(libelle, lambda r=rappel: (self.fermer(), r()))
            b.setProperty("court", True)
            b.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            self.actions[libelle] = b
            boutons.addWidget(b)
        if liste:
            self.action = self.actions[liste[-1][0]]          # la dernière (« Annuler » le plus souvent)
        self.b_fermer = BoutonIcone("croix", tr("Fermer"), self.fermer, cote=26, taille=13)
        ligne.addWidget(self.b_fermer, 0, Qt.AlignmentFlag.AlignVCenter if self.court else Qt.AlignmentFlag.AlignTop)
        colonne.addLayout(ligne)
        if liste:
            colonne.addLayout(boutons)
        if self.court:
            self.setFixedHeight(42)
        self._quand_ferme = quand_ferme
        QTimer.singleShot(duree, self.fermer)

    def largeur(self, maximum: int) -> int:
        if not self.court:
            return min(340, maximum)
        texte = QFontMetricsF(self.texte.font()).horizontalAdvance(self.texte.text())
        return min(round(texte) + (27 if self.property("niveau") in self.ICONES else 0) + 64, maximum)

    def derriere(self, image: QPixmap) -> None:
        """Ce qu'il y a sous le message, pour le flouter."""
        self._derriere = flouter(image)
        self.update()

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        r, rayon = QRectF(self.rect()), 21 if self.court else 15
        forme = QPainterPath()
        forme.addRoundedRect(r, rayon, rayon)
        if not self._derriere.isNull():
            p.save()
            p.setClipPath(forme)
            p.drawPixmap(0, 0, self._derriere)
            p.restore()
        rond(p, r, rayon, "menu")
        p.setPen(QPen(QColor(theme.couleurs["bord"]), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), rayon, rayon)
        p.end()

    def fermer(self) -> None:
        if self.isVisible():
            self.hide()
            self._derriere = QPixmap()
            self.deleteLater()
            self._quand_ferme()


class BarreConfirmation(QWidget):
    """« Supprimer ce rappel ? » : une petite feuille au milieu de la page, sur un voile, sans boîte de dialogue."""

    LARGEUR = 380

    def __init__(self, parent, titre: str, message: str, oui: str, non: str):
        super().__init__(parent)
        self.feuille = QWidget(self)
        titre_ = _etiquette(titre)
        titre_.setFont(theme.police(17, 600))
        texte = _etiquette(message.strip(), "discret")
        self.b_oui = _bouton(oui, lambda: self.repondre(True), principal=True)
        self.b_non = _bouton(non, lambda: self.repondre(False))
        boutons = QHBoxLayout()
        boutons.setSpacing(9)
        boutons.addStretch(1)
        boutons.addWidget(self.b_non)
        boutons.addWidget(self.b_oui)
        pile = QVBoxLayout(self.feuille)
        pile.setContentsMargins(22, 20, 22, 18)
        pile.setSpacing(8)
        pile.addWidget(titre_)
        pile.addWidget(texte)
        pile.addSpacing(10)
        pile.addLayout(boutons)
        self.reponse = False
        self.boucle = QEventLoop()
        self._k = 1.0

    def apparaitre(self) -> None:
        def pas(k: float) -> None:
            self._k = k
            self.update()
        mouvement.animer(self, mouvement.SURVOL, pas)

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        self.placer()

    def placer(self) -> None:
        large = min(max(self.LARGEUR, self.feuille.minimumSizeHint().width()), self.width() - 40)
        haut = min(self.feuille.layout().totalHeightForWidth(large), self.height() - 20)
        self.feuille.setGeometry((self.width() - large) // 2, max(10, (self.height() - haut) // 2 - 20), large, haut)

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        p.fillRect(self.rect(), Voile.couleur(self._k))
        r = QRectF(self.feuille.geometry())
        dessiner_ombre(p, r, RAYON_PANNEAU, 40, 80 if theme.sombre() else 50, 14)
        rond(p, r, RAYON_PANNEAU, "carte")
        p.setPen(QPen(QColor(theme.couleurs["contour"]), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), RAYON_PANNEAU, RAYON_PANNEAU)
        p.end()

    def repondre(self, oui: bool) -> None:
        self.reponse = oui
        self.boucle.quit()

    def keyPressEvent(self, evenement):                 # noqa: N802
        if evenement.key() == Qt.Key.Key_Escape:
            self.repondre(False)
        elif evenement.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.repondre(True)
        else:
            super().keyPressEvent(evenement)


class ZoneContenu(QWidget):
    """Zone à droite du menu : l'en-tête et les pages, et par-dessus panneaux, barres et messages."""

    def __init__(self, pile: QStackedWidget, entete: QWidget | None = None):
        super().__init__()
        self.pile = pile
        disposition = QVBoxLayout(self)
        disposition.setContentsMargins(0, 0, 0, 0)
        disposition.setSpacing(0)
        self.bandeaux = QWidget(self)                   # rappels à traiter (en haut, dans la page)
        self.bandeaux.setLayout(QVBoxLayout())
        self.bandeaux.layout().setContentsMargins(44, 44, 34, 0)
        self.bandeaux.layout().setSpacing(6)
        self.bandeaux.hide()
        if entete is not None:
            disposition.addWidget(entete)
        disposition.addWidget(self.bandeaux)
        disposition.addWidget(pile, 1)
        self.voile = Voile(self)
        self.toasts = QWidget(self)
        self.toasts.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.toasts.setLayout(QVBoxLayout())
        self.toasts.layout().setContentsMargins(0, 0, 0, 0)
        self.toasts.layout().setSpacing(8)
        self.toasts.layout().setAlignment(Qt.AlignmentFlag.AlignBottom)
        self.toasts.hide()
        self.hote: Hote | None = None
        self.redimensionnee = None

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        if self.redimensionnee:
            self.redimensionnee()
        if self.hote:
            self.hote.placer()


class Hote:
    """Gère, pour la fenêtre principale, la pile des panneaux, les confirmations, les messages et les rappels."""

    def __init__(self, fenetre, zone: ZoneContenu):
        global _hote
        self.fenetre, self.zone = fenetre, zone
        zone.hote = self
        self.panneaux: list[Panneau] = []
        self.historique: list[tuple[str, str, str]] = []      # (heure, niveau, texte)
        self.barre: BarreConfirmation | None = None
        self.page_courante = ""
        self._sans_animation = False
        self._photo = False
        self.historique_change = None                          # rappel (nombre de messages) pour le menu
        raccourci = QShortcut(QKeySequence(Qt.Key.Key_Escape), fenetre)
        raccourci.setContext(Qt.ShortcutContext.WindowShortcut)
        raccourci.activated.connect(self.echap)
        _hote = self

    def detacher(self) -> None:
        global _hote
        if _hote is self:
            _hote = None

    # -- panneaux --

    def empiler(self, panneau: Panneau) -> None:
        avant = mouvement.photo(self.zone)
        voile_present = self.zone.voile.isVisible()
        panneau.page = self.page_courante
        panneau.setParent(self.zone)
        panneau.b_retour.setVisible(panneau.mode == "page")
        self.panneaux.append(panneau)
        self.afficher()
        if avant is not None:
            if panneau.mode == "page":
                mouvement.fondu(self.zone, avant, mouvement.PAGE)
            else:
                self._monter(avant, panneau, voile_present)
        panneau.setFocus()

    def _monter(self, avant: QPixmap, panneau: Panneau, voile_present: bool) -> None:
        """La feuille arrive : elle monte de 10 pixels en grandissant à peine. Elle est déjà à sa place : seule une
        image bouge, donc le clavier et Échap marchent pendant ce temps."""
        image, place = panneau.grab(), QRectF(panneau.geometry())

        def dessin(p: QPainter, k: float) -> None:
            p.drawPixmap(0, 0, avant)
            if not voile_present:
                p.fillRect(self.zone.rect(), Voile.couleur(k))
            p.setOpacity(min(1.0, k * 1.4))
            p.translate(place.center().x(), place.center().y() + 10 * (1 - k))
            p.scale(0.985 + 0.015 * k, 0.985 + 0.015 * k)
            p.translate(-place.center())
            dessiner_ombre(p, place, RAYON_PANNEAU, 40, 80 if theme.sombre() else 50, 14)
            forme = QPainterPath()
            forme.addRoundedRect(place, RAYON_PANNEAU, RAYON_PANNEAU)
            p.setClipPath(forme)                         # coins ronds dès la première image
            p.drawPixmap(place.topLeft(), image)
        mouvement.transition(self.zone, mouvement.OUVRIR, dessin)

    def retirer(self, panneau: Panneau) -> None:
        avant = None if self._sans_animation or not panneau.isVisible() else mouvement.photo(self.zone)
        if panneau in self.panneaux:
            self.panneaux.remove(panneau)
        panneau.hide()
        self.afficher()
        if avant is not None:
            mouvement.fondu(self.zone, avant, mouvement.PAGE)

    def visibles(self) -> list[Panneau]:
        """Panneaux de la page affichée (ceux des autres pages attendent qu'on y revienne)."""
        return [p for p in self.panneaux if p.page == self.page_courante]

    def dessus(self) -> Panneau | None:
        visibles = self.visibles()
        return visibles[-1] if visibles else None

    def changer_page(self, nom: str) -> None:
        self.page_courante = nom
        for p in [p for p in self.panneaux if p.passager and p.page != nom]:
            p.reject()
        self.afficher()

    def afficher(self) -> None:
        if Flottant.en_cours is not None:       # menu ou calendrier : il part avec la fiche ou la page qu'il complète
            Flottant.en_cours.fermer()
        dessus = self.dessus()
        for p in self.panneaux:
            p.setVisible(p is dessus)
        self.zone.voile.setVisible(dessus is not None and dessus.mode == "lateral")
        self.zone.voile.avancer(1.0)
        self.zone.voile.raise_()
        for toast in self.zone.toasts.findChildren(Toast):
            toast._derriere = QPixmap()              # ce qu'il y a derrière a changé : flou à refaire
        self.placer()
        if dessus is not None:
            dessus.raise_()
            dessus.setFocus()
        if self.barre is not None:
            self.barre.raise_()
        self.zone.toasts.raise_()

    def geometrie(self, panneau: Panneau) -> QRect:
        """Place d'une feuille : au milieu, à la taille de son contenu, sans toucher les bords."""
        largeur, hauteur = self.zone.width(), self.zone.height()
        marge = MARGE_PANNEAU if largeur > 760 else 14
        l = min(max(panneau.largeur_souhaitee(), panneau.minimumSizeHint().width()), largeur - 2 * marge)
        h = min(panneau.hauteur_souhaitee(l), hauteur - 48 - 24)
        return QRect((largeur - l) // 2, max(48, 48 + (hauteur - 72 - h) // 2), l, max(h, 100))

    def placer(self) -> None:
        zone = self.zone
        largeur, hauteur = zone.width(), zone.height()
        zone.voile.setGeometry(0, 0, largeur, hauteur)
        dessus = self.dessus()
        for p in self.panneaux:
            if p.mode == "page":
                p.setGeometry(0, 0, largeur, hauteur)
            else:
                place = self.geometrie(p)
                p.setGeometry(place)
                if p is dessus:
                    zone.voile.feuille = place
                    zone.voile.update()
        if self.barre is not None:
            self.barre.setGeometry(0, 0, largeur, hauteur)
        self._placer_messages()

    def _placer_messages(self) -> None:
        """Pastilles en bas au centre ; dès qu'il y a une carte (action, long texte), tout va en bas à droite. Une
        feuille ouverte garde son titre et ses boutons libres : les messages passent alors à gauche, au-dessus de sa
        barre de boutons s'ils la touchent."""
        zone, disposition = self.zone, self.zone.toasts.layout()
        messages = [m for m in elements(disposition) if not m.isHidden()]
        if not messages:
            return
        large = max(m.largeur(zone.width() - 40) for m in messages)
        hauteurs = [m.heightForWidth(m.largeur(large)) if m.hasHeightForWidth() else m.sizeHint().height()
                    for m in messages]
        haut = min(sum(42 if m.court else h for m, h in zip(messages, hauteurs)) + 8 * (len(messages) - 1),
                   zone.height() - 60)
        feuille = self.dessus()
        if feuille is not None:
            x = 12
        elif all(m.court for m in messages):
            x = (zone.width() - large) // 2
        else:
            x = 20 if de_droite_a_gauche() else zone.width() - large - 20
        place = QRect(x, zone.height() - haut - 20, large, haut)
        if feuille is not None and place.intersects(feuille.geometry()):
            place.moveBottom(max(haut + 10, feuille.geometry().bottom() - 72))
        zone.toasts.setGeometry(place)
        disposition.activate()
        for m in messages:
            if m._derriere.isNull() or m._derriere.deviceIndependentSize().toSize() != m.size():
                self._flouter(m)

    def _flouter(self, message_: "Toast") -> None:
        if self._photo:                              # déjà en train de regarder ce qu'il y a derrière
            return
        self._photo = True
        try:
            place = QRect(message_.mapTo(self.zone, message_.rect().topLeft()), message_.size())
            self.zone.toasts.setVisible(False)
            image = self.zone.grab(place)
            self.zone.toasts.setVisible(True)
            message_.derriere(image)
        finally:
            self._photo = False

    def echap(self) -> None:
        if self.barre is not None:
            self.barre.repondre(False)
            return
        dessus = self.dessus()
        if dessus is not None:
            dessus.reject()

    # -- confirmations --

    def confirmer(self, titre: str, message: str, oui: str, non: str) -> bool:
        if self.barre is not None:              # une seule question à la fois
            return False
        self.barre = BarreConfirmation(self.zone, titre, message, oui, non)
        self.barre.show()
        self.afficher()
        self.barre.apparaitre()
        self.barre.b_oui.setFocus()
        self.barre.boucle.exec()
        reponse = self.barre.reponse
        self.barre.hide()
        self.barre.deleteLater()
        self.barre = None
        self.afficher()
        return reponse

    # -- messages --

    def message(self, texte: str, niveau: str = "info", action=None, duree: int | None = None) -> Toast:
        self.historique.append((datetime.now().strftime("%d/%m %H:%M"), niveau, texte))
        del self.historique[:-HISTORIQUE_MAX]
        if self.historique_change:
            self.historique_change(len(self.historique))
        duree = duree or (9000 if niveau in ("erreur", "rouge") else 6000 if not action else 9000)
        toast = Toast(self.zone.toasts, texte, niveau, action, duree, self._toast_ferme)
        self.zone.toasts.layout().addWidget(toast)
        while self.zone.toasts.layout().count() > 4:          # 4 messages au plus à l'écran
            ancien = elements(self.zone.toasts.layout())[0]
            ancien.fermer()
            self.zone.toasts.layout().removeWidget(ancien)
        self.zone.toasts.show()
        toast.show()                                     # sinon sa hauteur n'est pas comptée : messages écrasés
        self.placer()
        self.zone.toasts.raise_()
        return toast

    def _toast_ferme(self) -> None:
        QTimer.singleShot(0, self._ranger_toasts)

    def _ranger_toasts(self) -> None:
        if not any(w.isVisible() for w in elements(self.zone.toasts.layout())):
            self.zone.toasts.hide()
        self.placer()

    def tout_effacer(self) -> None:
        """Verrouillage : panneaux, question en cours, messages, historique et rappels disparaissent (ils peuvent
        contenir des données)."""
        mouvement.tout_arreter()
        self._sans_animation = True
        if self.barre is not None:
            self.barre.repondre(False)
        try:
            for p in list(self.panneaux):
                if hasattr(p, "retour_demande"):
                    p.retour_demande = True            # facture en cours de vérification : elle reste dans la file
                p.reject()
        finally:
            self._sans_animation = False
        self.panneaux.clear()
        disposition = self.zone.toasts.layout()
        while disposition.count():
            w = disposition.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        self.zone.toasts.hide()
        self.historique.clear()
        if self.historique_change:
            self.historique_change(0)
        disposition = self.zone.bandeaux.layout()
        while disposition.count():
            w = disposition.takeAt(0).widget()
            if w is not None and hasattr(w, "fermer"):
                w.fermer()
            elif w is not None:
                w.deleteLater()
        self.zone.bandeaux.hide()
        self.afficher()

    # -- rappels (bandeaux en haut de la page) --

    def bandeau(self, widget: QWidget) -> None:
        self.zone.bandeaux.layout().addWidget(widget)
        self.zone.bandeaux.show()

    def bandeau_retire(self) -> None:
        if not any(w.isVisible() for w in elements(self.zone.bandeaux.layout())):
            self.zone.bandeaux.hide()


# --- Suppression annulable -----------------------------------------------------------------

def supprimer_avec_annulation(db, texte: str, action, quand_fini=None, duree: int = 8000) -> None:
    """Supprime tout de suite, avec « Annuler » pendant quelques secondes dans le message.

    Une copie de la base est gardée en mémoire juste avant ; les fichiers supprimés vont dans la
    corbeille de l'appli. « Annuler » remet la base et les fichiers comme avant, à condition qu'aucune
    autre modification n'ait eu lieu entre-temps (sinon on le dit, sans rien écraser).
    """
    from .. import corbeille
    instantane = sqlite3.connect(":memory:")
    db.cx.backup(instantane)
    corbeille.commencer()
    try:
        with db.ensemble():
            action()
    finally:
        fichiers = corbeille.terminer()
    apres = db.cx.total_changes          # toute écriture ultérieure rend l'annulation impossible
    if quand_fini:
        quand_fini()

    def annuler() -> None:
        try:
            if db.cx.total_changes != apres:
                message(tr("Annulation impossible : d'autres modifications ont été faites depuis."), "orange")
                return
            instantane.backup(db.cx)
            if hasattr(db, "sauver"):
                db.sauver(force=True)            # base chiffrée : la version remise en place est réécrite
        except sqlite3.Error:
            message(tr("Annulation impossible : délai dépassé."), "orange")
            return
        finally:
            _fermer(instantane)
        corbeille.restaurer(fichiers)
        if quand_fini:
            quand_fini()
        message(tr("Suppression annulée."), "ok")

    h = hote()
    if h is None:
        _fermer(instantane)
        return
    h.message(texte, "ok", (defaire(), annuler), duree)
    QTimer.singleShot(duree + 1000, lambda: _fermer(instantane))


def _fermer(instantane) -> None:
    try:
        instantane.close()
    except sqlite3.Error:
        pass


def message(texte: str, niveau: str = "info", action=None, duree: int | None = None) -> None:
    """Message discret dans l'appli (disparaît seul, gardé dans l'historique)."""
    h = hote()
    if h is not None:
        h.message(texte, niveau, action, duree)
    else:
        SANS_FENETRE.append((niveau, texte))


SANS_FENETRE: list[tuple[str, str]] = []      # messages émis sans fenêtre principale (tests)
