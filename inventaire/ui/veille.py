"""Ce que l'appli surveille quand elle est ouverte : la sauvegarde sur un autre disque et la fin des garanties."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from .. import achats, alerte_garantie, copie_disque
from ..langues import tr
from .hote import message


class Veille(QObject):
    change = Signal()                             # l'état de la sauvegarde a changé (Réglages)

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.en_cours = False
        self.erreur = False
        self._retard_dit = self._erreur_dite = False
        self._reguliere = QTimer(self)
        self._reguliere.setInterval(30 * 60_000)
        self._reguliere.timeout.connect(self.verifier)
        self._dates = QTimer(self)                # après une série de modifications, une seule mise à jour
        self._dates.setSingleShot(True)
        self._dates.setInterval(1500)
        self._dates.timeout.connect(self.noter_garanties)

    def demarrer(self) -> None:
        self.ctx.modifie.connect(self._dates.start)
        self._reguliere.start()
        if alerte_garantie.delai():
            alerte_garantie.lancer_avec_windows(True)         # l'appli a pu changer de dossier
        self.verifier()

    def verifier(self) -> None:
        if not self.ctx.db.ouverte:
            return
        self.noter_garanties()
        self.prevenir()
        if copie_disque.a_faire():
            self.sauvegarder()

    # --- garanties --------------------------------------------------------------------------

    def _garanties(self) -> list[tuple]:
        liste = [(a, achats.garantie(a, date.today())) for a in achats.possedes(self.ctx.db)]
        return [(a["nom"], g.fin) for a, g in liste if g.active]

    def fins(self) -> list[date]:
        return [fin for _, fin in self._garanties()]

    def noter_garanties(self) -> None:
        if self.ctx.db.ouverte and alerte_garantie.delai():
            alerte_garantie.noter_fins(self.fins())

    def prevenir(self) -> None:
        """Appli ouverte et visible : le message s'affiche dedans, avec le nom de l'objet."""
        if not self.ctx.fenetre_visible():
            return
        fins = alerte_garantie.a_prevenir(dans_appli=True)
        if not fins:
            return
        noms = [nom for nom, fin in self._garanties() if fin in fins]
        if len(noms) == 1:
            texte = tr("La garantie de « {0} » se termine {1}.", noms[0], alerte_garantie.quand(fins[0]))
        else:
            texte = tr("{0} garanties se terminent bientôt", len(fins)) + "."
        message(texte, "orange", (tr("Voir"), lambda: self.ctx.aller.emit("garanties")), 15000)
        alerte_garantie.noter_faites(fins, dans_appli=True)

    # --- sauvegarde sur un autre disque ---------------------------------------------------------

    def choisir(self, dossier: Path | None) -> None:
        copie_disque.definir(dossier)
        self.erreur = False
        self.change.emit()
        if dossier is not None:
            self.sauvegarder(demandee=True)

    def sauvegarder(self, demandee: bool = False) -> None:
        if self.en_cours or not self.ctx.db.ouverte:
            return
        dossier = copie_disque.trouver()
        if dossier is None:
            self.change.emit()
            if copie_disque.en_retard() and not self._retard_dit:
                self._retard_dit = True
                message(tr("La sauvegarde sur l'autre disque date de plus de 3 semaines. Branchez ce disque."), "orange")
            return
        choisi = copie_disque.choisi()
        base, coffre = copie_disque.base_actuelle(self.ctx.db)
        self.en_cours = True
        self.change.emit()

        def fini(cible) -> None:
            self.en_cours = self.erreur = False
            if copie_disque.choisi() == choisi:       # (sinon, le dossier a été changé entre-temps)
                copie_disque.noter_reussie()
            self.change.emit()
            if demandee:
                message(tr("Sauvegarde faite et vérifiée sur l'autre disque."), "ok")

        def echec(_) -> None:
            self.en_cours = False
            if self.ctx.db.ouverte:                   # verrouillée pendant la copie : elle sera refaite, sans alarme
                self.erreur = True
                if demandee or not self._erreur_dite:
                    self._erreur_dite = True
                    message(tr("La sauvegarde sur l'autre disque a échoué. Vérifiez qu'il est branché et qu'il reste "
                               "de la place."), "rouge")
            self.change.emit()

        self.ctx.en_fond(lambda: copie_disque.sauvegarder(dossier, base, coffre), fini, echec)
