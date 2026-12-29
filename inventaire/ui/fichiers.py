"""Fichiers dans l'appli : visionneuse intégrée (PDF multi-pages, images, zoom) et zones de dépôt.

« Ouvrir » affiche le fichier DANS l'appli, dans un panneau. « Ouvrir dans Windows » et « Afficher dans
le dossier » restent possibles en boutons secondaires. Pour ajouter des fichiers : glisser-déposer,
coller une image (Ctrl+V) ou « Ajouter… » (choix de fichier de Windows, sélection multiple).
"""

from __future__ import annotations

import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QRectF, QUrl, Qt, Signal
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QKeySequence, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import QLabel, QScrollArea, QWidget

from .. import chemins, mac, securite
from ..factures import lecture
from . import theme
from .composants import RangeeSouple, bouton, colonne, etiquette, rangee
from .controles import BoutonIcone, Surface
from .hote import Panneau, message
from ..langues import tr

EXTENSIONS_IMAGES = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
EXTENSIONS_FACTURES = (".pdf", ".jpg", ".jpeg", ".png")
FILTRES = {
    EXTENSIONS_IMAGES: tr("Images (*.jpg *.jpeg *.png *.webp *.bmp)"),
    EXTENSIONS_FACTURES: tr("Factures (*.pdf *.jpg *.jpeg *.png)"),
}
VISIBLES = (".pdf", ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff")


def chemin_complet(relatif_ou_chemin) -> Path | None:
    """Chemin complet d'un fichier enregistré en relatif dans la base, ou déjà complet."""
    if not relatif_ou_chemin:
        return None
    chemin = Path(str(relatif_ou_chemin))
    return chemin if chemin.is_absolute() else chemins.absolu(str(relatif_ou_chemin))


def pixmap(chemin: Path | str | None) -> QPixmap:
    """Image d'un fichier, déchiffrée en mémoire s'il le faut (rien de lisible n'est écrit sur le disque)."""
    image = QPixmap()
    if chemin and Path(chemin).is_file():
        try:
            image.loadFromData(securite.lire_octets(chemin))
        except (OSError, securite.Verrouille):
            pass
    return image


def ouvrir_dans_windows(chemin: Path) -> bool:
    """Programme de Windows : il reçoit une copie déchiffrée, dans un dossier temporaire personnel supprimé au
    verrouillage et à la fermeture de l'appli."""
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(securite.fichier_clair(chemin))))


def afficher_dans_le_dossier(chemin: Path) -> None:
    chemin = securite.fichier_clair(chemin)
    try:
        if mac.ICI:
            mac.afficher_dans_le_finder(chemin)
        else:
            subprocess.Popen(["explorer", f"/select,{chemin}"])
    except OSError:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(chemin.parent)))


# --- Visionneuse --------------------------------------------------------------------------

