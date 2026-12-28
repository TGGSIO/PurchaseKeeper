"""Achats : tout ce que j'ai acheté, en liste ou en étiquettes, avec recherche, filtres et tri.

Version simplifiée (décembre 2026). Retiré : filtres état / neuf-occasion / projet, pastilles de
projets, « Ajouter au projet », « Compléter les fiches incomplètes » (IA), « Estimer la valeur ».
"""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QRect

from ... import achats
from ...outils import date_fr, euro, pluriel
from .. import mouvement
from ..composants import (Cel, ChampChoix, Liste, Page, bouton, carte_liste, cel_date, cel_euro, etiquette, executer,
                          rangee)
from ..controles import ChampRecherche, Entree, MenuFlou, Segments
from ..dialogues import (DialoguePanne, choix_categories, choix_magasins, dupliquer_achat, modifier_achat,
                         supprimer_achat)
from ..etiquettes import GrilleEtiquettes, Rendus
from ..illustrations import EcranVide
from ...langues import donnee, tr

# Tri : (réglage, libellé, colonne, du plus grand au plus petit)
TRIS = (("", tr("Plus récents"), -1, False), ("nom", tr("Nom"), 0, False), ("categorie", tr("Catégorie"), 1, False),
        ("magasin", tr("Magasin"), 2, False), ("date", tr("Date d'achat"), 3, True), ("prix", tr("Prix TTC"), 4, True),
        ("garantie", tr("Garantie"), 5, False))


