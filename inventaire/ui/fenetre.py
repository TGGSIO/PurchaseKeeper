"""Fenêtre principale (style « MediaGrabber », décembre 2026).

- à gauche : une barre de 212 pixels avec le nom de l'appli, 6 pages (Accueil, Achats, Factures, Garanties, Dépenses,
  Réglages) et, en bas, le thème et le verrouillage. Les garanties qui se terminent bientôt y sont comptées en orange ;
- à droite : la page, centrée. La recherche et les deux ajouts sont en grand sur l'Accueil, en petit ailleurs ;
- tout s'affiche dans cette fenêtre (feuilles, menus, messages) ; fermer la fenêtre quitte l'appli.

Retiré : icône près de l'horloge, historique « Messages », palette Ctrl+K, pages Projets, Colis,
Retours, Revente, Souhaits, Abonnements, Magasins, Rappels, Assistant IA.
"""

from __future__ import annotations

import time
from datetime import date

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QAbstractButton, QApplication, QButtonGroup, QStackedWidget, QWidget

from .. import NOM_APPLI, achats, chemins, securite, stats
from ..outils import euro, pluriel
from . import logo, mouvement, theme
from .cadre import HAUT, FenetreSansBarre
from .composants import bouton, colonne, definir_niveau, etiquette, rangee
from .controles import (BoutonCode, BoutonIcone, ChampRecherche, Entree, Geste, MenuFlou, anneau, au_clavier,
                        dessiner_icone, ecrire, flouter, peintre, rond)
from .contexte import Contexte
from .envers import miroir
from .hote import Hote, ZoneContenu
from .pages.accueil import PageAccueil
from .pages.achats import PageAchats
from .pages.depenses import PageDepenses
from .pages.factures import PageFactures
from .pages.garanties import PageGaranties
from .pages.parametres import PageParametres, changer_langue
from .. import langues
from ..langues import tr

# (identifiant, libellé, icône, page)
MENU = [
    ("accueil", tr("Accueil"), "accueil", PageAccueil),
    ("achats", tr("Achats"), "achats", PageAchats),
    ("factures", tr("Factures"), "factures", PageFactures),
    ("garanties", tr("Garanties"), "garanties", PageGaranties),
    ("depenses", tr("Dépenses"), "depenses", PageDepenses),
    ("parametres", tr("Réglages"), "parametres", PageParametres),
]
THEMES = (("clair", tr("Clair")), ("sombre", tr("Sombre")), ("auto", tr("Automatique (suit Windows)")))

# Une garantie « se termine bientôt » quand il lui reste moins de ce nombre de jours (comme avant).
JOURS_BIENTOT = 90


def icone_appli() -> QIcon:
    fichier = chemins.ressource("ressources/icone.ico")
    if fichier.is_file():
        icone = QIcon(str(fichier))
        if not icone.isNull():
            return icone
    return QIcon(logo.dessiner(256))


def garanties_bientot(db, jour: date | None = None) -> list[tuple]:
    """Objets possédés dont la garantie est encore valable mais se termine dans moins de JOURS_BIENTOT jours."""
    jour = jour or date.today()
    liste = [(a, achats.garantie(a, jour)) for a in achats.possedes(db)]
    liste = [(a, g) for a, g in liste if g.active and g.jours_restants < JOURS_BIENTOT]
    return sorted(liste, key=lambda couple: couple[1].jours_restants)


class BoutonLateral(QAbstractButton):
    """Une page, dans la barre de gauche : son icône, son nom, et un nombre s'il y a quelque chose à surveiller."""

    def __init__(self, libelle: str, icone: str):
        super().__init__()
        self.setText(libelle)
        self.icone, self.nombre = icone, 0
        self._clavier = False
        self.setAccessibleName(libelle)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34)

    def definir_nombre(self, nombre: int, aide: str = "") -> None:
        self.nombre = nombre
        self.setToolTip(aide)
        self.setAccessibleName(self.text() + (f", {aide}" if aide else ""))
        self.update()

    def sizeHint(self) -> QSize:                        # noqa: N802
        return QSize(192, 34)

    def focusInEvent(self, evenement):                  # noqa: N802
        self._clavier = au_clavier(evenement)
        super().focusInEvent(evenement)

    def paintEvent(self, _):                            # noqa: N802
        p, r = peintre(self), QRectF(self.rect())
        miroir(p, r)
        if self.isChecked() or self.underMouse():
            rond(p, r, 8, "remplissage_fort" if self.isChecked() else "remplissage")
        if self.hasFocus() and self._clavier:
            anneau(p, r, 8)
        dessiner_icone(p, self.icone, 10, 7.5, 19, "lien")
        ecrire(p, QRectF(39, 0, r.width() - 72, 34), self.text(), theme.police(14, 500 if self.isChecked() else 400))
        if self.nombre:
            ecrire(p, QRectF(r.width() - 40, 0, 30, 34), str(self.nombre), theme.police(13, 500), "orange",
                   Qt.AlignmentFlag.AlignRight)
        p.end()


