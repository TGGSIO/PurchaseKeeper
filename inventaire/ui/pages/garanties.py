"""Garanties (compte à rebours) et dossiers SAV."""

from __future__ import annotations

from PySide6.QtWidgets import QWidget

from ... import achats, sav
from ...outils import date_fr, pluriel
from ..composants import (Cel, ChampChoix, Liste, Page, Rendu, bouton, carte_liste, cel_date, colonne, etiquette,
                          executer, rangee)
from ..controles import Entree, Interrupteur, Onglets, icone_categorie
from ..dialogues import DialoguePanne, modifier_dossier_sav
from ..etiquettes import part_restante
from ..hote import supprimer_avec_annulation
from ..illustrations import EcranVide

NIVEAU_SAV = {"ouvert": "orange", "envoyé": "orange", "en réparation": "orange", "remplacé": "ok",
              "remboursé": "ok", "clos": "gris"}

VIDE = {"en_cours": ("Aucune garantie en cours", "Elles apparaissent ici dès qu'un achat a une date."),
        "bientot": ("Rien à surveiller", "Aucune garantie ne se termine dans moins de 3 mois."),
        "expirees": ("Aucune garantie terminée", ""),
        "toutes": ("Aucun objet à suivre pour l'instant", "")}


def _situation(texte: str) -> str:
    """« Garantie jusqu'au… » : le mot « Garantie » est de trop dans cette page."""
    court = texte.removeprefix("Garantie ")
    return court[:1].upper() + court[1:]


def _reste(jours: int) -> str:
    """Ce qui reste d'une garantie, en peu de mots."""
    if jours < 60:
        return "dernier jour" if jours == 0 else f"encore {pluriel(jours, 'jour')}"
    mois = round(jours / 30.44)
    if mois < 24:
        return f"encore {mois} mois"
    return f"encore {mois // 12} ans" + (f" et {mois % 12} mois" if mois % 12 else "")