class PageAchats(Page):
    titre = tr("Achats")

    def construire(self) -> None:
        # Recherche : la même que sur l'Accueil.
        self.zone_recherche = ChampRecherche(tr("Rechercher : nom, marque, modèle, numéro de série, magasin, notes…"))
        self.recherche = self.zone_recherche.champ
        self.recherche.textChanged.connect(self.rafraichir)
        self.b_chercher.hide()                 # la recherche est déjà en grand sur cette page
        self.disposition.addWidget(self.zone_recherche)

        self.b_assurance = bouton(tr("Dossier d'assurance"), self.dossier_assurance,
                                  aide=tr("Un PDF de vos objets, avec photos et factures"))
        self.action_entete(self.b_assurance)

        # Étiquettes ou liste : le choix est mémorisé, et écrit seulement quand on clique.
        self.bascule = Segments(tr("Liste"), tr("Étiquettes"))
        self.b_liste, self.b_etiquettes = self.bascule.boutons
        self.b_liste.clicked.connect(lambda: self.changer_vue("liste", True))
        self.b_etiquettes.clicked.connect(lambda: self.changer_vue("etiquettes", True))

        self.categorie = ChampChoix([(None, tr("Toutes les catégories"))])
        self.magasin = ChampChoix([(None, tr("Tous les magasins"))])
        self.annee = ChampChoix([(None, tr("Toutes les années"))])
        for filtre in (self.categorie, self.magasin, self.annee):
            filtre.currentIndexChanged.connect(self.rafraichir)
            filtre.setMaximumWidth(230)
        self.tri = ChampChoix([(cle, libelle) for cle, libelle, _, _ in TRIS])
        self.tri.setToolTip(tr("Ordre de la liste"))
        self.tri.currentIndexChanged.connect(self._trier)
        self.b_effacer = bouton(tr("Effacer les filtres"), self.effacer_filtres, lien=True)
        self.disposition.addLayout(rangee(self.categorie, self.magasin, self.annee, self.b_effacer, None, espace=6))

        self.resume = etiquette("", "discret")
        self.l_tri = etiquette(tr("Trier par"), "discret")
        barre = rangee(self.resume, None, self.l_tri, self.tri, 6, self.bascule, espace=8)
        barre.setContentsMargins(16, 0, 0, 0)
        self.disposition.addLayout(barre)

        self.tableau = Liste([tr("Nom"), tr("Catégorie"), tr("Magasin"), tr("Date d'achat"), tr("Prix TTC"), tr("Garantie")], self.actions)
        self.tableau.active.connect(self.modifier)
        self.carte = carte_liste(self.tableau)
        self.grille = GrilleEtiquettes()
        self.grille.active.connect(self.modifier)
        self.grille.menu.connect(self._menu_etiquette)
        self.vide = EcranVide("achats", "")
        for vue in (self.carte, self.grille, self.vide):
            self.disposition.addWidget(vue)
            vue.hide()                         # `_montrer` choisit laquelle, une fois les achats connus
        self._lignes: list = []
        self.ctx.ouvrir_achat.connect(self.modifier)
        self.vue = "liste"

    def actions(self, achat_id: int) -> list[Entree]:
        """Tout ce qu'on peut faire d'un achat, sans ouvrir sa fiche."""
        return [Entree(tr("Ouvrir la fiche"), lambda: self.modifier(achat_id)),
                Entree(tr("Si ça tombe en panne"), lambda: self.panne(achat_id)),
                Entree(tr("Dupliquer"), lambda: self.dupliquer(achat_id)), Entree(trait=True),
                Entree(tr("Supprimer"), lambda: self.supprimer(achat_id), danger=True)]

    def dossier_assurance(self) -> None:
        from ..dossiers import PanneauAssurance
        PanneauAssurance(self.window(), self.ctx).ouvrir()

    def _menu_etiquette(self, achat_id: int, point) -> None:
        self.tableau.selectionner(achat_id)
        MenuFlou.montrer(self.sender() or self.grille, self.actions(achat_id), place=QRect(point, point))

    def changer_vue(self, vue: str, memoriser: bool = False) -> None:
        self.vue = "etiquettes" if vue == "etiquettes" else "liste"
        (self.b_liste if self.vue == "liste" else self.b_etiquettes).setChecked(True)
        avant = mouvement.photo(self.fond) if memoriser else None
        if memoriser and self.db.param("achats_vue") != self.vue:
            self.db.definir_param("achats_vue", self.vue)
        self._montrer()
        mouvement.fondu(self.fond, avant, mouvement.PAGE)

    def _montrer(self) -> None:
        """Affiche la vue choisie, ou l'écran vide s'il n'y a rien à montrer."""
        en_liste, rempli = self.vue == "liste", self.tableau.rowCount() > 0
        self.carte.setVisible(rempli and en_liste)
        self.grille.setVisible(rempli and not en_liste)
        self.vide.setVisible(not rempli)
        for w in (self.l_tri, self.tri, self.bascule, self.resume):
            w.setVisible(rempli)
        seul = not rempli and not self._filtre_actif()          # aucun achat du tout : ni filtre ni recherche
        for w in (self.categorie, self.magasin, self.annee, self.zone_recherche, self.b_assurance):
            w.setVisible(not seul)

    def _trier(self) -> None:
        """Le tri vaut pour la liste et pour les étiquettes."""
        _, _, colonne, decroissant = next(t for t in TRIS if t[0] == (self.tri.valeur() or ""))
        self.tableau.trier(colonne, decroissant)
        if colonne < 0:
            self.rafraichir()                                    # retour à l'ordre normal (les plus récents d'abord)
        else:
            self._remplir_grille()

    def _remplir_grille(self) -> None:
        par_ident = {a["id"]: a for a in self._lignes}
        ordre = [self.tableau._ident_ligne(i) for i in range(self.tableau.rowCount())]
        self.grille.remplir([par_ident[i] for i in ordre if i in par_ident])

    def chercher(self, texte: str) -> None:
        """Recherche tapée sur l'Accueil."""
        if self.recherche.text() != texte:
            self.recherche.setText(texte)

    def rafraichir(self) -> None:
        # Les listes des filtres suivent les données, sans perdre le choix en cours.
        self.categorie.definir_choix(choix_categories(self.db, tr("Toutes les catégories")))
        self.magasin.definir_choix(choix_magasins(self.db, tr("Tous les magasins")))
        self.annee.definir_choix([(None, tr("Toutes les années"))] + [(a, str(a)) for a in achats.annees(self.db)])
        lignes = achats.lister(self.db, self.recherche.text(), self.categorie.valeur(), self.magasin.valeur(),
                               self.annee.valeur(), None, None, None)
        contenu, jour = [], date.today()
        for a in lignes:
            garantie = achats.garantie(a, jour)
            if a["etat"] in ("vendu", "donné"):
                cellule_garantie = Cel(donnee(a["etat"]), "9999", "gris")
            elif garantie.fin is None:
                cellule_garantie = Cel(tr("date inconnue"), "9998", "gris")
            else:
                texte = tr("jusqu'au {0}", date_fr(garantie.fin)) if garantie.active else tr("terminée le {0}",
                                                                                       date_fr(garantie.fin))
                niveau = "" if garantie.niveau == "ok" else garantie.niveau     # couleur seulement si à surveiller
                cellule_garantie = Cel(texte, garantie.fin.isoformat(), niveau, aide=garantie.texte)
            nom = a["nom"] + (tr("  (occasion)") if a["occasion"] else "")
            contenu.append((a["id"], [
                Cel(nom, a["nom"].lower()), donnee(a["categorie"]), a["magasin"] or "", cel_date(a["date_achat"]),
                cel_euro(a["prix_ttc"]), cellule_garantie]))
        self._lignes = lignes
        self.tableau.remplir(contenu, Rendus(lignes))
        self._remplir_grille()
        total = sum(a["prix_ttc"] or 0 for a in lignes)
        self.resume.setText(tr("{0}, total {1}", pluriel(len(lignes), 'achat'), euro(total)) if lignes else "")
        if self._filtre_actif():
            self.vide.definir("recherche", tr("Aucun résultat"), tr("Aucun achat ne correspond à la recherche."))
        else:
            self.vide.definir("achats", tr("Aucun achat pour l'instant"),
                              tr("Ajoutez un achat ou une facture avec le « + » en haut."))
        self.changer_vue(self.db.param("achats_vue") or self.vue)
        self.b_effacer.setVisible(self._filtre_actif())

    def _filtre_actif(self) -> bool:
        return bool(self.recherche.text().strip()) or any(
            f.valeur() is not None for f in (self.categorie, self.magasin, self.annee))

    def effacer_filtres(self) -> None:
        self.recherche.clear()
        for filtre in (self.categorie, self.magasin, self.annee):
            filtre.setCurrentIndex(0)

    # --- actions --------------------------------------------------------------------------

    def ajouter(self) -> None:
        ident = modifier_achat(self, self.ctx)
        if ident:
            self.tableau.selectionner(ident)

    def modifier(self, achat_id) -> None:
        if achat_id is not None and self.db.lire("achats", achat_id) is not None:
            modifier_achat(self.window(), self.ctx, achat_id)

    def _choisi(self, achat_id) -> int | None:
        return achat_id if achat_id is not None else self.tableau.ident()

    def dupliquer(self, achat_id=None) -> None:
        achat_id = self._choisi(achat_id)
        if achat_id is not None:
            self.tableau.selectionner(dupliquer_achat(self, self.ctx, achat_id))

    def panne(self, achat_id=None) -> None:
        achat_id = self._choisi(achat_id)
        if achat_id is not None:
            executer(DialoguePanne(self, self.ctx, achat_id))

    def supprimer(self, achat_id=None) -> None:
        achat_id = self._choisi(achat_id)
        if achat_id is not None:
            supprimer_achat(self.ctx, achat_id)