class Visionneuse(QWidget):
    """Affiche un PDF (toutes ses pages) ou une image, avec zoom (boutons ou Ctrl + molette)."""

    def __init__(self, chemin: Path | None = None, en_plus: QWidget | None = None):
        super().__init__()
        self.chemin: Path | None = None
        self.page, self.pages, self.zoom = 0, 1, 1.0
        self.image = QPixmap()
        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.zone = QScrollArea()
        self.zone.setWidget(self.label)
        self.zone.setWidgetResizable(True)
        self.numero = etiquette("", "discret")
        self.b_precedente = BoutonIcone("gauche", tr("Page précédente"), lambda: self.aller(-1), 30, 15)
        self.b_suivante = BoutonIcone("droite", tr("Page suivante"), lambda: self.aller(1), 30, 15)
        loupe = rangee(BoutonIcone("moins", tr("Réduire"), lambda: self.zoomer(1 / 1.25), 30, 16),
                       BoutonIcone("plus", tr("Agrandir"), lambda: self.zoomer(1.25), 30, 16),
                       bouton(tr("Ajuster"), lambda: self.zoomer(None), aide=tr("Toute la largeur"), court=True),
                       None, espace=4)
        suite = rangee(None, self.b_precedente, self.numero, self.b_suivante, *([en_plus] if en_plus else []), espace=4)
        self.setLayout(colonne(RangeeSouple(loupe, suite, espace=4, ecartees=True), self.zone, espace=6))
        if chemin:
            self.charger(chemin)

    def charger(self, chemin: Path) -> None:
        self.chemin = Path(chemin)
        self.page, self.zoom = 0, 1.0
        self.pages = max(1, lecture.nombre_pages(self.chemin)) if self.chemin.suffix.lower() in VISIBLES else 1
        for b in (self.b_precedente, self.b_suivante, self.numero):
            b.setVisible(self.pages > 1)
        self._rendre()

    def _rendre(self) -> None:
        self.image = QPixmap()
        if self.chemin and self.chemin.suffix.lower() in VISIBLES:
            donnees = lecture.apercu_png(self.chemin, self.page, 1600)
            if donnees:
                self.image.loadFromData(donnees, "PNG")
            if self.image.isNull():
                self.image = pixmap(self.chemin)                 # formats d'image que PyMuPDF ne lit pas
        self.numero.setText(tr("Page {0} sur {1}", self.page + 1, self.pages))
        self._afficher()

    def _afficher(self) -> None:
        if self.image.isNull():
            self.label.setText(tr("Aperçu impossible pour ce type de fichier.\nUtilisez « Ouvrir dans Windows »."))
            return
        largeur = max(200, int((self.zone.viewport().width() - 8) * self.zoom))
        ratio = self.devicePixelRatioF()                 # net aussi quand l'interface est agrandie
        image = self.image.scaledToWidth(round(largeur * ratio), Qt.TransformationMode.SmoothTransformation)
        image.setDevicePixelRatio(ratio)
        self.label.setPixmap(image)

    def zoomer(self, facteur: float | None) -> None:
        self.zoom = 1.0 if facteur is None else min(5.0, max(0.3, self.zoom * facteur))
        self._afficher()

    def aller(self, pas: int) -> None:
        self.page = (self.page + pas) % self.pages
        self._rendre()

    def wheelEvent(self, evenement):                    # noqa: N802
        if evenement.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoomer(1.15 if evenement.angleDelta().y() > 0 else 1 / 1.15)
            evenement.accept()
        else:
            super().wheelEvent(evenement)

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        self._afficher()


class PanneauFichier(Panneau):
    """Un fichier ouvert dans l'appli, avec « Ouvrir dans Windows », « Afficher dans le dossier », « Retirer »."""

    def __init__(self, chemin: Path, titre: str = "", retirer=None):
        super().__init__()
        self.chemin = chemin
        self.setWindowTitle(titre or chemin.name)
        self.setMinimumSize(820, 2000)                    # toute la hauteur disponible
        self.visionneuse = Visionneuse(chemin)
        boutons = [bouton(tr("Ouvrir dans Windows"), lambda: ouvrir_dans_windows(self.chemin)),
                   bouton(tr("Afficher dans le dossier"), lambda: afficher_dans_le_dossier(self.chemin)), None]
        if retirer:
            boutons.append(bouton(tr("Retirer"), lambda: (retirer(), self.reject()), danger=True))
        boutons.append(bouton(tr("Fermer"), self.reject, principal=True))
        self.setLayout(colonne(self.visionneuse, rangee(*boutons), espace=12))
        self.layout().setContentsMargins(22, 0, 22, 18)
        self.layout().setStretch(0, 1)


def voir_fichier(relatif_ou_chemin, titre: str = "", retirer=None) -> PanneauFichier | None:
    """« Ouvrir » : affiche le fichier dans la visionneuse de l'appli."""
    chemin = chemin_complet(relatif_ou_chemin)
    if chemin is None or not chemin.is_file():
        message(tr("Le fichier est introuvable : {0}", chemin or relatif_ou_chemin), "rouge")
        return None
    panneau = PanneauFichier(chemin, titre, retirer)
    panneau.ouvrir()
    return panneau


# --- Zone de dépôt ------------------------------------------------------------------------

