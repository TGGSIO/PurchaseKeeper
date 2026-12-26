"""Mises à jour, côté interface : recherche au démarrage, question « Installer / Plus tard », avancement."""

from __future__ import annotations

import sys
import threading
import webbrowser
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QObject, QTimer, Signal

from .. import mise_a_jour as maj
from ..langues import tr
from .composants import confirmer
from .hote import hote, message


class ServiceMaj(QObject):
    change = Signal()                             # l'état affiché dans les Réglages a changé
    pret = Signal()                               # nouveau fichier contrôlé : fermer, remplacer, relancer
    _trouve = Signal(object, bool)
    _rate = Signal(str)
    _avance = Signal(int)
    _telecharge = Signal()

    def __init__(self, ctx, exe: Path | None = None):
        super().__init__()
        self.ctx = ctx
        self.exe = exe                            # précisé seulement par les tests
        self.texte, self.niveau = "", "aide"
        self.nouveaute: maj.Nouveaute | None = None
        self.installable = self.occupe = self.installation = False
        self._proposee = ""
        self._arret = threading.Event()
        self._trouve.connect(self._resultat)
        self._rate.connect(self._echec)
        self._avance.connect(lambda p: self._etat(tr("Téléchargement, {0} %", p)))
        self._telecharge.connect(self._attendre_calme)
        QCoreApplication.instance().aboutToQuit.connect(self._arret.set)

    def _etat(self, texte: str, niveau: str = "aide") -> None:
        self.texte, self.niveau = texte, niveau
        self.change.emit()

    def _fil(self, travail) -> None:
        def executer() -> None:
            try:
                travail()
            except maj.Arrete:
                pass
            except Exception as exc:  # noqa: BLE001 - pas d'Internet, GitHub en panne, disque plein...
                if not self._arret.is_set():
                    self._rate.emit(type(exc).__name__)
        threading.Thread(target=executer, daemon=True, name="mise-a-jour").start()

    # --- recherche --------------------------------------------------------------------------

    def au_demarrage(self) -> None:
        if maj.automatique():
            self.chercher(demande=False)

    def chercher(self, demande: bool = True) -> None:
        if self.occupe or self.installation:
            return
        self.occupe = True
        self._etat(tr("Recherche en cours…"))

        def travail() -> None:
            resultat = maj.chercher()
            if not self._arret.is_set():
                self._trouve.emit(resultat, demande)
        self._fil(travail)

    def _resultat(self, n, demande: bool) -> None:
        self.occupe, self.nouveaute = False, n
        if n is None:
            self._etat(tr("L'appli est à jour."), "ok")
            return
        self.installable = maj.peut_installer(n, self.exe)
        self._etat(tr("La version {0} est disponible.", n.version), "ok")
        if not demande and not maj.refusee_recemment(n.version):
            self._proposer()

    def _echec(self, erreur: str) -> None:
        if self.installation:
            self.installation = False
            self._etat(tr("La mise à jour a échoué. Rien n'a changé, vous pouvez réessayer."), "rouge")
            if self.ctx.db.ouverte:
                message(self.texte, "rouge")
        else:
            self.occupe = False
            self._etat(tr("Recherche impossible. Vérifiez votre connexion Internet."), "orange")

    # --- question ---------------------------------------------------------------------------

    def _calme(self) -> bool:
        """Rien d'ouvert ni en cours : on peut poser une question ou fermer l'appli sans rien faire perdre."""
        h, ctx = hote(), self.ctx
        return not ((h is not None and (h.panneaux or h.barre is not None))
                    or (ctx.traitement is not None and ctx.traitement.en_cours())
                    or (ctx.ia is not None and ctx.ia.en_cours()))

    def _proposer(self) -> None:
        n = self.nouveaute
        if n is None or self.installation or self._proposee == n.version or self._arret.is_set():
            return
        if not self.ctx.db.ouverte or not self._calme():
            QTimer.singleShot(3000, self._proposer)      # verrouillée, ou une fiche est ouverte : plus tard
            return
        self._proposee = n.version
        texte = (tr("L'appli va se fermer, se mettre à jour, puis se rouvrir. Vos données ne changent pas.")
                 if self.installable else tr("Téléchargez-la sur sa page, puis remplacez l'ancien fichier."))
        oui = confirmer(None, tr("La version {0} est disponible", n.version), texte,
                        tr("Installer") if self.installable else tr("Voir la page"), tr("Plus tard"))
        if oui:
            self.accepter()
        elif self.ctx.db.ouverte:                 # (fermée par le verrouillage : ce n'est pas un refus)
            maj.plus_tard(n.version)
        else:
            self._proposee = ""
            QTimer.singleShot(3000, self._proposer)

    # --- installation -----------------------------------------------------------------------

    def accepter(self) -> None:
        n = self.nouveaute
        if n is None or self.installation:
            return
        if not self.installable:
            webbrowser.open(n.page)
            return
        self.installation = True
        self._etat(tr("Téléchargement, {0} %", 0))
        message(tr("La mise à jour se télécharge. L'appli redémarrera toute seule."))
        exe, dernier = self.exe or Path(sys.executable), [0]

        def avance(p: int) -> None:
            if p != dernier[0]:
                dernier[0] = p
                self._avance.emit(p)

        def travail() -> None:
            maj.telecharger(n, exe, avance, self._arret)
            self._telecharge.emit()
        self._fil(travail)

    def _attendre_calme(self) -> None:
        if self._arret.is_set():
            return
        if self._calme():
            self.pret.emit()
            return
        texte = tr("Mise à jour prête. Terminez ce qui est ouvert, puis l'appli redémarrera.")
        if self.texte != texte:
            self._etat(texte)
        QTimer.singleShot(1000, self._attendre_calme)
