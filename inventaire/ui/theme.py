"""Thème clair, sombre ou automatique : couleurs, police, feuille de style, palette.

Style « MediaGrabber » (décembre 2026), sobre à la macOS. Une seule couleur d'accent, réservée à l'action principale et
à ce qui est sélectionné ; vert, rouge et orange seulement pour réussite, erreur et attention. Les couleurs
transparentes sont écrites #AARRGGBB (compris par QColor et par les feuilles de style de Qt)."""

from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QWidget
from shiboken6 import isValid

from . import envers
from .. import chemins, langues

CLAIR = {
    "fond": "#f5f5f7", "cote": "#ececef", "carte": "#ffffff", "texte": "#1d1d1f", "secondaire": "#6a6a70",
    "desactive": "#a3a3a9", "bord": "#213c3c43", "remplissage": "#1f767680", "remplissage_fort": "#33767680",
    "segment": "#ffffff", "menu": "#c7fafafc", "barre": "#ccf5f5f7", "contour": "#0d000000",
    "accent": "#0071e3", "accent_survol": "#0077ed", "accent_pale": "#240071e3", "anneau": "#800071e3",
    "sur_accent": "#ffffff", "lien": "#0066cc", "vert": "#1f7a35", "rouge": "#c9252d", "orange": "#9a5b00",
    "bouton_rouge": "#c9252d", "orange_pale": "#219a5b00", "rouge_pale": "#1cc9252d", "vert_pale": "#1c1f7a35",
    "actif": "#30b350", "ombre": "#0d000000", "voile": "#47000000",
}
SOMBRE = {
    "fond": "#1c1c1e", "cote": "#242427", "carte": "#2a2a2d", "texte": "#f5f5f7", "secondaire": "#a1a1a8",
    "desactive": "#6c6c72", "bord": "#17ffffff", "remplissage": "#42767680", "remplissage_fort": "#61767680",
    "segment": "#636368", "menu": "#c7323236", "barre": "#cc1c1c1e", "contour": "#12ffffff",
    "accent": "#0a78ea", "accent_survol": "#1a86f5", "accent_pale": "#330a78ea", "anneau": "#800a78ea",
    "sur_accent": "#ffffff", "lien": "#4aa3ff", "vert": "#3ecf62", "rouge": "#ff6961", "orange": "#f0a83a",
    "bouton_rouge": "#c9353c", "orange_pale": "#21f0a83a", "rouge_pale": "#15ff6961", "vert_pale": "#213ecf62",
    "actif": "#30b350", "ombre": "#38000000", "voile": "#80000000",
}

couleurs: dict[str, str] = dict(SOMBRE)     # couleurs en cours, lues par tout ce qui est dessiné
choisi = "sombre"                           # réglage en cours : « clair », « sombre » ou « auto » (suit Windows)

# La feuille de style est portée par la fenêtre, pas par l'appli : posée sur l'appli, Qt recalcule le style de tout
# ce qu'on assemble à chaque emboîtement (une fiche se fabriquait trois fois plus lentement).
_feuille = ""
_fenetre: QWidget | None = None


def sombre() -> bool:
    return couleurs["fond"] == SOMBRE["fond"]


# Couleur associée à chaque niveau d'alerte.
NIVEAUX = {"ok": "vert", "orange": "orange", "alerte": "orange", "attention": "orange", "rouge": "rouge",
           "depasse": "rouge", "urgent": "rouge", "erreur": "rouge", "gris": "secondaire", "aucun": "secondaire",
           "attente": "secondaire", "inconnue": "secondaire", "bleu": "lien", "info": "lien", "violet": "lien"}


def couleur(nom: str) -> QColor:
    return QColor(couleurs.get(NIVEAUX.get(nom, nom), couleurs["texte"]))


# --- Police -------------------------------------------------------------------------------

_POIDS, _OPTIQUE = QFont.Tag("wght"), QFont.Tag("opsz")
_chargee = _pdf_chargee = False


def charger_police() -> None:
    """Inter (licence SIL OFL, livrée avec l'appli). Sans elle, Qt prend Segoe UI."""
    global _chargee
    if not _chargee:
        _chargee = all([QFontDatabase.addApplicationFont(str(chemins.ressource(f"ressources/police/{nom}.ttf"))) >= 0
                        for nom in ("inter-latin", "inter-latin-ext")])


def charger_police_pdf() -> None:
    """Pour les PDF : la même, avec un fichier par graisse (voir outils/creer_polices_pdf.py)."""
    global _pdf_chargee
    charger_police()
    if not _pdf_chargee:
        _pdf_chargee = all([QFontDatabase.addApplicationFont(str(chemins.ressource(f"ressources/police/{nom}.ttf"))) >= 0
                            for nom in ("inter-latin-600", "inter-latin-700", "inter-latin-ext-600", "inter-latin-ext-700")])


