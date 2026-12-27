"""Choix d'un fichier ou d'un dossier DANS la fenêtre de l'appli (une feuille), à la place des fenêtres
« Ouvrir » / « Enregistrer sous » de Windows : l'appli n'ouvre plus aucune fenêtre séparée.

- `choisir_fichiers` : un ou plusieurs fichiers à ouvrir (factures, photos, sauvegarde, CSV) ;
- `choisir_enregistrement` : dossier + nom du fichier à écrire (export, sauvegarde) ;
- `choisir_dossier` : un dossier (dossier des données).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDir, QFileInfo, QModelIndex, QSize, QStandardPaths, Qt
from PySide6.QtGui import QAbstractFileIconProvider, QIcon
from PySide6.QtWidgets import QAbstractItemView, QFileSystemModel, QHeaderView, QLineEdit, QListWidget, QTreeView

from .composants import bouton, colonne, etiquette, executer, rangee
from . import theme
from .controles import image_icone
from .hote import Panneau
from .. import mac
from ..langues import tr
from ..outils import nom_fichier_sur


def documents() -> Path:
    """Le vrai dossier Documents (son nom affiché est traduit, pas celui du disque), sinon le dossier personnel."""
    chemin = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    return Path(chemin) if chemin and Path(chemin).is_dir() else Path.home()


def _raccourcis() -> list[tuple[str, Path]]:
    """Dossiers courants proposés à gauche : Bureau, Documents, Téléchargements, Images, et les disques."""
    lieux = []
    for libelle, emplacement in ((tr("Bureau"), QStandardPaths.StandardLocation.DesktopLocation),
                                 (tr("Documents"), QStandardPaths.StandardLocation.DocumentsLocation),
                                 (tr("Téléchargements"), QStandardPaths.StandardLocation.DownloadLocation),
                                 (tr("Images"), QStandardPaths.StandardLocation.PicturesLocation)):
        chemin = QStandardPaths.writableLocation(emplacement)
        if chemin and Path(chemin).is_dir():
            lieux.append((libelle, Path(chemin)))
    if mac.ICI:
        return [*lieux, *((d.name, d) for d in mac.racines()), (tr("Disque {0}", "Mac"), Path("/"))]
    for disque in QDir.drives():
        chemin = Path(disque.absoluteFilePath())
        lieux.append((tr("Disque {0}", str(chemin)[:2]), chemin))
    return lieux


class IconesFichiers(QAbstractFileIconProvider):
    """Les mêmes icônes au trait que le reste de l'appli, à la place de celles de Windows."""

    IMAGES = (".jpg", ".jpeg", ".png", ".webp")

    def __init__(self):
        super().__init__()                               # dessinées d'avance : Qt les demande depuis un autre fil
        self._icones = {nom: QIcon(image_icone(nom, 18, "lien" if nom in ("dossier", "disque") else "secondaire", 1.5, 2))
                        for nom in ("disque", "dossier", "photo", "factures")}

    def icon(self, quoi):
        if isinstance(quoi, QFileInfo):
            nom = "disque" if quoi.isRoot() else "dossier" if quoi.isDir() else \
                "photo" if f".{quoi.suffix().lower()}" in self.IMAGES else "factures"
        else:
            nom = "dossier"
        return self._icones[nom]


class ModeleFichiers(QFileSystemModel):
    """Le contenu d'un dossier, avec les en-têtes en français."""

    ENTETES = (tr("Nom"), tr("Taille"), tr("Type"), tr("Modifié le"))

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):          # noqa: N802
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole and section < 4:
            return self.ENTETES[section]
        return super().headerData(section, orientation, role)