class ZoneFichiers(Surface):
    """Glisser-déposer, Ctrl+V (image ou fichiers copiés) et « Ajouter… » (sélection multiple)."""

    fichiers = Signal(list)

    def __init__(self, texte: str, extensions: tuple[str, ...], libelle_bouton: str = tr("Ajouter…"),
                 titre_choix: str = tr("Ajouter des fichiers")):
        super().__init__()
        self._dessus = False
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.extensions = extensions
        self.titre_choix = titre_choix
        self.texte = etiquette(texte + tr(". Glissez-les ici, ou collez une image (Ctrl+V)."), "petit", retour_ligne=True)
        ligne = rangee(self.texte, bouton(tr("Coller"), self.coller, aide=tr("Coller une image ou des fichiers copiés (Ctrl+V)"),
                                          court=True), bouton(libelle_bouton, self.choisir, court=True))
        ligne.setStretch(0, 1)
        ligne.setContentsMargins(16, 10, 12, 10)
        self.setLayout(ligne)
        self.raccourci = None

    def ecouter_coller(self, portee: QWidget) -> None:
        """Ctrl+V colle ici quand le curseur est dans `portee` (hors des champs de texte)."""
        self.raccourci = QShortcut(QKeySequence(QKeySequence.StandardKey.Paste), portee)
        self.raccourci.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.raccourci.activated.connect(self.coller)

    def acceptables(self, chemins_: list[str]) -> list[Path]:
        return [Path(c) for c in chemins_ if Path(c).suffix.lower() in self.extensions and Path(c).is_file()]

    def choisir(self) -> None:
        from .choix_fichier import choisir_fichiers         # choix dans la fenêtre de l'appli, pas de fenêtre Windows
        self._emettre(choisir_fichiers(self.titre_choix, self.extensions))

    def coller(self) -> None:
        donnees = QGuiApplication.clipboard().mimeData()
        if donnees is None:
            return
        if donnees.hasUrls():
            fichiers = self._filtrer([u.toLocalFile() for u in donnees.urls() if u.isLocalFile()])
            if fichiers:
                self._emettre(fichiers)
                return
        if donnees.hasImage() and (".png" in self.extensions or "*" in self.extensions):
            image = QGuiApplication.clipboard().image()
            if not image.isNull():
                # Dossier temporaire protégé (vidé au verrouillage et à la fermeture) ; l'appli en fait ensuite
                # une copie chiffrée.
                dossier = Path(tempfile.mkdtemp(prefix="collage_", dir=securite.dossier_temporaire()))
                cible = dossier / f"image_collee_{datetime.now():%Y-%m-%d_%H%M%S}.png"
                image.save(str(cible), "PNG")
                self._emettre([cible])
                return
        message(tr("Rien à coller : copiez d'abord une image ou des fichiers."), "orange")

    def _filtrer(self, chemins_: list[str]) -> list[Path]:
        if "*" in self.extensions:
            return [Path(c) for c in chemins_ if Path(c).is_file()]
        return self.acceptables(chemins_)

    def _emettre(self, fichiers: list[Path]) -> None:
        if fichiers:
            self.fichiers.emit(fichiers)

    def dragEnterEvent(self, evenement):                # noqa: N802
        if evenement.mimeData().hasUrls() and self._filtrer([u.toLocalFile() for u in evenement.mimeData().urls()]):
            evenement.acceptProposedAction()
            self._survol(True)

    def dragLeaveEvent(self, evenement):                # noqa: N802
        self._survol(False)

    def dropEvent(self, evenement):                     # noqa: N802
        self._survol(False)
        fichiers = self._filtrer([u.toLocalFile() for u in evenement.mimeData().urls() if u.isLocalFile()])
        if fichiers:
            evenement.acceptProposedAction()
            self._emettre(fichiers)

    def keyPressEvent(self, evenement):                 # noqa: N802
        if evenement.matches(QKeySequence.StandardKey.Paste):
            self.coller()
        else:
            super().keyPressEvent(evenement)

    def _survol(self, actif: bool) -> None:
        self._dessus = actif
        self.update()

    def dessiner(self, p) -> None:
        if self._dessus:
            p.setPen(QPen(QColor(theme.couleurs["accent"]), 2))
            p.setBrush(QColor(theme.couleurs["accent_pale"]))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 13, 13)