class PageGaranties(Page):
    titre = "Garanties"

    def construire(self) -> None:
        # Onglet Garanties
        self.filtre = ChampChoix([("en_cours", "Garanties en cours"), ("bientot", "Se terminent dans moins de 3 mois"),
                                  ("expirees", "Garanties terminées"), ("toutes", "Toutes")])
        self.filtre.currentIndexChanged.connect(self.rafraichir)
        self.garanties = Liste(["Objet", "Magasin", "Début", "Fin légale", "Fin commerciale", "Situation"],
                               self._actions_garantie)
        self.garanties.active.connect(lambda ident: self.ctx.ouvrir_achat.emit(ident))
        self.carte_garanties = carte_liste(self.garanties)
        self.vide = EcranVide("garanties", "")
        self.resume = etiquette("", "discret")
        note = etiquette("Garantie légale de conformité : 2 ans à partir de la réception pour du neuf, 1 an pour de "
                         "l'occasion. Rappels indicatifs, pas des conseils juridiques.", "aide", retour_ligne=True)
        note.setContentsMargins(16, 0, 16, 0)
        barre = rangee(self.resume, None, self.filtre)
        barre.setContentsMargins(16, 0, 0, 0)
        onglet_garanties = QWidget()
        onglet_garanties.setLayout(colonne(barre, self.carte_garanties, self.vide, note, None, espace=12))

        # Onglet SAV
        self.dossiers = Liste(["Objet", "Magasin", "Panne le", "N° de dossier", "Statut", "Envoyé le", "Description"],
                              self._actions_dossier)
        self.dossiers.active.connect(self._ouvrir_dossier)
        self.carte_dossiers = carte_liste(self.dossiers)
        self.vide_sav = EcranVide("garanties", "")
        self.termines = Interrupteur("Afficher aussi les dossiers terminés")
        self.termines.toggled.connect(self.rafraichir)
        self.b_nouveau = bouton("Nouveau dossier", self._nouveau_dossier, principal=True)
        barre_sav = rangee(self.termines, None, self.b_nouveau, espace=14)
        barre_sav.setContentsMargins(16, 0, 0, 0)
        onglet_sav = QWidget()
        onglet_sav.setLayout(colonne(barre_sav, self.carte_dossiers, self.vide_sav, None, espace=12))

        self.onglets = Onglets()
        self.onglets.addTab(onglet_garanties, "Garanties")
        self.onglets.addTab(onglet_sav, "Dossiers SAV")
        self.disposition.addWidget(self.onglets, 1)

    def _actions_garantie(self, ident: int) -> list[Entree]:
        return [Entree("Ouvrir la fiche", lambda: self.ctx.ouvrir_achat.emit(ident)),
                Entree("Si ça tombe en panne", lambda: self._panne(ident)),
                Entree("Ouvrir un dossier SAV", lambda: self._nouveau_depuis_garantie(ident))]

    def _actions_dossier(self, ident: int) -> list[Entree]:
        return [Entree("Ouvrir", lambda: self._ouvrir_dossier(ident)), Entree(trait=True),
                Entree("Supprimer", lambda: self._supprimer_dossier(ident), danger=True)]

    def rafraichir(self) -> None:
        filtre = self.filtre.valeur()
        lignes, rendus = [], {}
        for a in achats.possedes(self.db):
            g = achats.garantie(a)
            if g.fin is None:
                if filtre != "toutes":
                    continue
            elif (filtre == "en_cours" and not g.active) or (filtre == "expirees" and g.active) \
                    or (filtre == "bientot" and not (g.active and g.jours_restants < 90)):
                continue
            lignes.append((a["id"], [
                a["nom"] + ("  (occasion)" if a["occasion"] else ""), a["magasin"] or "", cel_date(g.debut),
                cel_date(g.fin_legale), cel_date(g.fin_commerciale),
                Cel(_situation(g.texte), g.jours_restants if g.jours_restants is not None else 10 ** 9, g.niveau,
                    aide=g.texte)]))
            fin = "" if g.fin is None else ("Garantie jusqu'au " if g.active else "Garantie terminée le ") + date_fr(g.fin)
            detail = ", ".join(x for x in (a["magasin"] or "", fin[:1].lower() + fin[1:] if a["magasin"] else fin) if x)
            if g.fin_commerciale and g.fin_commerciale != g.fin:
                detail += f", commerciale jusqu'au {date_fr(g.fin_commerciale)}"
            rendus[a["id"]] = Rendu(
                icone_categorie(a["categorie"]), a["nom"] + ("  (occasion)" if a["occasion"] else ""), detail,
                "date inconnue" if g.fin is None else "terminée" if not g.active else _reste(g.jours_restants),
                "orange" if g.niveau == "orange" else "" if g.active else "secondaire", part=part_restante(g))
        lignes.sort(key=lambda l: l[1][5].tri)
        self.garanties.remplir(lignes, rendus)
        self.resume.setText(pluriel(len(lignes), "objet") if lignes else "")
        self.vide.definir("garanties", *VIDE[filtre])
        self.carte_garanties.setVisible(bool(lignes))
        self.vide.setVisible(not lignes)

        dossiers = sav.lister(self.db, None if self.termines.isChecked() else False)
        self.dossiers.remplir([(d["id"], [
            d["objet"], d["magasin"] or "", cel_date(d["date_panne"]), d["numero_dossier"] or "",
            Cel(d["statut"].capitalize(), niveau=NIVEAU_SAV.get(d["statut"], "")), cel_date(d["date_envoi"]),
            (d["description"] or "").replace("\n", " ")]) for d in dossiers], {d["id"]: Rendu(
                "outil", d["objet"], ", ".join(x for x in (
                    f"Panne le {date_fr(d['date_panne'])}" if d["date_panne"] else "", d["magasin"] or "",
                    f"dossier {d['numero_dossier']}" if d["numero_dossier"] else "",
                    f"envoyé le {date_fr(d['date_envoi'])}" if d["date_envoi"] else "",
                    (d["description"] or "").replace("\n", " ")) if x),
                d["statut"].capitalize(), NIVEAU_SAV.get(d["statut"], "")) for d in dossiers})
        self.vide_sav.definir("garanties", *(("Aucun dossier SAV", "") if self.termines.isChecked() else
                              ("Aucun dossier SAV en cours", "En cas de panne, ouvrez un dossier pour garder les dates, "
                               "les messages et les pièces jointes au même endroit.")))
        self.carte_dossiers.setVisible(bool(dossiers))
        self.vide_sav.setVisible(not dossiers)
        ouverts = len(sav.lister(self.db, False))
        self.onglets.setTabText(1, f"Dossiers SAV ({ouverts})" if ouverts else "Dossiers SAV")

    # --- actions --------------------------------------------------------------------------

    def _panne(self, ident=None) -> None:
        ident = ident if ident is not None else self.garanties.ident()
        if ident is not None:
            executer(DialoguePanne(self, self.ctx, ident))

    def _nouveau_depuis_garantie(self, ident=None) -> None:
        if modifier_dossier_sav(self, self.ctx, achat_id=ident if ident is not None else self.garanties.ident()):
            self.onglets.setCurrentIndex(1)

    def _nouveau_dossier(self) -> None:
        modifier_dossier_sav(self, self.ctx)

    def _ouvrir_dossier(self, dossier_id) -> None:
        if dossier_id is not None:
            modifier_dossier_sav(self, self.ctx, dossier_id)

    def _supprimer_dossier(self, dossier_id=None) -> None:
        dossier_id = dossier_id if dossier_id is not None else self.dossiers.ident()
        if dossier_id is not None:
            supprimer_avec_annulation(self.db, "Dossier SAV supprimé.", lambda: sav.supprimer(self.db, dossier_id),
                                      self.ctx.modifie.emit)
