"""Contexte partagé par les pages : base, signal « données modifiées », tâches de fond, notifications.

Les notifications et les rappels s'affichent DANS l'appli (messages discrets, bandeaux « Reporter /
Fait ») ; une notification Windows n'est envoyée que si l'appli est réduite dans la zone de notification.
"""

from __future__ import annotations

import traceback
from datetime import date

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal
from PySide6.QtWidgets import QSystemTrayIcon, QWidget

from .. import rappels
from ..achats import CopieImpossible
from ..base import Base
from .composants import bouton, etiquette, rangee
from .controles import BoutonIcone, Entree, MenuFlou, Surface
from .hote import hote
from ..langues import tr


class _Signaux(QObject):
    termine = Signal(object)
    echec = Signal(str)


class _Tache(QRunnable):
    """Exécute une fonction dans un fil à part ; le résultat revient dans le fil principal."""

    def __init__(self, fonction):
        super().__init__()
        self.fonction = fonction
        self.signaux = _Signaux()

    def run(self):
        try:
            resultat = self.fonction()
        except Exception as exc:  # noqa: BLE001 - l'erreur est renvoyée à l'interface
            traceback.print_exc()
            self.signaux.echec.emit(str(exc) if isinstance(exc, CopieImpossible) else f"{type(exc).__name__} : {exc}")
        else:
            self.signaux.termine.emit(resultat)


class Contexte(QObject):
    modifie = Signal()                 # les données ont changé : les pages se rafraîchissent
    aller = Signal(str)                # demande d'afficher une page du menu
    ouvrir_achat = Signal(int)         # demande d'ouvrir la fiche d'un achat
    colis_ajoute = Signal()            # un colis vient d'être ajouté : vérification immédiate
    reglages_modifies = Signal()       # thème, icône de la zone de notification...
    redemarrer = Signal()              # relancer l'appli (changement de dossier des données)
    restaurer = Signal(str, str)       # restaurer une sauvegarde (chemin, mot de passe de la sauvegarde) puis relancer
    verrouillage = Signal()            # l'appli se verrouille : les services s'arrêtent
    deverrouillage = Signal()          # l'appli est déverrouillée : les services repartent

    def __init__(self, db: Base):
        super().__init__()
        self.db = db
        self.suivi = None              # service de suivi des colis (défini au démarrage)
        self.calendrier = None         # service de synchronisation avec le calendrier Apple
        self.estimateur = None         # service d'estimation de valeur en ligne
        self.ia = None                 # tâches de l'IA locale (Ollama)
        self.traitement = None         # factures déposées : création automatique ou file « À vérifier »
        self.maj = None                # recherche et installation des mises à jour
        self.veille = None             # sauvegarde sur un autre disque, alertes de fin de garantie
        self.fenetre: QWidget | None = None
        self.icone_systeme: QSystemTrayIcon | None = None
        self._taches: set[_Tache] = set()
        self._rappels_affiches: dict[int, QWidget] = {}     # rappels en bandeau, un seul par rappel
        # Base chiffrée : les écritures rapprochées (import, création de plusieurs achats) sont regroupées en une
        # seule réécriture du fichier chiffré ; une vérification régulière rattrape les écritures directes.
        self._ecriture_ratee = False
        self._ecriture = QTimer(self)
        self._ecriture.setSingleShot(True)
        self._ecriture.setInterval(400)
        self._ecriture.timeout.connect(self._sauver)
        self._ecriture_reguliere = QTimer(self)
        self._ecriture_reguliere.setInterval(3000)
        self._ecriture_reguliere.timeout.connect(self._sauver)
        self._jour = date.today()
        self._ecriture_reguliere.timeout.connect(self._nouveau_jour)
        self._ecriture_reguliere.start()
        if hasattr(db, "ecriture_differee"):
            db.ecriture_differee = self._ecriture.start

    def _sauver(self) -> None:
        if not getattr(self.db, "ouverte", False):
            return
        try:
            self.db.sauver()
            self._ecriture_ratee = False
        except OSError as exc:                 # disque plein, débranché... : un seul message, et on réessaie
            if not self._ecriture_ratee:
                self._ecriture_ratee = True
                self._message(tr("Vos derniers changements n'ont pas pu être enregistrés ({0}). Vérifiez qu'il reste de "
                                 "la place sur le disque. L'appli réessaie toute seule.", exc.strerror or
                                 type(exc).__name__), "urgent")

    def _nouveau_jour(self) -> None:
        """Appli restée ouverte après minuit : les « encore 5 jours » se remettent à jour."""
        if self._jour != date.today() and self.db.ouverte:
            self._jour = date.today()
            self.modifie.emit()

    # --- tâches de fond -------------------------------------------------------------------

    def en_fond(self, fonction, quand_fini=None, si_echec=None) -> None:
        """Lance `fonction` hors du fil principal (réseau, OCR). Elle ne doit pas toucher à la base."""
        tache = _Tache(fonction)
        self._taches.add(tache)       # garde la tâche en vie jusqu'à son retour

        def fini(resultat):
            self._taches.discard(tache)
            if quand_fini:
                quand_fini(resultat)

        def echec(message):
            self._taches.discard(tache)
            if si_echec:
                si_echec(message)

        tache.signaux.termine.connect(fini)
        tache.signaux.echec.connect(echec)
        tache.setAutoDelete(False)
        QThreadPool.globalInstance().start(tache)

    # --- notifications --------------------------------------------------------------------

    def fenetre_visible(self) -> bool:
        return self.fenetre is not None and self.fenetre.isVisible() and not self.fenetre.isMinimized()

    def notifications_windows(self) -> bool:
        """Option « Notifications Windows » des Paramètres (activée par défaut)."""
        return self.db.param_oui("notifications_windows", True)

    def notifier(self, titre: str, message: str, niveau: str = "info") -> None:
        """Message dans l'appli ; si elle est réduite dans la zone de notification, notification Windows
        (sauf si elle est désactivée dans les Paramètres). Jamais de fenêtre séparée.
        Appli verrouillée : rien n'est affiché (aucune donnée ne doit apparaître)."""
        if not self.db.ouverte:
            return
        self._message(f"{titre} : {message}", niveau)
        if not self.fenetre_visible():
            self._notification_windows(titre, message, niveau)

    def afficher_rappel(self, rappel) -> None:
        """Rappel avec « Reporter » et « Fait », en bandeau en haut de l'appli (et notification Windows
        si l'appli est réduite)."""
        if rappel["id"] in self._rappels_affiches or not self.db.ouverte:
            return
        h = hote()
        if h is not None:
            bandeau = BandeauRappel(self, rappel)
            self._rappels_affiches[rappel["id"]] = bandeau
            bandeau.ferme.connect(lambda ident=rappel["id"]: self._rappels_affiches.pop(ident, None))
            h.bandeau(bandeau)
        if not self.fenetre_visible():
            self._notification_windows(rappel["titre"], tr("Ouvrez l'appli pour « Reporter » ou « Fait »."),
                                       "attention")

    def _message(self, texte: str, niveau: str) -> None:
        h = hote()
        if h is not None:
            h.message(texte, {"urgent": "rouge", "attention": "orange"}.get(niveau, "info"))

    def _notification_windows(self, titre: str, message: str, niveau: str) -> None:
        if not self.notifications_windows():
            return
        if self.icone_systeme is not None and self.icone_systeme.isVisible() and QSystemTrayIcon.supportsMessages():
            icone = QSystemTrayIcon.MessageIcon.Warning if niveau in ("urgent", "attention") \
                else QSystemTrayIcon.MessageIcon.Information
            self.icone_systeme.showMessage(titre, message, icone, 12000)


