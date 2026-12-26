"""IA locale côté interface : tâche de fond (une à la fois), barre de progression avec « Annuler »,
pastilles de couleur et tableau des propositions à cocher.

Toutes les tâches suivent le même chemin : vérification qu'Ollama et le modèle sont là (sinon
« IA locale non disponible »), priorité basse, travail hors du fil principal (sans toucher à la base),
puis retour du résultat dans le fil principal où l'écran le PROPOSE. Rien n'est enregistré sans un clic.
"""

from __future__ import annotations

import threading
import traceback

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QHeaderView, QProgressBar, QTableWidget,
                               QTableWidgetItem, QWidget)

from ..ia import client as client_ia
from ..ia.priorite import BassePriorite
from ..outils import euro
from . import theme
from .composants import bouton, colonne, definir_niveau, etiquette, rangee
from ..langues import tr

COULEURS = {"vert": "ok", "orange": "orange", "rouge": "rouge", "gris": "gris"}
SYMBOLES = {"vert": "●", "orange": "●", "rouge": "●", "gris": "○"}


class _Signaux(QObject):
    progression = Signal(int, int, str)
    termine = Signal(object)
    echec = Signal(str, bool)             # message, IA indisponible ?


class _Travail(QRunnable):
    def __init__(self, service: "ServiceIA", fonction: str, travail, signaux: _Signaux):
        super().__init__()
        self.service, self.fonction, self.travail, self.signaux = service, fonction, travail, signaux
        self.setAutoDelete(False)

    def run(self):
        reglages = self.service.reglages_en_cours
        client = client_ia.Client(reglages, annule=self.service.annulation.is_set, fonction=self.fonction)
        try:
            client.verifier()
            with BassePriorite(reglages.priorite_basse):
                resultat = self.travail(client, lambda fait, total, texte: self.signaux.progression.emit(fait, total, texte))
        except client_ia.Annule:
            self.signaux.echec.emit(tr("Annulé : rien n'a été modifié."), False)
        except client_ia.IAIndisponible as exc:
            client.journaliser(str(exc))
            self.signaux.echec.emit(str(exc), True)
        except Exception as exc:  # noqa: BLE001 - l'erreur est montrée et notée dans le journal de l'IA
            traceback.print_exc()
            client.journaliser(f"{type(exc).__name__} : {exc}")
            self.signaux.echec.emit(tr("Erreur pendant le travail de l'IA ({0} : {1}).", type(exc).__name__, exc), False)
        else:
            self.signaux.termine.emit(resultat)


class ServiceIA(QObject):
    """Lance les tâches d'IA, une à la fois, et publie leur avancement."""

    etat = Signal(bool, int, int, str)     # en cours ?, fait, total, texte

    def __init__(self, ctx):
        super().__init__()
        self.ctx, self.db = ctx, ctx.db
        self.annulation = threading.Event()
        self.reglages_en_cours: client_ia.Reglages | None = None
        self._travail: _Travail | None = None
        self.dernier_message = ""

    def reglages(self) -> client_ia.Reglages:
        return client_ia.reglages(self.db)

    def en_cours(self) -> bool:
        return self._travail is not None

    def fonction_active(self, cle: str) -> tuple[bool, str]:
        r = self.reglages()
        if not r.actif:
            return False, tr("{0} : l'IA locale est désactivée dans les Paramètres.", client_ia.INDISPONIBLE)
        if not r.fonctions.get(cle, True):
            return False, (tr("{0} : la fonction « {1} » est désactivée dans les Paramètres.",
                              client_ia.INDISPONIBLE, client_ia.FONCTIONS[cle]))
        return True, ""

    def lancer(self, fonction: str, travail, quand_fini, si_echec=None, texte: str = "") -> bool:
        """`travail(client, progression)` tourne hors du fil principal. `quand_fini(resultat)` et
        `si_echec(message, indisponible)` reviennent dans le fil principal."""
        actif, raison = self.fonction_active(fonction)
        if not actif:
            if si_echec:
                si_echec(raison, True)
            return False
        if self.en_cours():
            if si_echec:
                si_echec(tr("Une autre tâche de l'IA est déjà en cours : attendez qu'elle finisse ou annulez-la."), False)
            return False
        self.annulation.clear()
        self.reglages_en_cours = self.reglages()
        signaux = _Signaux(self)
        travail_ = _Travail(self, fonction, travail, signaux)

        def fini(resultat):
            self._fin(texte_fin="")
            quand_fini(resultat)

        def echec(message, indisponible):
            self._fin(texte_fin=message)
            if si_echec:
                si_echec(message, indisponible)

        signaux.progression.connect(lambda f, t, x: self.etat.emit(True, f, t, x))
        signaux.termine.connect(fini)
        signaux.echec.connect(echec)
        self._travail = travail_
        self.etat.emit(True, 0, 0, texte or tr("L'IA locale réfléchit…"))
        QThreadPool.globalInstance().start(travail_)
        return True

    def _fin(self, texte_fin: str) -> None:
        if self._travail is not None:
            self._travail.signaux.deleteLater()
        self._travail = None
        self.dernier_message = texte_fin
        self.etat.emit(False, 0, 0, texte_fin)

    def annuler(self) -> None:
        if self.en_cours():
            self.annulation.set()
            self.etat.emit(True, 0, 0, tr("Arrêt en cours…"))