class BandeHaut(QWidget):
    """Bande de 40 pixels en haut de la page. Elle n'apparaît que quand on a défilé : ce qui passe dessous est flouté."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedHeight(HAUT)
        self._image = QPixmap()
        self.zone = None
        self.hide()

    def suivre(self, defilement) -> None:
        """`defilement` : la zone qui défile dans la page affichée."""
        if self.zone is not None:
            self.zone.verticalScrollBar().valueChanged.disconnect(self.actualiser)
        self.zone = defilement
        if defilement is not None:
            defilement.verticalScrollBar().valueChanged.connect(self.actualiser)
        self.actualiser()

    def actualiser(self, *_) -> None:
        defile = self.zone is not None and self.zone.verticalScrollBar().value() > 0
        if defile:
            vue = self.zone.viewport()
            self._image = flouter(vue.grab(QRect(0, 0, vue.width(), HAUT)), 20)
        self.setVisible(defile)
        self.update()

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        p.drawPixmap(0, 0, self._image)
        p.fillRect(self.rect(), theme.couleur("barre"))
        p.end()


_TOUCHE, _CLIC = QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress
_SOURIS, _MOLETTE = QEvent.Type.MouseMove, QEvent.Type.Wheel


class Inactivite(QObject):
    """Verrouillage automatique après un délai sans clavier ni souris (Réglages > Sécurité : 5, 15, 30 min
    ou jamais)."""

    CHOIX = ((5, tr("5 minutes")), (15, tr("15 minutes")), (30, tr("30 minutes")), (0, tr("Jamais")))
    au_clavier = False                 # vrai juste après Tab : le menu montre alors où l'on est

    def __init__(self, fenetre: "Fenetre"):
        super().__init__(fenetre)
        self.fenetre = fenetre
        self.derniere = time.monotonic()
        Geste.souris = False
        QApplication.instance().installEventFilter(self)
        self.minuterie = QTimer(self)
        self.minuterie.setInterval(15000)
        self.minuterie.timeout.connect(self.verifier)
        self.minuterie.start()

    def reinitialiser(self) -> None:
        self.derniere = time.monotonic()

    def arreter(self) -> None:
        """À appeler avant de détruire la fenêtre : le filtre posé sur toute l'appli ne doit jamais être appelé
        pendant sa destruction (plantage de Python)."""
        self.minuterie.stop()
        QApplication.instance().removeEventFilter(self)

    def eventFilter(self, objet, evenement):          # noqa: N802
        genre = evenement.type()                      # appelé pour chaque événement de l'appli : le plus court possible
        if genre is _TOUCHE:
            self.derniere = time.monotonic()
            Inactivite.au_clavier = evenement.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab)
            Geste.souris = False
        elif genre is _CLIC:
            self.derniere = time.monotonic()
            Inactivite.au_clavier = False
            Geste.souris = True
        elif genre is _SOURIS or genre is _MOLETTE:
            self.derniere = time.monotonic()
        return False

    def delai_minutes(self) -> float:
        return self.fenetre.db.param_nombre("verrou_minutes", 15)

    def verifier(self) -> None:
        f = self.fenetre
        if f.verrouillee or not f.securite_active():
            return
        delai = self.delai_minutes()
        if delai > 0 and time.monotonic() - self.derniere >= delai * 60:
            f.verrouiller()


class EnTete(QWidget):
    """Haut de l'Accueil : le titre, ce que contient l'inventaire, les deux ajouts, et la recherche."""

    def __init__(self, fenetre: "Fenetre"):
        super().__init__()
        self.fenetre = fenetre
        self.resume = etiquette("", "discret", retour_ligne=True)
        self.b_facture = bouton(tr("Ajouter une facture"), fenetre.ajouter_facture, principal=True,
                                aide=tr("Choisir un PDF ou une photo de facture : l'appli la lit et crée l'achat. "
                                     "Vous pouvez aussi la glisser n'importe où dans la fenêtre."))
        self.b_achat = bouton(tr("Ajouter un achat"), fenetre.ajouter_achat, aide=tr("Saisir un achat à la main"))
        self.zone_recherche = ChampRecherche(tr("Rechercher un achat, un magasin, un numéro de série"))
        self.recherche = self.zone_recherche.champ
        self.recherche.textChanged.connect(self._chercher)
        haut = rangee(colonne(etiquette(tr("Accueil"), "titre"), self.resume, espace=4), self.b_achat, self.b_facture,
                      espace=9)
        haut.setStretch(0, 1)
        for b in (self.b_achat, self.b_facture):
            haut.setAlignment(b, Qt.AlignmentFlag.AlignBottom)
        self.setLayout(colonne(haut, self.zone_recherche, espace=18))

    def _chercher(self, texte: str) -> None:
        """Dès la première lettre, la page Achats prend le relais (et le curseur avec)."""
        page = self.fenetre.pages.get("achats")
        if page is None or page.recherche.text() == texte:
            return
        page.chercher(texte)
        if texte.strip() and self.fenetre.page_courante() != "achats":
            self.fenetre.chercher()

    def suivre(self, texte: str) -> None:
        """La recherche a changé dans la page Achats : ce champ montre toujours la même chose."""
        if self.recherche.text() != texte:
            self.recherche.setText(texte)

    def rafraichir(self) -> None:
        db = self.fenetre.db
        if not db.ouverte:
            return
        jour = date.today()
        nombre = db.valeur("SELECT COUNT(*) FROM achats", (), 0)
        self.resume.setText(tr("{0}, {1} dépensés en {2}", pluriel(nombre, 'objet'),
                               euro(stats.total_annee(db, jour.year)), jour.year))
        bientot = garanties_bientot(db, jour)
        aide = ""
        if bientot:
            aide = (tr("{0} dans moins de 3 mois. La plus proche : {1}, le {2}.",
                       pluriel(len(bientot), 'garantie se termine', 'garanties se terminent'), bientot[0][0]['nom'],
                       f"{bientot[0][1].fin:%d/%m/%Y}"))
        self.fenetre.boutons["garanties"].definir_nombre(len(bientot), aide)


class Depot(QWidget):
    """« Déposez la facture » : voile flouté sur toute la page pendant qu'on y glisse un fichier."""

    def __init__(self, zone: QWidget):
        super().__init__(zone)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._image = QPixmap()
        self.hide()

    def montrer(self) -> None:
        self.setGeometry(self.parentWidget().rect())
        self._image = flouter(self.parentWidget().grab())
        self.show()
        self.raise_()

    def paintEvent(self, _):                            # noqa: N802
        p = peintre(self)
        p.drawPixmap(0, 0, self._image)
        p.fillRect(self.rect(), theme.couleur("barre"))
        y, centre = self.height() / 2 - 60, Qt.AlignmentFlag.AlignHCenter
        dessiner_icone(p, "depot", self.width() / 2 - 22, y, 44, "lien", 1.2)
        ecrire(p, QRectF(0, y + 58, self.width(), 28), tr("Déposez la facture"), theme.police(20, 600), cote=centre)
        ecrire(p, QRectF(0, y + 90, self.width(), 20), tr("PDF, JPG ou PNG, un ou plusieurs fichiers : l'appli crée l'achat"),
               theme.police(14), "secondaire", centre)
        p.end()