class BandeauRappel(Surface):
    """Un rappel à traiter, affiché en haut de l'appli : « Reporter » ou « Fait »."""

    ferme = Signal()

    def __init__(self, ctx: Contexte, rappel):
        super().__init__()
        self.ctx = ctx
        self.rappel_id = rappel["id"]
        details = ", ".join(x for x in (rappels.libelle_lien(ctx.db, rappel), rappel["notes"] or "") if x)
        texte = etiquette(rappel["titre"] + (f" : {details}" if details else ""), retour_ligne=True)
        reporter = bouton(tr("Reporter"), court=True)
        reporter.clicked.connect(lambda _=False: MenuFlou.montrer(reporter, [
            Entree(libelle, lambda d=duree: self._reporter(d)) for libelle, duree in rappels.REPORTS.items()],
            a_droite=True))
        masquer = BoutonIcone("croix", tr("Masquer (le rappel reste à faire)"), self.fermer, 28, 14)
        self.setLayout(rangee(texte, reporter, bouton(tr("Fait"), self._fait, principal=True, court=True), masquer))
        self.layout().setStretch(0, 1)
        self.layout().setContentsMargins(16, 10, 10, 10)

    def fermer(self) -> None:
        self.hide()
        self.ferme.emit()
        h = hote()
        if h is not None:
            h.bandeau_retire()
        self.deleteLater()

    def _reporter(self, duree) -> None:
        rappels.reporter(self.ctx.db, self.rappel_id, duree)
        self.ctx.modifie.emit()
        self.fermer()

    def _fait(self) -> None:
        rappels.marquer_fait(self.ctx.db, self.rappel_id)
        self.ctx.modifie.emit()
        self.fermer()
