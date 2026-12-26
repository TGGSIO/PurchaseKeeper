"""Écran de vérification d'une facture : l'IA locale en secours (relire le texte, lire l'image, nettoyer
les noms d'articles). Les propositions s'affichent avec leur couleur ; « Appliquer la sélection » les
reprend dans le formulaire, qui n'est toujours enregistré qu'avec « Valider et enregistrer »."""

from __future__ import annotations

from PySide6.QtGui import QColor, QTextCursor
from PySide6.QtWidgets import QTableWidgetItem, QTextEdit

from ..factures import lecture
from ..ia import client as client_ia
from ..ia import factures as ia_factures
from ..outils import euro, pluriel
from . import theme
from .composants import bouton, colonne, definir_niveau, etiquette, executer, rangee
from .controles import Carte
from .ia import BarreIA, TableauCoches, cellule_statut, legende, message_ia, texte_valeur
from .hote import Panneau
from ..langues import tr

# Champs de la facture que l'on peut reprendre dans le formulaire.
REPRENABLES = ("magasin", "date", "numero_facture", "numero_commande", "numero_suivi", "total", "tva")


class AssistantFacture:
    """Partie « IA locale » de l'écran de vérification (`dialogue` : DialogueVerification)."""

    def __init__(self, dialogue):
        self.d = dialogue
        self.ctx = dialogue.ctx
        self.doutes = ia_factures.champs_incertains(dialogue.extraction)
        self.resultat = None
        self.b_relire = bouton(tr("Relire avec l'IA"), self.relire, aide=tr("L'IA locale relit le texte et propose des valeurs "
                                                                     "vérifiées ; rien n'est repris sans votre clic"))
        self.b_image = bouton(tr("Lire avec l'IA (image)"), self.lire_image,
                              aide=tr("Pour un ticket froissé ou mal cadré : un modèle qui sait lire les images regarde la facture"))
        self.b_noms = bouton(tr("Nettoyer les noms"), self.nettoyer_noms,
                             aide=tr("« APPLE IPHONE 15 PRO 256GB NAT TIT » devient « iPhone 15 Pro 256 Go, titane naturel »"))
        self.barre = BarreIA(self.ctx)
        self.message = etiquette("", "petit", retour_ligne=True)
        self.message.hide()
        self.tableau = TableauCoches(["✓", tr("Champ"), tr("Actuellement"), tr("Proposé par l'IA"), tr("Vérification"), ""],
                                     largeurs={0: 34, 1: 105, 2: 95, 3: 165, 5: 44}, etirer=4)
        self.tableau.horizontalHeaderItem(0).setToolTip(tr("Coché : la valeur sera reprise dans le formulaire"))
        self.tableau.setMinimumHeight(180)
        self.b_appliquer = bouton(tr("Appliquer la sélection"), self.appliquer, principal=True,
                                  aide=tr("Reprend les valeurs cochées dans le formulaire (rien n'est encore enregistré)"))
        self.zone_resultat = [self.tableau, self.b_appliquer]
        self.legende = legende()
        self.groupe = Carte(tr("IA locale (facultatif, sur ce PC)"), 14)
        disposition = colonne(espace=8)
        if self.doutes:
            disposition.addWidget(etiquette(
                tr("Les règles ne sont pas sûres de : ") + ", ".join(self.doutes) + tr(". Vous pouvez demander à l'IA "
                "locale de relire la facture."), "bandeau", "orange", retour_ligne=True))
        disposition.addLayout(rangee(self.b_relire, self.b_image, self.b_noms, None))
        disposition.addWidget(self.barre)
        disposition.addWidget(self.message)
        disposition.addWidget(self.tableau)
        disposition.addWidget(self.legende)
        disposition.addLayout(rangee(None, self.b_appliquer))
        self.groupe.corps.addLayout(disposition)
        for w in (self.tableau, self.legende, self.b_appliquer):
            w.hide()
        self.ferme = False
        self.ctx.ia.etat.connect(self._etat)
        dialogue.finished.connect(self._fermer)

    # --- lancement ------------------------------------------------------------------------

    def _fermer(self, *_):
        """Écran fermé : une tâche lancée d'ici est annulée, et son résultat ne sera pas affiché."""
        self.ferme = True
        if self.barre.suit_une_tache() and self.ctx.ia.en_cours():     # la tâche en cours a été lancée d'ici
            self.ctx.ia.annuler()
        try:
            self.ctx.ia.etat.disconnect(self._etat)
        except (RuntimeError, TypeError):
            pass

    def _etat(self, en_cours: bool, *_):
        if self.ferme:
            return
        for b in (self.b_relire, self.b_image, self.b_noms):
            b.setEnabled(not en_cours)

    def _echec(self, message: str, indisponible: bool) -> None:
        if not self.ferme:
            message_ia(self.message, message, indisponible)

    def relire(self) -> None:
        texte = self.d.extraction.texte
        if not texte.strip():
            self._echec(tr("Aucun texte n'a été lu sur ce document : essayez « Lire avec l'IA (image) »."), False)
            return
        doutes = self.doutes

        def travail(client, progression):
            progression(0, 0, tr("L'IA locale relit le texte de la facture… (de quelques secondes à quelques minutes "
                              "sans carte graphique)"))
            return ia_factures.relire_texte(client, texte, corrections=client.reglages.corrections, doutes=doutes)

        if self.ctx.ia.lancer("factures", travail, self._afficher, self._echec, tr("L'IA locale relit la facture…")):
            self.barre.suivre()
            self.message.hide()

    def lire_image(self) -> None:
        chemin = self.d.chemin
        ocr = self.d.lu.texte if self.d.lu.methode in ("ocr", "texte") else ""

        def travail(client, progression):
            if not client.lit_les_images():
                raise client_ia.IAIndisponible(
                    tr("{0} pour les images : le modèle « {1} » ne sait pas lire une image. Choisissez "
                       "dans les Paramètres un modèle qui le sait (gemma3:4b, qwen2.5vl:7b...).",
                       client_ia.INDISPONIBLE, client.reglages.modele))
            images = lecture.images_pour_ia(chemin)
            if not images:
                raise client_ia.IAIndisponible(tr("Impossible de transformer ce fichier en image pour l'IA."))
            progression(0, 0, tr("L'IA locale regarde l'image de la facture…"))
            return ia_factures.lire_image(client, images, ocr, corrections=client.reglages.corrections)

        if self.ctx.ia.lancer("factures", travail, self._afficher, self._echec, tr("L'IA locale regarde l'image…")):
            self.barre.suivre()
            self.message.hide()

    def nettoyer_noms(self) -> None:
        noms = [l.nom for l in self.d._lignes()]
        if not noms:
            self._echec(tr("Aucun article dans le tableau pour l'instant."), False)
            return

        def travail(client, progression):
            progression(0, 0, tr("L'IA locale rend lisibles {0}…", pluriel(len(noms), 'nom')))
            return ia_factures.nettoyer_noms(client, noms, client.reglages.corrections)

        if self.ctx.ia.lancer("factures", travail, self._choisir_noms, self._echec, tr("Nettoyage des noms…")):
            self.barre.suivre()
            self.message.hide()

    # --- propositions ---------------------------------------------------------------------

    def _actuel(self, cle: str) -> str:
        d = self.d
        return {"magasin": d.magasin.currentText(), "date": texte_valeur(d.date.valeur()),
                "numero_facture": d.numero_facture.text(), "numero_commande": d.numero_commande.text(),
                "numero_suivi": d.suivi.text(), "total": texte_valeur(d.total.valeur()),
                "tva": texte_valeur(d.tva.valeur())}.get(cle, "")

    def _afficher(self, resultat) -> None:
        if self.ferme:
            return
        self.resultat = resultat
        lignes = []
        for cle, p in resultat.propositions.items():
            reprenable = cle in REPRENABLES and p.utilisable
            different = texte_valeur(p.valeur) != self._actuel(cle)
            lignes.append((("champ", p), reprenable and p.statut == "vert" and different, reprenable, [
                QTableWidgetItem(""), p.libelle, self._actuel(cle) if cle in REPRENABLES else tr("(pas dans le formulaire)"),
                texte_valeur(p.valeur), cellule_statut(p.statut, p.texte_statut), ""]))
        remplacer = any("articles" in d for d in self.doutes)
        for numero, ligne in enumerate(resultat.lignes, start=1):
            nom, qte, montant = ligne["nom"], ligne["quantite"], ligne["montant"]
            texte = f"{nom.valeur} · {qte.valeur} × · {euro(montant.valeur) if montant.valeur is not None else '?'}"
            lignes.append((("ligne", ligne), remplacer and nom.statut == "vert", nom.statut != "rouge", [
                QTableWidgetItem(""), tr("Article {0}", numero), "", texte, cellule_statut(nom.statut, nom.texte_statut), ""]))
        self.tableau.remplir(lignes)
        for r, (objet, *_rest) in enumerate(lignes):
            p = objet[1] if objet[0] == "champ" else objet[1]["nom"]
            if p.position:
                self.tableau.setCellWidget(r, 5, bouton(tr("voir"), lambda pos=p.position: self.montrer(pos), lien=True,
                                                        aide=tr("Voir où c'est dans la facture")))
        for w in (self.tableau, self.legende, self.b_appliquer):
            w.setVisible(bool(lignes))
        texte = resultat.message
        if resultat.lignes:
            texte += tr(" Les articles cochés remplacent le tableau des articles.")
        if not lignes:
            texte = tr("L'IA n'a rien proposé pour cette facture.")
        self.message.setText(texte)
        definir_niveau(self.message, "ok" if not resultat.erreurs else "orange")
        self.message.show()

    def montrer(self, position: tuple[int, int]) -> None:
        """« voir où c'est dans la facture » : surligne la phrase source dans le texte lu."""
        texte = self.d.texte_lu
        self.d.onglets_droite.setCurrentWidget(texte)
        curseur = texte.textCursor()
        longueur = len(texte.toPlainText())
        curseur.setPosition(min(position[0], longueur))
        curseur.setPosition(min(position[1], longueur), QTextCursor.MoveMode.KeepAnchor)
        selection = QTextEdit.ExtraSelection()
        selection.cursor = curseur
        couleur = QColor(theme.couleurs["orange"])
        couleur.setAlpha(110)
        selection.format.setBackground(couleur)
        texte.setExtraSelections([selection])
        texte.setTextCursor(curseur)
        texte.ensureCursorVisible()

    def appliquer(self) -> None:
        d = self.d
        choisis = self.tableau.coches()
        repris = 0
        lignes = [objet[1] for objet in choisis if objet[0] == "ligne"]
        for sorte, p in choisis:
            if sorte != "champ" or not p.utilisable:
                continue
            v = p.valeur
            if p.cle == "magasin":
                d.magasin.setEditText(str(v))
            elif p.cle == "date":
                d.date.definir(v)
            elif p.cle == "numero_facture":
                d.numero_facture.setText(str(v))
            elif p.cle == "numero_commande":
                d.numero_commande.setText(str(v))
            elif p.cle == "numero_suivi":
                d.suivi.setText(str(v))
                d.suivre.setChecked(True)
            elif p.cle == "total":
                d.total.definir(v)
            elif p.cle == "tva":
                d.tva.definir(v)
            else:
                continue
            repris += 1
        if lignes:
            d.articles.setRowCount(0)
            for ligne in lignes:
                d._ajouter_ligne(str(ligne["nom"].valeur), int(ligne["quantite"].valeur or 1), ligne["montant"].valeur)
            repris += len(lignes)
        d._actualiser_ecart()
        d._actualiser_doublons()
        self.message.setText(tr("{0} dans le formulaire. Vérifiez, puis « Valider et enregistrer ».",
                                pluriel(repris, 'valeur reprise', 'valeurs reprises')))
        definir_niveau(self.message, "ok")

    # --- noms d'articles ------------------------------------------------------------------

    def _choisir_noms(self, resultats: list[dict]) -> None:
        if self.ferme:
            return
        dialogue = DialogueNoms(self.d, resultats)
        if not executer(dialogue):
            return
        choix = dialogue.choix
        modifies = 0
        rangee_nom = 0
        for r in range(self.d.articles.rowCount()):
            item = self.d.articles.item(r, 0)
            if item is None or not item.text().strip():
                continue
            if rangee_nom in choix:
                item.setText(choix[rangee_nom])
                modifies += 1
            rangee_nom += 1
        self.message.setText(tr("{0} par sa version nettoyée.", pluriel(modifies, 'nom remplacé', 'noms remplacés')))
        definir_niveau(self.message, "ok")
        self.message.show()