def police(px: float = 14, poids: int = 400, serrage: float | None = None) -> QFont:
    """`px` : taille en pixels, comme dans le modèle ; elle suit l'agrandissement choisi dans Windows."""
    fonte = QFont(langues.polices())
    fonte.setPointSizeF(px * 0.75)
    fonte.setWeight(QFont.Weight(poids))
    if poids != 400:                     # à 400, la graisse reste modifiable par la feuille de style
        fonte.setVariableAxis(_POIDS, poids)
    fonte.setVariableAxis(_OPTIQUE, min(32.0, max(14.0, px)))
    if langues.langue not in langues.SERREES:                       # l'arabe s'écrit attaché, le chinois en carrés
        serrage = 0.0
    elif serrage is None:
        serrage = -0.026 if px >= 28 else -0.019 if px >= 17 else -0.006
    fonte.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, serrage * px)
    fonte.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return fonte


# Textes nommés : (taille, graisse). La couleur vient de la feuille de style.
TEXTES = {"titre": (32, 650), "titre2": (19, 600), "sousTitre": (14, 600), "petit": (12.5, 400), "aide": (12.5, 400),
          "valeur": (19, 600), "chiffrePage": (19, 600), "prixFiche": (24, 600), "nomAppli": (15, 600),
          "fort": (14, 500), "titreDepot": (20, 600)}


def police_du_texte(nom: str) -> QFont:
    return police(*TEXTES.get(nom, (14, 400)))