class PanneauChoixFichier(Panneau):
    """Arborescence des dossiers et fichiers, filtrée sur les extensions utiles."""

    passager = True

    def __init__(self, titre: str, extensions: tuple[str, ...] = (), mode: str = "ouvrir", plusieurs: bool = False,
                 depart: Path | None = None, nom_defaut: str = ""):
        super().__init__()
        self.usage, self.plusieurs, self.extensions = mode, plusieurs, tuple(e.lower() for e in extensions)
        self.choix: list[Path] = []
        self.setWindowTitle(titre)
        self.setMinimumSize(780, 640)

        self.modele = ModeleFichiers(self)
        self._icones = IconesFichiers()                        # gardées : le modèle n'en est pas propriétaire
        self.modele.setIconProvider(self._icones)
        filtres = QDir.Filter.AllDirs | QDir.Filter.NoDotAndDotDot | QDir.Filter.Drives
        if mode != "dossier":
            filtres |= QDir.Filter.Files
        self.modele.setFilter(filtres)
        if self.extensions and "*" not in self.extensions and mode != "dossier":
            self.modele.setNameFilters([f"*{e}" for e in self.extensions])
            self.modele.setNameFilterDisables(False)          # les autres fichiers sont cachés, pas grisés

        self.arbre = QTreeView()
        self.arbre.setModel(self.modele)
        self.arbre.setRootIsDecorated(False)                   # une liste : on entre dans un dossier par double-clic
        self.arbre.setItemsExpandable(False)
        self.arbre.setSortingEnabled(True)
        self.arbre.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.arbre.setColumnHidden(2, True)                    # « Type » : inutile ici
        self.arbre.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.arbre.setColumnWidth(1, 90)
        self.arbre.setColumnWidth(3, 140)
        self.arbre.header().setFont(theme.police(12.5))
        self.arbre.setUniformRowHeights(True)
        self.arbre.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection if plusieurs
                                    else QAbstractItemView.SelectionMode.SingleSelection)
        self.arbre.doubleClicked.connect(self._double_clic)
        self.arbre.selectionModel().selectionChanged.connect(self._selection)

        self.lieux = QListWidget()
        self.lieux.setMaximumWidth(170)
        self._lieux = _raccourcis()
        self.lieux.addItems([libelle for libelle, _ in self._lieux])
        for i in range(self.lieux.count()):
            self.lieux.item(i).setSizeHint(QSize(0, 32))
        self.lieux.currentRowChanged.connect(lambda i: self.aller(self._lieux[i][1]) if i >= 0 else None)

        self.nom = QLineEdit(nom_defaut)
        self.nom.setPlaceholderText(tr("Nom du fichier"))
        if mode != "enregistrer":
            self.nom.hide()
        self.dossier_actuel = etiquette("", "discret")
        self.b_parent = bouton(tr("Dossier parent"), self._parent, aide=tr("Remonter d'un dossier"))
        self.erreur = etiquette("", "petit", niveau="rouge", retour_ligne=True)
        texte_ok = {"ouvrir": tr("Choisir"), "enregistrer": tr("Enregistrer ici"), "dossier": tr("Choisir ce dossier")}[mode]
        self.b_ok = bouton(texte_ok, self._valider, principal=True)
        aide = {"ouvrir": tr("Double-clic sur un dossier pour l'ouvrir, sur un fichier pour le choisir")
                          + (tr(" (Ctrl + clic pour en choisir plusieurs)") if plusieurs else ""),
                "enregistrer": tr("Ouvrez le dossier où enregistrer (double-clic), puis donnez le nom du fichier"),
                "dossier": tr("Ouvrez le dossier voulu (double-clic), puis « Choisir ce dossier »")}[mode]
        if self.extensions and "*" not in self.extensions and mode != "dossier":
            aide += tr(". Fichiers affichés : ") + ", ".join(self.extensions) + "."
        self.dossier_actuel.setWordWrap(True)
        chemin = rangee(self.b_parent, self.dossier_actuel, espace=10)
        chemin.setStretch(1, 1)
        self.setLayout(colonne(
            etiquette(aide, "discret", retour_ligne=True),
            chemin,
            rangee(self.lieux, self.arbre, espace=10),
            self.nom, self.erreur,
            rangee(None, bouton(tr("Annuler"), self.reject), self.b_ok),
            espace=12))
        self.layout().setContentsMargins(22, 0, 22, 18)
        self.layout().setStretch(2, 1)
        self.aller(depart if depart and depart.exists() else documents())

    # --- navigation -------------------------------------------------------------------------

    def aller(self, dossier: Path) -> None:
        """Affiche le contenu de `dossier`."""
        if not dossier.exists():
            return
        if dossier.is_file():
            dossier = dossier.parent
        self.modele.setRootPath(str(dossier))
        self.arbre.setRootIndex(self.modele.index(str(dossier)))
        self.arbre.clearSelection()
        self._dossier = dossier
        self.dossier_actuel.setText(str(dossier))
        self.b_parent.setEnabled(dossier.parent != dossier)

    def _parent(self) -> None:
        if self._dossier.parent != self._dossier:
            self.aller(self._dossier.parent)

    def _chemin(self, index: QModelIndex) -> Path | None:
        return Path(self.modele.filePath(index)) if index.isValid() else None

    def _selection(self, *_):
        chemin = self._chemin(self.arbre.currentIndex())
        if chemin is None:
            return
        if self.usage == "enregistrer" and chemin.is_file():
            self.nom.setText(chemin.name)
        self.erreur.setText("")

    def _double_clic(self, index: QModelIndex) -> None:
        chemin = self._chemin(index)
        if chemin is None:
            return
        if chemin.is_dir():
            self.aller(chemin)
        elif self.usage == "ouvrir":
            self._valider()

    # --- validation -------------------------------------------------------------------------

    def _acceptable(self, chemin: Path) -> bool:
        return chemin.is_file() and (not self.extensions or "*" in self.extensions
                                     or chemin.suffix.lower() in self.extensions)

    def _valider(self) -> None:
        if self.usage == "ouvrir":
            choisis = [self._chemin(i) for i in self.arbre.selectionModel().selectedRows(0)]
            choisis = [c for c in choisis if c is not None and self._acceptable(c)]
            if not choisis:
                self.erreur.setText(tr("Choisissez un fichier dans la liste (double-clic sur un dossier pour l'ouvrir)."))
                return
            self.choix = choisis if self.plusieurs else choisis[:1]
        elif self.usage == "dossier":
            choisis = [self._chemin(i) for i in self.arbre.selectionModel().selectedRows(0)]
            choisi = choisis[0] if choisis else None           # rien de choisi : le dossier affiché
            self.choix = [choisi if choisi is not None and choisi.is_dir() else self._dossier]
        else:
            nom = self.nom.text().strip()
            if not nom:
                self.erreur.setText(tr("Donnez un nom au fichier."))
                return
            if not Path(nom).is_absolute():                    # « 10:30 » : Windows en ferait un autre fichier, vide
                nom = nom_fichier_sur(nom)
            cible = self._dossier / nom
            if self.extensions and "*" not in self.extensions and cible.suffix.lower() not in self.extensions:
                cible = cible.with_name(cible.name + self.extensions[0])
            self.choix = [cible]
        self.accept()


def choisir_fichiers(titre: str, extensions: tuple[str, ...], plusieurs: bool = True,
                     depart: Path | None = None) -> list[Path]:
    panneau = PanneauChoixFichier(titre, extensions, "ouvrir", plusieurs, depart)
    return panneau.choix if executer(panneau) else []


def choisir_fichier(titre: str, extensions: tuple[str, ...], depart: Path | None = None) -> Path | None:
    choix = choisir_fichiers(titre, extensions, False, depart)
    return choix[0] if choix else None


def choisir_enregistrement(titre: str, defaut: Path, extensions: tuple[str, ...]) -> Path | None:
    """Dossier et nom du fichier à écrire. Si le fichier existe déjà, il sera remplacé (comme avant)."""
    panneau = PanneauChoixFichier(titre, extensions, "enregistrer", depart=defaut.parent, nom_defaut=defaut.name)
    return panneau.choix[0] if executer(panneau) else None


def choisir_dossier(titre: str, depart: Path | None = None) -> Path | None:
    panneau = PanneauChoixFichier(titre, (), "dossier", depart=depart)
    return panneau.choix[0] if executer(panneau) else None