class DialogueNoms(Panneau):
    """Original ou version nettoyée : je choisis, ligne par ligne."""

    def __init__(self, parent, resultats: list[dict]):
        super().__init__(parent)
        self.setWindowTitle(tr("Noms d'articles nettoyés par l'IA"))
        self.resize(980, 420)
        self.resultats = resultats
        self.choix: dict[int, str] = {}
        self.tableau = TableauCoches([tr("Nettoyé"), tr("Original (sur la facture)"), tr("Version nettoyée"), tr("Détail"), tr("Vérification")],
                                     largeurs={0: 75, 1: 260, 2: 260, 3: 200}, etirer=4)
        lignes = []
        for n, r in enumerate(resultats):
            detail = " · ".join(x for x in (r["marque"], r["modele"], r["capacite"], r["couleur"]) if x)
            lignes.append((n, bool(r["propose"]) and r["statut"] == "vert", bool(r["propose"]), [
                QTableWidgetItem(""), r["original"], r["propose"] or tr("(pas de proposition)"), detail,
                cellule_statut(r["statut"], r["raison"])]))
        self.tableau.remplir(lignes)
        self.setLayout(colonne(
            etiquette(tr("Cochez les lignes pour lesquelles vous préférez la version nettoyée. L'original reste "
                      "disponible : décochez pour le garder. Les parties « supposées » (en orange) ne sont pas écrites "
                      "telles quelles sur la facture."), "discret", retour_ligne=True),
            self.tableau,
            rangee(bouton(tr("Tout cocher"), lambda: self.tableau.tout(True)), bouton(tr("Tout décocher"), lambda: self.tableau.tout(False)),
                   None, bouton(tr("Annuler"), self.reject), bouton(tr("Utiliser les noms cochés"), self._valider, principal=True)),
            marge=16, espace=10))

    def _valider(self) -> None:
        self.choix = {n: self.resultats[n]["propose"] for n in self.tableau.coches()}
        self.accept()