_STYLE = """
QMainWindow, QWidget#fond, QStackedWidget#coque { background: %(fond)s; }
QWidget#menu { background: %(cote)s; border-right: 1px solid %(contour)s; }
QFrame#panneau { background: transparent; border: none; }
QFrame#panneau[mode="page"] { background: %(fond)s; }

/* Textes */
QLabel { background: transparent; color: %(texte)s; }
QLabel#discret, QLabel#petit, QLabel#aide { color: %(secondaire)s; }
QLabel[niveau="ok"] { color: %(vert)s; }
QLabel[niveau="orange"], QLabel[niveau="alerte"], QLabel[niveau="attention"] { color: %(orange)s; }
QLabel[niveau="rouge"], QLabel[niveau="depasse"], QLabel[niveau="urgent"], QLabel[niveau="erreur"] {
    color: %(rouge)s; }
QLabel[niveau="gris"], QLabel[niveau="aucun"], QLabel[niveau="attente"], QLabel[niveau="inconnue"] {
    color: %(secondaire)s; }
QLabel#bandeau { background: %(remplissage)s; border-radius: 12px; padding: 11px 16px; }
QLabel#bandeau[niveau="orange"] { background: %(orange_pale)s; color: %(orange)s; }
QLabel#bandeau[niveau="rouge"] { background: %(rouge_pale)s; color: %(rouge)s; }
QLabel#bandeau[niveau="ok"] { background: %(vert_pale)s; color: %(vert)s; }

/* Boutons : 34 px de haut, bord compris (il ne se voit qu'au clavier) */
QPushButton { background: %(remplissage)s; color: %(texte)s; border: 2px solid transparent; border-radius: 9px;
    padding: 0 13px; min-height: 30px; font-weight: 500; }
QPushButton:hover { background: %(remplissage_fort)s; }
QPushButton[clavier="true"]:focus { border-color: %(anneau)s; }
QPushButton:disabled { color: %(desactive)s; }
QPushButton[principal="true"] { background: %(accent)s; color: %(sur_accent)s; }
QPushButton[principal="true"]:hover { background: %(accent_survol)s; }
QPushButton[principal="true"]:disabled { background: %(remplissage)s; color: %(desactive)s; }
QPushButton[danger="true"] { color: %(rouge)s; }
QPushButton[danger="true"]:disabled { color: %(desactive)s; }
QPushButton[danger="true"][principal="true"] { background: %(bouton_rouge)s; color: %(sur_accent)s; }
QPushButton[court="true"] { min-height: 26px; padding: 0 10px; border-radius: 8px; }
QPushButton[lien="true"] { background: transparent; color: %(lien)s; padding: 0 6px; min-height: 26px;
    border-radius: 7px; font-weight: 400; text-align: left; }
QPushButton[lien="true"]:hover { text-decoration: underline; }
QPushButton[lien="true"][danger="true"] { color: %(rouge)s; }
QPushButton#suppose { background: %(orange_pale)s; color: %(orange)s; min-height: 20px; padding: 0 8px;
    border-radius: 7px; }
QToolButton { background: transparent; border: none; border-radius: 8px; padding: 6px 8px; color: %(secondaire)s; }
QToolButton:hover { background: %(remplissage)s; color: %(texte)s; }

/* Champs : 32 px de haut */
QLineEdit, QDateEdit, QTimeEdit, QPlainTextEdit, QTextEdit { background: %(remplissage)s; color: %(texte)s;
    border: 2px solid transparent; border-radius: 8px; selection-background-color: %(accent)s;
    selection-color: %(sur_accent)s; }
QLineEdit, QDateEdit, QTimeEdit { padding: 0 8px; min-height: 28px; }
QPlainTextEdit, QTextEdit { padding: 5px 4px; }
QLineEdit:focus, QDateEdit:focus, QTimeEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {
    border-color: %(anneau)s; }
QLineEdit:disabled, QDateEdit:disabled { color: %(desactive)s; }
QLineEdit#nu, QPlainTextEdit#nu { background: transparent; border: none; padding: 0; }
QLineEdit[douteux="true"], QDateEdit[douteux="true"] { border-color: %(orange)s; }
QTableWidget[douteux="true"] { border: 2px solid %(orange)s; }
QComboBox { background: %(remplissage)s; color: %(texte)s; border: 2px solid transparent; border-radius: 8px;
    padding: 0 24px 0 8px; min-height: 28px; }
QComboBox:hover { background: %(remplissage_fort)s; }
QComboBox:focus { border-color: %(anneau)s; }
QComboBox:disabled { color: %(desactive)s; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow { image: none; width: 0; height: 0; }
QComboBox QLineEdit { background: transparent; border: none; padding: 0; }
QDateEdit QLineEdit, QTimeEdit QLineEdit { background: transparent; border: none; padding: 0; min-height: 0; }

QDateEdit::up-button, QDateEdit::down-button, QTimeEdit::up-button, QTimeEdit::down-button { width: 0; height: 0;
    border: none; subcontrol-origin: border; }

/* Tableaux que l'on modifie, listes et dossiers */
QTableWidget, QListWidget, QTreeView { background: %(carte)s; color: %(texte)s; border: 1px solid %(contour)s;
    border-radius: 14px; gridline-color: transparent; outline: none; }
QTableWidget#liste { background: transparent; border: none; }
QTableWidget QLineEdit { background: %(carte)s; border-radius: 4px; min-height: 0; }
QTableWidget::item, QTreeView::item { padding: 4px 10px; border: none; border-bottom: 1px solid %(bord)s; }
QListWidget::item { padding: 6px 10px; border: none; border-radius: 7px; margin: 2px 5px; }
QTableWidget#lignes { background: transparent; border: none; selection-background-color: transparent; }
QTableWidget::item:selected, QTreeView::item:selected { background: %(accent_pale)s; color: %(texte)s; }
QTableWidget#lignes::item, QTableWidget#lignes::item:selected { background: transparent; border: none; }
QListWidget::item:hover { background: %(remplissage)s; }
QListWidget::item:selected { background: %(remplissage_fort)s; color: %(texte)s; }
QHeaderView { background: transparent; }
QHeaderView::section { background: transparent; color: %(secondaire)s; border: none;
    border-bottom: 1px solid %(bord)s; padding: 9px 10px; }
QTableCornerButton::section { background: transparent; border: none; }

/* Divers */
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 11px; margin: 3px; }
QScrollBar:horizontal { background: transparent; height: 11px; margin: 3px; }
QScrollArea#page QScrollBar:vertical { margin: 44px 3px 3px 3px; }
QScrollBar::handle { background: %(remplissage_fort)s; border-radius: 2px; }
QScrollBar::handle:vertical { min-height: 34px; }
QScrollBar::handle:horizontal { min-width: 34px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QProgressBar { background: %(remplissage_fort)s; border: none; border-radius: 2px; max-height: 5px;
    min-height: 5px; }
QProgressBar::chunk { background: %(accent)s; border-radius: 2px; }
QToolTip { background: %(carte)s; color: %(texte)s; border: 1px solid %(bord)s; padding: 12px 15px; }
QCheckBox, QRadioButton { background: transparent; color: %(texte)s; spacing: 9px; }
QRadioButton::indicator { width: 13px; height: 13px; border: 1px solid %(secondaire)s; border-radius: 7px;
    background: transparent; }
QRadioButton::indicator:checked { width: 5px; height: 5px; border: 5px solid %(accent)s; border-radius: 7px;
    background: %(sur_accent)s; }
QSplitter::handle { background: transparent; }
QCalendarWidget QWidget { background: %(carte)s; alternate-background-color: %(carte)s; color: %(texte)s; }
QCalendarWidget QToolButton { font-weight: 600; padding: 6px 10px; margin: 3px; }
QCalendarWidget QToolButton::menu-indicator { image: none; }
QCalendarWidget QAbstractItemView { selection-background-color: %(accent)s; selection-color: %(sur_accent)s;
    outline: none; border: none; }
QMenu { background: %(carte)s; color: %(texte)s; border: 1px solid %(bord)s; padding: 5px; }
QMenu::item { padding: 6px 22px; border-radius: 7px; }
QMenu::item:selected { background: %(accent)s; color: %(sur_accent)s; }
"""


