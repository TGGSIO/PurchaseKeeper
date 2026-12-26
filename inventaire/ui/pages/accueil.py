"""Accueil : la recherche et les ajouts, ce qui demande une action (factures à vérifier, garanties qui se terminent
bientôt), les derniers achats et les dépenses de l'année."""

from __future__ import annotations

import json
from datetime import date

from PySide6.QtWidgets import QWidget

from ... import achats, stats
from ...factures import automatique
from ...outils import MOIS_COURTS, date_fr, pluriel
from ..composants import Carte, GraphiqueBarres, Liste, Page, Rendu, carte_liste, colonne, etiquette
from ..controles import icone_categorie
from ..etiquettes import rendu_achat
from ..illustrations import EcranVide
from ...langues import tr

DERNIERS = 6


class PageAccueil(Page):
    titre = tr("Accueil")
    montrer_titre = False

    def construire(self) -> None:
        self._entree_jouee = False
        self.disposition.setSpacing(22)
        self.attente = Liste([tr("Fichier"), tr("À vérifier")])
        self.attente.active.connect(lambda ident: self.ctx.traitement.verifier(ident))
        self.carte_attente = carte_liste(self.attente, tr("Factures à vérifier"),
                                         (tr("Vérifier maintenant"), self.ctx.traitement.verifier_tout))
        self.note_attente = etiquette(tr("L'appli n'était pas sûre de sa lecture : rien n'a été enregistré pour ces "
                                      "factures."), "aide", retour_ligne=True)
        self.note_attente.setContentsMargins(16, 0, 16, 0)
        self.carte_attente.layout().addWidget(self.note_attente)

        self.garanties = Liste([tr("Objet"), tr("Fin")])
        self.garanties.active.connect(lambda ident: self.ctx.ouvrir_achat.emit(ident))
        self.carte_garanties = carte_liste(self.garanties, tr("Garanties qui se terminent bientôt"),
                                           (tr("Toutes les garanties"), lambda: self.ctx.aller.emit("garanties")))
        self.aucune = etiquette(tr("Aucune garantie ne se termine dans les 3 prochains mois."), "discret", retour_ligne=True)
        self.aucune.setContentsMargins(16, 14, 16, 14)
        self.carte_garanties.ajouter(self.aucune)

        self.derniers = Liste([tr("Nom")])
        self.derniers.active.connect(lambda ident: self.ctx.ouvrir_achat.emit(ident))
        self.carte_derniers = carte_liste(self.derniers, tr("Derniers achats"),
                                          (tr("Tous les achats"), lambda: self.ctx.aller.emit("achats")))

        self.graphique = GraphiqueBarres(214)
        self.carte_graphique = Carte(tr("Dépenses par mois"), 16, (tr("Toutes les dépenses"),
                                                               lambda: self.ctx.aller.emit("depenses")))
        self.carte_graphique.ajouter(self.graphique, 1)

        self.contenu_achats = QWidget()
        self.contenu_achats.setLayout(colonne(self.carte_garanties, self.carte_derniers, self.carte_graphique, espace=22))
        self.vide = EcranVide("achats", tr("Aucun achat pour l'instant"),
                              tr("Ajoutez une facture ou un achat avec les boutons du haut, ou glissez une facture "
                              "n'importe où dans la fenêtre."))
        for w in (self.carte_attente, self.contenu_achats, self.vide):
            self.disposition.addWidget(w)
        self.ctx.traitement.file_changee.connect(lambda _: self.perimer())

    def poser_entete(self, entete: QWidget) -> None:
        """Le titre, les ajouts et la recherche (partagés avec la fenêtre)."""
        self.disposition.insertWidget(0, entete)

    def rafraichir(self) -> None:
        jour = date.today()
        self._attente()
        self._graphique(jour)
        self._garanties(jour)
        lignes = achats.lister(self.db)
        derniers = lignes[:DERNIERS]
        self.derniers.remplir([(a["id"], [a["nom"]]) for a in derniers], {a["id"]: rendu_achat(a, jour) for a in derniers})
        self.contenu_achats.setVisible(bool(lignes))
        self.vide.setVisible(not lignes)
        if lignes and not self._entree_jouee and self.isVisible():
            self._entree_jouee = True                       # une seule fois, à l'ouverture de l'appli
            self.graphique.entree()

    def _attente(self) -> None:
        liste = automatique.en_attente(self.db)
        self.carte_attente.setVisible(bool(liste))
        if not liste:
            return
        self.carte_attente.titre.setText(tr("{0} à vérifier", pluriel(len(liste), 'facture')))
        lignes, rendus = [], {}
        for a in liste[:4]:
            raisons = " ; ".join(t for _, t in json.loads(a["raisons"] or "[]"))
            nom = a["nom_original"] or "facture"
            lignes.append((a["id"], [nom, raisons]))
            rendus[a["id"]] = Rendu("factures", nom, raisons, niveau_detail="orange")
        self.attente.remplir(lignes, rendus)

    def _graphique(self, jour: date) -> None:
        actuelle = stats.par_mois(self.db, jour.year)
        precedente = stats.par_mois(self.db, jour.year - 1)
        compare = any(precedente)
        self.carte_graphique.titre.setText(tr("Dépenses par mois en {0}", jour.year))
        self.graphique.definir(MOIS_COURTS, actuelle, precedente if compare else None,
                               (str(jour.year), str(jour.year - 1) if compare else ""), jour.month - 1)

    def _garanties(self, jour: date) -> None:
        from ..fenetre import garanties_bientot
        bientot = garanties_bientot(self.db, jour)
        self.garanties.remplir(
            [(a["id"], [a["nom"], date_fr(g.fin)]) for a, g in bientot[:7]],
            {a["id"]: Rendu(icone_categorie(a["categorie"]), a["nom"], tr("Garantie jusqu'au {0}", date_fr(g.fin)),
                            tr("dans {0}", pluriel(g.jours_restants, 'jour')), "orange") for a, g in bientot[:7]})
        self.garanties.setVisible(bool(bientot))
        self.aucune.setVisible(not bientot or len(bientot) > 7)
        self.aucune.setText(tr("et {0}", pluriel(len(bientot) - 7, 'autre')) if len(bientot) > 7 else
                            tr("Aucune garantie ne se termine dans les 3 prochains mois."))
