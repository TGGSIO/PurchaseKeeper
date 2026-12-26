"""Dépenses : l'année choisie mois par mois et par catégorie, puis toutes les années. Export CSV ou Excel.

Version simplifiée (décembre 2026). Retiré : onglet « Ce mois-ci »
avec comparaisons, répartition par magasin et par projet, budgets, abonnements, valeur estimée des affaires.
Les montants viennent des mêmes calculs qu'avant (module stats) : les totaux sont identiques.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from ... import echanges, stats
from ...outils import MOIS, MOIS_COURTS, euro, pluriel, pourcent
from ..composants import (Carte, Cel, ChampChoix, GraphiqueBarres, Page, Repartition, TableauEntier, carte_liste,
                          cel_euro, colonne, etiquette, informer, rangee)
from ..controles import Entree, MenuFlou, Repli, bouton_menu
from ..illustrations import EcranVide
from ...langues import donnee, tr


class PageDepenses(Page):
    titre = tr("Dépenses")

    def construire(self) -> None:
        self.choix_annee = ChampChoix([(date.today().year, str(date.today().year))])
        self.choix_annee.setMinimumWidth(92)
        self.choix_annee.currentIndexChanged.connect(self._annee)
        self.resume_annee = etiquette("", "prixFiche")
        self.comparaison = etiquette("", "discret", retour_ligne=True)
        self.b_exporter = bouton_menu(tr("Exporter"), lambda: MenuFlou.montrer(self.b_exporter, [
            Entree(tr("Exporter en CSV"), lambda: self._exporter("csv")),
            Entree(tr("Exporter en Excel"), lambda: self._exporter("xlsx"))], a_droite=True))
        self.action_entete(self.b_exporter)

        self.graphique = GraphiqueBarres(230)
        carte_graphique = Carte(tr("Mois par mois"))
        carte_graphique.ajouter(self.graphique)
        self.repartition = Repartition(10)
        carte_categories = Carte(tr("Par catégorie"))
        carte_categories.ajouter(self.repartition)

        self.table_mois = TableauEntier([tr("Mois"), tr("Dépenses"), tr("Année d'avant")], {1: 150, 2: 150})
        self.table_mois.setSortingEnabled(False)
        self.table_annees = TableauEntier([tr("Année"), tr("Dépenses"), tr("Achats"), tr("Moyenne par mois")], {1: 140, 2: 100, 3: 170})
        self.detail = Repli(tr("Détail de l'année"), carte_liste(self.table_mois))

        haut = rangee(colonne(self.resume_annee, self.comparaison, espace=2), self.choix_annee)
        haut.setStretch(0, 1)
        haut.setAlignment(self.choix_annee, Qt.AlignmentFlag.AlignTop)
        self.contenu = QWidget()
        self.contenu.setLayout(colonne(haut, carte_graphique, carte_categories, self.detail,
                                       carte_liste(self.table_annees, tr("Toutes les années")), espace=22))
        self.vide = EcranVide("depenses", tr("Aucune dépense pour l'instant"),
                              tr("Les totaux apparaissent ici dès le premier achat."))
        self.disposition.addWidget(self.contenu)
        self.disposition.addWidget(self.vide)

    def rafraichir(self) -> None:
        rempli = bool(stats.par_annee(self.db))
        self.contenu.setVisible(rempli)
        self.vide.setVisible(not rempli)
        self.b_exporter.setVisible(rempli)
        annees = sorted({a for a, _, _ in stats.par_annee(self.db)} | {date.today().year}, reverse=True)
        self.choix_annee.definir_choix([(a, str(a)) for a in annees])
        self._annee()
        self._annees()

    def _annee(self) -> None:
        annee = self.choix_annee.valeur() or date.today().year
        actuelle, precedente = stats.par_mois(self.db, annee), stats.par_mois(self.db, annee - 1)
        compare = any(precedente)
        surligne = date.today().month - 1 if annee == date.today().year else None
        self.graphique.definir(MOIS_COURTS, actuelle, precedente if compare else None,
                               (str(annee), str(annee - 1) if compare else ""), surligne)
        total = round(sum(actuelle), 2)                   # même calcul qu'avant pour le total de l'année
        self.resume_annee.setText(tr("{0} en {1}", euro(total), annee))
        evolution = stats.evolution(total, sum(precedente))
        self.comparaison.setText(tr("{0} par rapport à {1} ({2})", pourcent(evolution), annee - 1,
                                    euro(sum(precedente)))
                                 if compare and evolution is not None else "")
        self.comparaison.setVisible(bool(self.comparaison.text()))
        self.repartition.definir([(donnee(nom), total) for nom, total in
                                  stats.par_categorie(self.db, *stats.bornes_annee(annee))])
        lignes = [(i, [Cel(MOIS[i].capitalize(), i), cel_euro(actuelle[i]), cel_euro(precedente[i])])
                  for i in range(12)]
        lignes.append((12, [Cel(tr("Total"), 12), cel_euro(round(sum(actuelle), 2)), cel_euro(round(sum(precedente), 2))]))
        self.table_mois.remplir(lignes)

    def _annees(self) -> None:
        aujourd_hui = date.today()
        self.table_annees.remplir([(a, [Cel(str(a), a), cel_euro(t), Cel(str(n), n, droite=True),
                                        cel_euro(round(t / (aujourd_hui.month if a == aujourd_hui.year else 12), 2))])
                                   for a, t, n in stats.par_annee(self.db)])

    # --- export ---------------------------------------------------------------------------

    def _exporter(self, format_: str) -> None:
        from ..choix_fichier import choisir_enregistrement
        from ..composants import executer
        from ..verrou import PanneauExport
        annee = self.choix_annee.valeur() or date.today().year
        choix = PanneauExport(format_)
        if not executer(choix):
            return
        mot_de_passe = choix.mot_de_passe()
        extension = "zip" if format_ == "csv" and mot_de_passe else format_
        defaut = Path.home() / tr("Documents") / f"depenses_{annee}{'_protege' if mot_de_passe else ''}.{extension}"
        chemin = choisir_enregistrement(tr("Exporter les dépenses de {0}", annee), defaut, (f".{extension}",))
        if chemin is None:
            return
        try:
            nombre = echanges.exporter_csv(self.db, annee, str(chemin), mot_de_passe) if format_ == "csv" \
                else echanges.exporter_excel(self.db, annee, str(chemin), mot_de_passe)
        except OSError as exc:
            informer(self, tr("Export impossible"), tr("Le fichier n'a pas pu être écrit (est-il ouvert dans "
                                                   "Excel ?)\n{0}", exc),
                     erreur=True)
            return
        informer(self, tr("Export terminé"), tr("{0} pour {1} :\n{2}",
                                            pluriel(nombre, 'achat exporté', 'achats exportés'), annee, chemin))