class BarreIA(QWidget):
    """Avancement de la tâche d'IA en cours, avec « Annuler ». Cachée quand rien ne tourne."""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.barre = QProgressBar()
        self.barre.setTextVisible(False)
        self.barre.setFixedWidth(170)
        self.texte = etiquette("", "petit", retour_ligne=True)
        self.annuler = bouton(tr("Annuler"), ctx.ia.annuler)
        self.setLayout(rangee(self.barre, self.texte, None, self.annuler))
        self.layout().setStretch(1, 1)
        ctx.ia.etat.connect(self._etat)
        self._proprietaire = False
        self.hide()

    def suivre(self) -> None:
        """Cette barre affiche la tâche qui vient d'être lancée depuis son écran."""
        self._proprietaire = True
        self.show()

    def suit_une_tache(self) -> bool:
        return self._proprietaire

    def _etat(self, en_cours: bool, fait: int, total: int, texte: str) -> None:
        if not self._proprietaire:
            return
        if not en_cours:
            self._proprietaire = False
            self.hide()
            return
        self.barre.setRange(0, total if total else 0)       # 0 : barre animée (durée inconnue)
        self.barre.setValue(fait)
        self.texte.setText(texte)
        self.show()


def message_ia(label, message: str, indisponible: bool) -> None:
    label.setText(message)
    definir_niveau(label, "orange" if indisponible else ("gris" if message.startswith(tr("Annulé")) else "rouge"))
    label.show()


def cellule_statut(statut: str, texte: str) -> QTableWidgetItem:
    item = QTableWidgetItem(f"{SYMBOLES.get(statut, '●')} {texte}")
    item.setForeground(theme.couleur(COULEURS.get(statut, "")))
    item.setToolTip(texte)
    return item


def texte_valeur(valeur) -> str:
    if valeur is None:
        return ""
    if isinstance(valeur, float):
        return euro(valeur)
    if isinstance(valeur, str) and len(valeur) == 10 and valeur[4] == "-" and valeur[7] == "-":
        return f"{valeur[8:]}/{valeur[5:7]}/{valeur[:4]}"
    return str(valeur)


class TableauCoches(QTableWidget):
    """Tableau de propositions avec une case à cocher par ligne ; la première colonne porte la case."""

    def __init__(self, colonnes: list[str], largeurs: dict[int, int] | None = None, etirer: int = 1):
        super().__init__(0, len(colonnes))
        self.setHorizontalHeaderLabels(colonnes)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(32)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setWordWrap(False)
        entete = self.horizontalHeader()
        entete.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        entete.setSectionResizeMode(etirer, QHeaderView.ResizeMode.Stretch)
        for index, largeur in (largeurs or {}).items():
            self.setColumnWidth(index, largeur)
        self.objets: list = []

    def remplir(self, lignes: list[tuple[object, bool, bool, list]]) -> None:
        """`lignes` : (objet, coché ?, cochable ?, [cellules : texte ou QTableWidgetItem])."""
        self.setRowCount(len(lignes))
        self.objets = []
        for r, (objet, coche, cochable, cellules) in enumerate(lignes):
            self.objets.append(objet)
            for c, cellule in enumerate(cellules):
                item = cellule if isinstance(cellule, QTableWidgetItem) else QTableWidgetItem(str(cellule))
                if c == 0:
                    drapeaux = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    if cochable:
                        drapeaux |= Qt.ItemFlag.ItemIsUserCheckable
                    item.setFlags(drapeaux)
                    item.setCheckState(Qt.CheckState.Checked if coche and cochable else Qt.CheckState.Unchecked)
                self.setItem(r, c, item)

    def coches(self) -> list:
        return [self.objets[r] for r in range(self.rowCount())
                if self.item(r, 0) and self.item(r, 0).checkState() == Qt.CheckState.Checked]

    def tout(self, coche: bool) -> None:
        for r in range(self.rowCount()):
            item = self.item(r, 0)
            if item and item.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                item.setCheckState(Qt.CheckState.Checked if coche else Qt.CheckState.Unchecked)

    def objet_courant(self):
        r = self.currentRow()
        return self.objets[r] if 0 <= r < len(self.objets) else None


def case(texte: str, coche: bool = True) -> QCheckBox:
    c = QCheckBox(texte)
    c.setChecked(coche)
    return c


def legende() -> QWidget:
    """Rappel des couleurs, sous chaque tableau de propositions."""
    texte = etiquette(tr("● vert : retrouvé dans le texte et cohérent · ● orange : à vérifier (incertain, supposé ou "
                      "corrigé 2 fois) · ● rouge : non retrouvé, laissé vide. Rien n'est enregistré sans votre clic."),
                      "petit", retour_ligne=True)
    w = QWidget()
    w.setLayout(colonne(texte))
    return w