def _sens(style: str) -> str:
    """De droite à gauche : bords, marges et textes changent de côté (Qt ne le fait pas pour la feuille de style)."""
    if not langues.de_droite_a_gauche():
        return style
    style = style.replace("border-right:", "border-left:").replace("text-align: left", "text-align: right")
    return re.sub(r"(padding|margin): ([^\s;]+) ([^\s;]+) ([^\s;]+) ([^\s;]+);", r"\1: \2 \5 \4 \3;", style)


def _schema_windows(appli: QApplication) -> Qt.ColorScheme:
    """Thème choisi dans Windows (Paramètres > Personnalisation > Couleurs)."""
    appli.styleHints().unsetColorScheme()
    return appli.styleHints().colorScheme()


def _porteur() -> QWidget | None:
    """La fenêtre qui porte le style. Jamais l'appli entière : retirer une feuille de l'appli change le style de tout
    ce qui a déjà été affiché, et l'arrêtait net sur Mac."""
    return _fenetre if _fenetre is not None and isValid(_fenetre) else None


def preparer(fenetre: QWidget) -> None:
    """Au début de la fabrication de la fenêtre : c'est elle qui portera le style (voir « habiller »)."""
    global _fenetre
    _fenetre = fenetre


def habiller(fenetre: QWidget) -> None:
    """La fenêtre est assemblée : son style est calculé une seule fois."""
    if _feuille and _fenetre is fenetre:
        fenetre.setStyleSheet(_feuille)


def appliquer(appli: QApplication, nom: str = "sombre") -> None:
    """Applique le thème à toute l'appli : « clair », « sombre » ou « auto » (celui de Windows)."""
    global choisi, _feuille
    choisi = nom if nom in ("clair", "auto") else "sombre"
    if choisi == "auto":
        choisies = CLAIR if _schema_windows(appli) == Qt.ColorScheme.Light else SOMBRE
    else:
        choisies = CLAIR if choisi == "clair" else SOMBRE
        appli.styleHints().setColorScheme(Qt.ColorScheme.Light if choisi == "clair" else Qt.ColorScheme.Dark)
    porteur = _porteur()
    if couleurs == choisies and _feuille and (porteur is None or porteur.styleSheet() == _feuille):
        return                                       # déjà appliqué (au démarrage, après le mot de passe)
    couleurs.clear()
    couleurs.update(choisies)
    charger_police()
    premiere = appli.property("style_pose") is None            # la forme ne change jamais : seules les couleurs
    if premiere:
        appli.setProperty("style_pose", True)
        envers.installer(appli)
        appli.setFont(police())
        appli.setStyle("Fusion")
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: "fond", QPalette.ColorRole.WindowText: "texte", QPalette.ColorRole.Base: "carte",
        QPalette.ColorRole.AlternateBase: "carte", QPalette.ColorRole.Text: "texte",
        QPalette.ColorRole.Button: "carte", QPalette.ColorRole.ButtonText: "texte",
        QPalette.ColorRole.Highlight: "accent", QPalette.ColorRole.HighlightedText: "sur_accent",
        QPalette.ColorRole.ToolTipBase: "carte", QPalette.ColorRole.ToolTipText: "texte",
        QPalette.ColorRole.PlaceholderText: "secondaire", QPalette.ColorRole.Link: "lien",
    }
    for role, cle in roles.items():
        palette.setColor(role, QColor(choisies[cle]))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText, QPalette.ColorRole.WindowText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(choisies["desactive"]))
    _feuille = _sens(_STYLE) % choisies
    if porteur is not None:
        porteur.setStyleSheet("")                    # effacée d'abord : Qt remplace une feuille 5 fois plus lentement
    appli.setPalette(palette)
    if porteur is not None:
        porteur.setStyleSheet(_feuille)
    for famille in ("QAbstractItemView", "QListView", "QTableView", "QTreeView", "QHeaderView", "QTipLabel",
                    "QMenu") if premiere else ():
        appli.setFont(police(12.5 if famille in ("QHeaderView", "QTipLabel") else 14), famille)