class Fenetre(FenetreSansBarre):
    def __init__(self, ctx: Contexte):
        super().__init__()
        self.ctx = ctx
        self.db = ctx.db
        ctx.fenetre = self
        self._quitter_vraiment = False
        self._change_theme = False
        theme.preparer(self)
        self.setWindowTitle(NOM_APPLI)
        self.setWindowIcon(icone_appli())
        self.resize(1160, 800)
        self.setMinimumSize(900, 620)

        # La fenêtre montre soit le contenu de l'appli, soit un écran de sécurité (création du mot de passe,
        # verrouillage) : jamais les deux, et jamais une fenêtre séparée.
        self.coque = QStackedWidget()
        self.setCentralWidget(self.coque)
        self.contenu: QWidget | None = None
        self.pages: dict[str, QWidget] = {}
        self.ecran_verrou = None
        self.ecran_creation = None
        self.hote = None
        self.entete: EnTete | None = None
        ctx.icone_systeme = None               # plus d'icône près de l'horloge
        self.inactivite = Inactivite(self)
        QApplication.instance().styleHints().colorSchemeChanged.connect(self.suivre_windows)
        if ctx.db.ouverte:
            self._construire_contenu()
        elif securite.configure(chemins.dossier_donnees()):
            self.afficher_verrou()
        else:
            self.afficher_creation()
        theme.habiller(self)

    def _construire_contenu(self) -> None:
        ctx = self.ctx
        self.pile = QStackedWidget()
        self.boutons: dict[str, BoutonLateral] = {}
        self.pages: dict[str, QWidget] = {}
        groupe = QButtonGroup(self)
        groupe.setExclusive(True)
        self.menu = menu = QWidget()
        menu.setObjectName("menu")
        menu.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        menu.setFixedWidth(212)
        nom = etiquette(NOM_APPLI, "nomAppli")
        nom.setContentsMargins(10, 0, 0, 0)
        disposition = colonne(nom, 15, espace=2)
        disposition.setContentsMargins(10, 14, 10, 10)
        for ident, libelle, icone, classe in MENU:
            page = classe(ctx)
            self.pages[ident] = page
            self.pile.addWidget(page)
            b = BoutonLateral(libelle, icone)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, n=ident: self.aller(n))
            groupe.addButton(b)
            self.boutons[ident] = b
            disposition.addWidget(b)
        self.b_theme = BoutonIcone("lune", tr("Thème"), self._menu_theme, cote=36)
        self.b_langue = BoutonCode(langues.langue.upper(), f"{tr('Langue')} : {langues.LANGUES[langues.langue]}",
                                   self._menu_langue)
        self.b_verrouiller = BoutonIcone("cadenas", tr("Verrouiller"), self.verrouiller, cote=36)
        self.b_verrouiller.setToolTip(tr("Verrouiller : cache tout et demande le mot de passe"))
        disposition.addStretch(1)
        disposition.addLayout(rangee(self.b_theme, self.b_langue, self.b_verrouiller, None, espace=2))
        menu.setLayout(disposition)

        # Les pages, et par-dessus : panneaux, confirmations et messages (aucune fenêtre séparée).
        self.entete = EnTete(self)
        self.pages["accueil"].poser_entete(self.entete)
        self.pages["achats"].recherche.textChanged.connect(self.entete.suivre)
        self.zone = ZoneContenu(self.pile)
        self.bande = BandeHaut(self.pile)
        self.zone.redimensionnee = self._placer_bande
        self.hote = Hote(self, self.zone)
        self.destroyed.connect(self.hote.detacher)
        # Une facture glissée n'importe où dans la fenêtre crée l'achat (ou rejoint la file « À vérifier »).
        self.setAcceptDrops(True)
        self.calque = Depot(self.zone)
        centre = QWidget()
        centre.setObjectName("fond")
        centre.setLayout(rangee(menu, self.zone, espace=0))
        self.contenu = centre
        self.coque.addWidget(centre)
        self.coque.setCurrentWidget(centre)
        ctx.aller.connect(self.aller)
        ctx.reglages_modifies.connect(self.appliquer_reglages)
        ctx.modifie.connect(self.entete.rafraichir)
        self.appliquer_reglages()
        self.entete.rafraichir()
        self.aller("accueil")
        self.boutons_devant()

    def _placer_bande(self) -> None:
        self.bande.setFixedWidth(self.pile.width())
        self.bande.move(0, 0)
        self.bande.actualiser()

    # --- sécurité : création du mot de passe, verrouillage ----------------------------------

    @property
    def verrouillee(self) -> bool:
        return not self.ctx.db.ouverte

    def securite_active(self) -> bool:
        return securite.coffre() is not None

    def afficher_creation(self) -> None:
        from .verrou import EcranCreation
        self.ecran_creation = EcranCreation()
        self.ecran_creation.pret.connect(self._creation_terminee)
        self.coque.addWidget(self.ecran_creation)
        self.coque.setCurrentWidget(self.ecran_creation)
        self.ecran_creation.nouveau.mdp.setFocus()

    def _creation_terminee(self, coffre, rapport) -> None:
        self.coque.removeWidget(self.ecran_creation)
        self.ecran_creation.deleteLater()
        self.ecran_creation = None
        self._deverrouiller(coffre)
        if self.hote is not None:
            texte = tr("Mot de passe créé : vos données sont maintenant chiffrées sur le disque.")
            if rapport is not None and rapport.copie is not None:
                texte += tr(" Une copie NON chiffrée a été gardée par sécurité dans le dossier des données.")
            self.hote.message(texte, "ok", duree=20000)

    def afficher_verrou(self) -> None:
        from .verrou import EcranVerrou
        if self.ecran_verrou is None:
            self.ecran_verrou = EcranVerrou()
            self.ecran_verrou.deverrouille.connect(self._deverrouiller)
            self.coque.addWidget(self.ecran_verrou)
        self.ecran_verrou.preparer()
        self.coque.setCurrentWidget(self.ecran_verrou)
        self.ecran_verrou.mdp.setFocus()

    def verrouiller(self) -> None:
        """Cache tout, ferme la base (après avoir écrit les derniers changements) et efface la clé de la mémoire."""
        if not self.securite_active() or self.verrouillee:
            return
        self.ctx.verrouillage.emit()                # les tâches de fond s'arrêtent
        if self.hote is not None:
            self.hote.tout_effacer()
        self.afficher_verrou()                      # l'écran de verrouillage d'abord : plus rien d'affiché
        self.ctx.db.verrouiller()
        securite.verrouiller()                      # clé effacée, fichiers déchiffrés temporaires supprimés

    def _deverrouiller(self, coffre) -> None:
        try:
            self.ctx.db.ouvrir(coffre)
        except Exception as exc:  # noqa: BLE001 - base abîmée : on le dit sans rien modifier
            coffre.oublier()
            if self.ecran_verrou is None:
                self.afficher_verrou()
            self.ecran_verrou.etat.setText(tr("La base de données ne peut pas être ouverte ({0}). Une "
                                              "copie récente se trouve dans le sous-dossier « sauvegardes ».",
                                              type(exc).__name__))
            definir_niveau(self.ecran_verrou.etat, "rouge")
            return
        securite.activer(coffre)
        if self.contenu is None:
            self._construire_contenu()
        else:
            self.coque.setCurrentWidget(self.contenu)
            self.ctx.modifie.emit()                 # les pages se remettent à jour
        self.inactivite.reinitialiser()
        self.ctx.deverrouillage.emit()

    # --- navigation et actions courantes ----------------------------------------------------

    def aller(self, nom: str) -> None:
        """Affiche une page. Ses panneaux encore ouverts (s'il y en a) réapparaissent avec elle."""
        if nom not in self.pages:
            return
        avant = mouvement.photo(self.zone) if nom != self.page_courante() else None
        self.boutons[nom].setChecked(True)
        self.pile.setCurrentWidget(self.pages[nom])
        for _ in range(6):                             # tout est à sa place dès la première image, sans saut
            QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
        self.bande.suivre(getattr(self.pages[nom], "defilement", None))
        self.bande.raise_()
        self.hote.changer_page(nom)
        mouvement.fondu(self.zone, avant, mouvement.PAGE)

    def page_courante(self) -> str:
        return next((n for n, p in self.pages.items() if p is self.pile.currentWidget()), "")

    def chercher(self) -> None:
        """Recherche d'un achat, depuis n'importe quelle page : le curseur va dans le champ de la page Achats."""
        if self.verrouillee:
            return
        self.aller("achats")
        self.pages["achats"].recherche.setFocus(Qt.FocusReason.OtherFocusReason)

    def ajouter_facture(self) -> None:
        from .choix_fichier import choisir_fichiers
        if self.verrouillee:
            return
        fichiers = choisir_fichiers(tr("Ajouter des factures"), (".pdf", ".jpg", ".jpeg", ".png"))
        if fichiers:
            self.ctx.traitement.deposer([str(f) for f in fichiers])

    def ajouter_achat(self) -> None:
        if self.verrouillee:
            return
        self.aller("achats")
        self.pages["achats"].ajouter()

    # --- facture déposée ou collée n'importe où ---------------------------------------------

    def _factures_glissees(self, evenement) -> list[str]:
        donnees = evenement.mimeData()
        if self.verrouillee or self.hote is None:
            return []
        if not donnees.hasUrls() or self.hote.dessus() is not None:     # un panneau ouvert a ses propres zones
            return []
        return [u.toLocalFile() for u in donnees.urls()
                if u.isLocalFile() and u.toLocalFile().lower().endswith((".pdf", ".jpg", ".jpeg", ".png"))]

    def dragEnterEvent(self, evenement):               # noqa: N802
        if self._factures_glissees(evenement):
            evenement.acceptProposedAction()
            self.calque.montrer()

    def dragLeaveEvent(self, evenement):               # noqa: N802
        self.calque.hide()

    def dropEvent(self, evenement):                    # noqa: N802
        self.calque.hide()
        fichiers = self._factures_glissees(evenement)
        if fichiers:
            evenement.acceptProposedAction()
            self.ctx.traitement.deposer(fichiers)

    def keyPressEvent(self, evenement):                # noqa: N802
        """Ctrl+V hors d'un champ de texte (et sans panneau ouvert) : l'image ou les fichiers copiés sont
        traités comme une facture déposée."""
        from PySide6.QtGui import QKeySequence
        if evenement.matches(QKeySequence.StandardKey.Paste) and not self.verrouillee and self.hote is not None \
                and self.hote.dessus() is None:
            self.coller_facture()
        else:
            super().keyPressEvent(evenement)

    def coller_facture(self) -> None:
        from .fichiers import ZoneFichiers
        zone = ZoneFichiers("", (".pdf", ".jpg", ".jpeg", ".png"))
        zone.fichiers.connect(self.ctx.traitement.deposer)
        zone.coller()
        zone.deleteLater()

    def appliquer_reglages(self) -> None:
        """Après un changement de réglage ou de thème."""
        if self.contenu is None:
            return
        self.menu.update()
        self.b_theme.icone = "soleil" if theme.sombre() else "lune"
        self.b_theme.update()
        self.b_verrouiller.setVisible(self.securite_active())
        if self.entete is not None:
            self.entete.rafraichir()

    def _menu_theme(self) -> None:
        choisi = self.db.param("theme", "sombre")
        MenuFlou.montrer(self.b_theme, [Entree(libelle, lambda n=nom: self.choisir_theme(n), nom == choisi)
                                        for nom, libelle in THEMES])

    def _menu_langue(self) -> None:
        MenuFlou.montrer(self.b_langue, [Entree(nom, lambda c=code: self.choisir_langue(c), code == langues.langue)
                                         for code, nom in langues.LANGUES.items()], largeur=170)

    def choisir_langue(self, code: str) -> None:
        if code != langues.langue:
            changer_langue(self, self.ctx, code)

    def choisir_theme(self, nom: str) -> None:
        """Mémorise le thème, puis l'applique."""
        self.db.definir_param("theme", nom)
        self.changer_theme(nom)
        self.ctx.modifie.emit()

    def changer_theme(self, nom: str) -> None:
        """Applique un thème, avec un court fondu sur toute la fenêtre."""
        avant = mouvement.photo(self.coque)
        self._change_theme = True
        try:
            theme.appliquer(QApplication.instance(), nom)
        finally:
            self._change_theme = False
        self.teinter_cadre()
        self.appliquer_reglages()
        self.bande.actualiser() if self.contenu is not None else None
        mouvement.fondu(self.coque, avant, mouvement.THEME)

    def suivre_windows(self, *_) -> None:
        """Windows passe du clair au sombre (ou l'inverse) : suivi seulement avec le réglage « automatique »."""
        if theme.choisi == "auto" and not self._change_theme:
            self.changer_theme("auto")

    # --- fenêtre ----------------------------------------------------------------------------

    def montrer(self) -> None:
        """Ramène la fenêtre au premier plan (appli relancée alors qu'elle tourne déjà)."""
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def quitter(self) -> None:
        self._quitter_vraiment = True
        self.inactivite.arreter()
        self.close()
        QApplication.instance().quit()

    def closeEvent(self, evenement):                   # noqa: N802
        """Fermer la fenêtre quitte l'appli (elle ne reste plus en arrière-plan)."""
        evenement.accept()
        QApplication.instance().quit()
