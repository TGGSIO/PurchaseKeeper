"""Factures : dépôt de fichiers, lecture automatique, écran de vérification, liste des factures."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QKeySequence, QPen, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QLabel, QLineEdit, QPlainTextEdit,
                               QRadioButton, QSplitter, QTableWidget, QTableWidgetItem, QWidget)

from ... import achats, suggestions
from ...factures import automatique, enregistrement, lecture
from ...factures.resume_commande import LIBELLE as JUSTIFICATIF
from ...factures.enregistrement import LigneSaisie, Saisie
from ...factures.extraction import Extraction, extraire, frais_de_port
from ...outils import date_fr, decimal, euro, lire_saisie, pluriel
from .. import theme
from ..composants import (Cel, ChampChoix, ChampDate, ChampMontant, Liste, MessageBas, Page, RangeeSouple, Rendu, bouton,
                          carte_liste, cel_date, cel_euro, colonne, confirmer, definir_niveau, etiquette, executer, informer, rangee,
                          zone_defilante)
from ..controles import Entree, Groupe, Icone, Interrupteur, Onglets, Repli, Surface
from ..dialogues import FILTRE_FACTURES, choix_categories, choix_magasins, ouvrir_fichier       # noqa: F401
from ..envers import numero
from ..fichiers import Visionneuse, ZoneFichiers, voir_fichier
from ..hote import PanneauPage, message, supprimer_avec_annulation
from ..illustrations import EcranVide
from ..ia_factures import AssistantFacture
from ...langues import donnee, origine, tr


_verrou_lecture = threading.Lock()   # PyMuPDF et Tesseract ne lisent qu'un fichier à la fois


def analyser(chemin: Path) -> tuple:
    """Lecture complète d'un fichier (dans un fil à part, sans toucher à la base)."""
    with _verrou_lecture:
        lu = lecture.lire_fichier(chemin)
    return chemin, lu, extraire(lu.texte), enregistrement.empreinte(chemin)


class ZoneDepot(Surface):
    """Grande zone où glisser des fichiers."""

    fichiers = Signal(list)

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self._dessus = False
        self.titre = etiquette(tr("Glissez vos factures ici"), "titre2")
        self.detail = etiquette(tr("PDF, JPG ou PNG, un ou plusieurs fichiers. Vous pouvez aussi coller une image (Ctrl+V). "
                                "Tout est lu sur ce PC, rien n'est envoyé sur Internet."), "aide", retour_ligne=True)
        for label in (self.titre, self.detail):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detail.setFixedWidth(440)
        self.choisir = bouton(tr("Choisir des fichiers"), principal=True)
        self.setLayout(colonne(rangee(None, Icone("depot", 30, "lien", 1.3), None), self.titre,
                               rangee(None, self.detail, None), 6, rangee(None, self.choisir, None), espace=6))
        self.layout().setContentsMargins(20, 22, 20, 22)

    def dessiner(self, p) -> None:
        if self._dessus:
            p.setPen(QPen(QColor(theme.couleurs["accent"]), 2))
            p.setBrush(QColor(theme.couleurs["accent_pale"]))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 13, 13)

    def _acceptables(self, evenement) -> list[str]:
        donnees = evenement.mimeData()
        if not donnees.hasUrls():
            return []
        return [u.toLocalFile() for u in donnees.urls()
                if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in lecture.EXTENSIONS]

    def dragEnterEvent(self, evenement):
        if self._acceptables(evenement):
            evenement.acceptProposedAction()
            self._survol(True)

    def dragLeaveEvent(self, evenement):
        self._survol(False)

    def dropEvent(self, evenement):
        self._survol(False)
        chemins = self._acceptables(evenement)
        if chemins:
            evenement.acceptProposedAction()
            self.fichiers.emit(chemins)

    def _survol(self, actif: bool) -> None:
        self._dessus = actif
        self.update()


class Apercu(Visionneuse):
    """Facture affichée à droite de l'écran de vérification (visionneuse de l'appli : pages et zoom).
    « Ouvrir le fichier » l'affiche en grand dans la visionneuse, toujours dans l'appli."""

    def __init__(self, chemin: Path):
        super().__init__(chemin, bouton(tr("Ouvrir le fichier"), lambda: voir_fichier(self.chemin), court=True,
                                        aide=tr("Afficher la facture en grand, dans l'appli")))


def sur_deux_lignes(texte: str, largeur: int = 235) -> str:
    """Un choix trop long passe à la ligne : Qt ne le fait pas seul, et la page serait coupée à droite."""
    mots, mesure = texte.split(" "), QFontMetrics(theme.police(13)).horizontalAdvance
    if mesure(texte) <= largeur or len(mots) < 2:
        return texte
    coupes = [(" ".join(mots[:i]), " ".join(mots[i:])) for i in range(1, len(mots))]
    return "\n".join(min(coupes, key=lambda c: max(mesure(c[0]), mesure(c[1]))))


class TableArticles(QTableWidget):
    """Le nom de l'article prend la place qui reste, sans jamais devenir illisible (sinon le tableau défile)."""

    def resizeEvent(self, evenement):                   # noqa: N802
        super().resizeEvent(evenement)
        self.setColumnWidth(0, max(150, self.viewport().width() - sum(self.columnWidth(c) for c in (1, 2, 3))))


class DialogueVerification(PanneauPage):
    """Écran de vérification, en page entière dans la fenêtre : champs détectés à gauche, facture à droite.
    On corrige, puis on valide. « Retour » revient à la page Factures sans rien enregistrer."""

    def __init__(self, parent: QWidget, ctx, chemin: Path, lu: lecture.Lecture, extraction: Extraction,
                 empreinte: str, position: str = "", raisons: list[tuple[str, str]] | None = None):
        super().__init__(parent)
        self.raisons = list(raisons or [])         # contrôles automatiques qui ont échoué (champs à vérifier)
        self.ctx, self.db = ctx, ctx.db
        self.chemin, self.lu, self.extraction, self.empreinte = chemin, lu, extraction, empreinte
        self.resultat = None
        self.retour_demande = False            # « Retour » : on arrête aussi les factures suivantes
        self.b_retour.clicked.disconnect()
        self.b_retour.clicked.connect(self._retour)
        self.setWindowTitle(tr("Vérifier la facture {0}: {1}", position, chemin.name))

        gauche = QWidget()
        coordonnees = self._groupe_magasin()      # crée aussi le champ « Magasin », placé en tête de la facture
        facture, articles = self._groupe_facture(), self._groupe_articles()
        self.ia = AssistantFacture(self)          # l'IA locale en secours : elle propose, rien n'est repris sans clic
        self.ia.groupe.hide()                     # simplification 2026-12 : volet IA retiré de l'écran
        gauche.setLayout(colonne(*self._bandeaux(), self.ia.groupe, facture, articles, coordonnees, None, espace=20))
        gauche.layout().setContentsMargins(20, 6, 14, 20)
        droite = Onglets(espace=10)
        droite.addTab(Apercu(chemin), tr("Facture"))
        texte = QPlainTextEdit(extraction.texte or tr("(aucun texte lu)"))
        texte.setReadOnly(True)
        droite.addTab(texte, tr("Texte lu"))
        self.onglets_droite, self.texte_lu = droite, texte
        cote_droit = QWidget()
        cote_droit.setLayout(colonne(droite))
        cote_droit.layout().setContentsMargins(4, 6, 16, 0)
        separateur = QSplitter()
        separateur.setChildrenCollapsible(False)
        separateur.addWidget(zone_defilante(gauche))
        separateur.addWidget(cote_droit)
        separateur.setStretchFactor(0, 5)
        separateur.setStretchFactor(1, 6)
        separateur.setSizes([600, 680])

        aide = etiquette(tr("Rien n'est enregistré avant de valider."), "aide", retour_ligne=True)
        self.message = MessageBas(aide)
        bas = rangee(aide, self.message,
                     bouton(tr("Ignorer cette facture"), self.reject),
                     bouton(tr("Valider et enregistrer"), self._valider, principal=True), espace=10)
        bas.setStretch(0, 1)
        bas.setStretch(1, 1)
        bas.setContentsMargins(20, 0, 20, 16)
        self.setLayout(colonne(separateur, bas, espace=12))
        self.layout().setStretch(0, 1)
        self._actualiser_ecart()
        self._actualiser_doublons()
        self._marquer_douteux()

    def _marquer_douteux(self) -> None:
        """Encadre en orange les champs dont un contrôle automatique a échoué."""
        champs = {"magasin": [self.magasin], "date": [self.date.edition], "total": [self.total],
                  "articles": [self.articles], "chiffres": [self.articles, self.total]}
        for cle, _ in self.raisons:
            for widget in champs.get(cle, []):
                widget.setProperty("douteux", True)
                widget.style().unpolish(widget)
                widget.style().polish(widget)

    def _retour(self) -> None:
        self.retour_demande = True
        self.reject()

    # --- construction ---------------------------------------------------------------------

    def _bandeaux(self) -> list[QWidget]:
        bandeaux = []
        if self.raisons:
            bandeaux.append(self._bandeau(
                tr("À vérifier (l'appli n'a rien enregistré toute seule) : ")
                + " ; ".join(texte for _, texte in self.raisons) + tr(". Les champs en cause sont encadrés en orange."),
                "orange"))
        if self.lu.avertissement:
            bandeaux.append(self._bandeau(self.lu.avertissement, "rouge"))
        if self.lu.methode == "ocr":
            bandeaux.append(self._bandeau(
                tr("Document lu par reconnaissance de caractères (OCR) : les chiffres peuvent contenir des erreurs, "
                "comparez-les avec la facture à droite."), "orange"))
        elif self.lu.methode == "texte":
            bandeaux.append(self._bandeau(tr("Texte lu directement dans le PDF. Vérifiez quand même les champs."), "ok"))
        self.bandeau_doublon = self._bandeau("", "orange")
        self.bandeau_doublon.hide()
        bandeaux.append(self.bandeau_doublon)
        return bandeaux

    @staticmethod
    def _bandeau(texte: str, niveau: str) -> QLabel:
        label = etiquette(texte, "bandeau", niveau, retour_ligne=True)
        return label

    def _groupe_magasin(self) -> Repli:
        e = self.extraction
        self.magasin = ChampChoix([(m[1], m[1]) for m in choix_magasins(self.db)], e.magasin, modifiable=True)
        self.magasin.setEditText(e.magasin)
        self.adresse = QLineEdit(e.adresse)
        self.telephone = numero(QLineEdit(e.telephone))
        self.email = QLineEdit(e.email)
        self.site = QLineEdit(e.site)
        groupe = Groupe()
        groupe.addRow(tr("Adresse"), self.adresse)
        groupe.addRow(tr("Téléphone"), self.telephone)
        groupe.addRow(tr("E-mail"), self.email)
        groupe.addRow(tr("Site"), self.site)
        return Repli(tr("Coordonnées du magasin"), groupe)

    def _groupe_facture(self) -> Groupe:
        e = self.extraction
        self.date = ChampDate(e.date)
        self.numero_facture = numero(QLineEdit(e.numero_facture))
        self.numero_commande = numero(QLineEdit(e.numero_commande))
        self.total = ChampMontant(e.total)
        self.tva = ChampMontant(e.tva, indication=tr("facultatif"))
        self.paiement = ChampChoix([("", "")] + [(m, donnee(m)) for m in achats.MOYENS_PAIEMENT], e.moyen_paiement,
                                   modifiable=True)
        self.suivi = numero(QLineEdit(e.numero_suivi))
        self.suivi.setPlaceholderText(tr("aucun numéro de suivi trouvé"))
        self.suivre = Interrupteur(tr("Suivre ce colis"))
        self.suivre.setChecked(bool(e.numero_suivi))
        self.en_ligne = Interrupteur(tr("Achat en ligne ou à distance"))
        self.en_ligne.setChecked(e.en_ligne)
        self.occasion = ChampChoix([(False, tr("Neuf")), (True, tr("Occasion"))], False)
        for champ in (self.numero_facture, ):
            champ.editingFinished.connect(self._actualiser_doublons)
        self.total.editingFinished.connect(self._actualiser_doublons)
        self.total.editingFinished.connect(self._actualiser_ecart)
        self.date.changee.connect(self._actualiser_doublons)
        groupe = Groupe(tr("Facture"))
        groupe.addRow(tr("Magasin"), self.magasin)
        groupe.addRow(tr("Date"), self.date)
        groupe.addRow(tr("Total TTC"), self.total)
        groupe.addRow(tr("Dont TVA"), self.tva)
        groupe.addRow(tr("N° de facture"), self.numero_facture)
        groupe.addRow(tr("N° de commande"), self.numero_commande)
        groupe.addRow(tr("Moyen de paiement"), self.paiement)
        groupe.addRow(tr("Neuf ou occasion"), self.occasion)
        groupe.addRow("", self.en_ligne)
        groupe.addRow(tr("N° de suivi"), self.suivi)
        groupe.addRow("", self.suivre)
        return groupe

    def _groupe_articles(self) -> Groupe:
        self.categories = choix_categories(self.db)
        self.articles = TableArticles(0, 4)
        self.articles.setHorizontalHeaderLabels([tr("Article"), tr("Qté"), tr("Prix TTC"), tr("Catégorie")])
        self.articles.verticalHeader().setVisible(False)
        self.articles.verticalHeader().setDefaultSectionSize(42)
        self.articles.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.articles.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)    # Ctrl + clic : fusion
        entete = self.articles.horizontalHeader()
        entete.setFont(theme.police(12.5))
        self.articles.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.articles.setObjectName("liste")
        self.articles.setShowGrid(False)
        self.articles.setWordWrap(False)
        self.articles.setColumnWidth(1, 44)
        self.articles.setColumnWidth(2, 84)
        self.articles.setColumnWidth(3, 160)
        self.articles.setMinimumHeight(180)
        for ligne in self.extraction.lignes:
            self._ajouter_ligne(ligne.nom, ligne.quantite, ligne.prix)
        self.articles.itemChanged.connect(lambda _: self._actualiser_ecart())

        self.par_ligne = QRadioButton(sur_deux_lignes(tr("Un achat par ligne")))
        self.un_seul = QRadioButton(sur_deux_lignes(tr("Un seul achat pour toute la facture, nommé :")))
        self.nom_unique = QLineEdit(self.extraction.lignes[0].nom if len(self.extraction.lignes) == 1 else "")
        self.nom_unique.setPlaceholderText(tr("Achat {0}", self.extraction.magasin).strip())
        (self.par_ligne if self.extraction.lignes else self.un_seul).setChecked(True)
        self.par_ligne.toggled.connect(self._actualiser_ecart)
        self.ecart = etiquette("", "petit", retour_ligne=True)
        self.repartir = Interrupteur(tr("Répartir l'écart sur les articles (frais de port, remise...)"))
        self.repartir.setChecked(True)

        choix = QButtonGroup(self)                 # les deux boutons sont dans des lignes différentes
        choix.addButton(self.par_ligne)
        choix.addButton(self.un_seul)
        boutons = [bouton(tr("Ajouter"), lambda: self._ajouter_ligne("", 1, None, editer=True), court=True,
                          aide=tr("Ajouter une ligne d'article")),
                   bouton(tr("Retirer"), self._retirer_ligne, court=True, aide=tr("Retirer les lignes choisies")),
                   bouton(tr("Fusionner"), self._fusionner_lignes, court=True,
                          aide=tr("Lignes choisies (Ctrl + clic) réunies en une seule")),
                   bouton(tr("Séparer"), self._separer_ligne, court=True,
                          aide=tr("Une ligne de quantité 3 devient 3 objets"))]
        actions = RangeeSouple(rangee(*boutons[:2], None, espace=5), rangee(*boutons[2:], None, espace=5))
        groupe = Groupe(tr("Articles"))
        tableau = QWidget()
        tableau.setLayout(colonne(self.articles, actions, self.ecart, espace=8))
        tableau.layout().setContentsMargins(2, 0, 2, 12)
        actions.setContentsMargins(10, 0, 8, 0)
        self.ecart.setContentsMargins(14, 0, 14, 0)
        groupe.corps.addWidget(tableau)
        groupe.addRow("", self.repartir)
        groupe.addRow("", self.par_ligne)
        un_seul = QWidget()
        un_seul.setLayout(colonne(self.un_seul, self.nom_unique, espace=6))
        groupe.addRow("", un_seul)
        return groupe

    def _ajouter_ligne(self, nom: str, quantite: int, prix: float | None, editer: bool = False,
                       categorie: int | None = None) -> None:
        r = self.articles.rowCount()
        self.articles.blockSignals(True)
        self.articles.insertRow(r)
        self.articles.setItem(r, 0, QTableWidgetItem(nom))
        qte = QTableWidgetItem(str(quantite))
        qte.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.articles.setItem(r, 1, qte)
        montant = QTableWidgetItem(decimal(prix))
        montant.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.articles.setItem(r, 2, montant)
        probable = categorie or self.db.id_categorie(suggestions.categorie_probable(nom), creer=False)
        self.articles.setCellWidget(r, 3, ChampChoix(self.categories, probable))
        self.articles.blockSignals(False)
        if editer:
            self.articles.setCurrentCell(r, 0)
            self.articles.editItem(self.articles.item(r, 0))
        if hasattr(self, "ecart"):
            self._actualiser_ecart()

    def _retirer_ligne(self) -> None:
        lignes = sorted({i.row() for i in self.articles.selectedIndexes()} or
                        ({self.articles.currentRow()} if self.articles.currentRow() >= 0 else set()), reverse=True)
        for r in lignes:
            self.articles.removeRow(r)
        self._actualiser_ecart()

    def _ligne_saisie(self, r: int) -> LigneSaisie:
        nom = (self.articles.item(r, 0).text() if self.articles.item(r, 0) else "").strip()
        quantite = lire_saisie(self.articles.item(r, 1).text() if self.articles.item(r, 1) else "") or 1
        prix = lire_saisie(self.articles.item(r, 2).text() if self.articles.item(r, 2) else "")
        return LigneSaisie(nom, max(1, int(quantite)), prix, self.articles.cellWidget(r, 3).valeur())

    def _fusionner_lignes(self) -> None:
        from ...factures.decoupage import Article, fusionner
        lignes = sorted({i.row() for i in self.articles.selectedIndexes()})
        if len(lignes) < 2:
            self.message.setText(tr("Choisissez au moins deux lignes (Ctrl + clic) pour les fusionner."))
            return
        saisies = [self._ligne_saisie(r) for r in lignes]
        fusion = Article(saisies[0].nom, saisies[0].quantite, saisies[0].prix, categorie_id=saisies[0].categorie_id)
        for s in saisies[1:]:
            fusion = fusionner(fusion, Article(s.nom, s.quantite, s.prix, categorie_id=s.categorie_id))
        for r in reversed(lignes):
            self.articles.removeRow(r)
        self._ajouter_ligne(fusion.nom, fusion.quantite, fusion.prix, categorie=fusion.categorie_id)
        self.message.setText("")

    def _separer_ligne(self) -> None:
        from ...factures.decoupage import Article, separer
        r = self.articles.currentRow()
        if r < 0 or self._ligne_saisie(r).quantite <= 1:
            self.message.setText(tr("Choisissez une ligne dont la quantité est supérieure à 1."))
            return
        s = self._ligne_saisie(r)
        self.articles.removeRow(r)
        for morceau in separer(Article(s.nom, s.quantite, s.prix)):
            self._ajouter_ligne(morceau.nom, morceau.quantite, morceau.prix, categorie=s.categorie_id)
        self.message.setText("")

    # --- lecture des champs ---------------------------------------------------------------

    def _lignes(self) -> list[LigneSaisie]:
        lignes = []
        for r in range(self.articles.rowCount()):
            nom = (self.articles.item(r, 0).text() if self.articles.item(r, 0) else "").strip()
            if not nom:
                continue
            quantite = lire_saisie(self.articles.item(r, 1).text() if self.articles.item(r, 1) else "") or 1
            prix = lire_saisie(self.articles.item(r, 2).text() if self.articles.item(r, 2) else "")
            lignes.append(LigneSaisie(nom, max(1, int(quantite)), prix, self.articles.cellWidget(r, 3).valeur()))
        return lignes

    def _actualiser_ecart(self) -> None:
        lignes = self._lignes()
        somme = round(sum(l.prix or 0 for l in lignes), 2)
        total = self.total.valeur()
        ecart = round(total - somme, 2) if total is not None and lignes else 0.0
        texte = tr("{0}, somme des lignes : {1}", pluriel(len(lignes), 'article'), euro(somme))
        if total is not None:
            texte += tr(", total de la facture : {0}", euro(total))
        montrer = bool(lignes) and abs(ecart) >= 0.01 and somme > 0 and self.par_ligne.isChecked()
        if montrer:
            port = frais_de_port(self.extraction.texte)
            raison = tr(" (frais de port lus : {0})", euro(port)) if port and abs(port - ecart) < 0.01 else ""
            texte += tr(", écart : {0}{1}", euro(ecart), raison)
        self.ecart.setText(texte)
        self._ecart_a_repartir = montrer
        self.repartir.setVisible(montrer)
        self.nom_unique.setEnabled(self.un_seul.isChecked())

    def _actualiser_doublons(self) -> None:
        doublons = enregistrement.chercher_doublons(
            self.db, self.numero_facture.text(), self.total.valeur(), self.date.valeur(), self.empreinte)
        self.bandeau_doublon.setVisible(bool(doublons))
        self.bandeau_doublon.setText(tr("Doublon possible : ") + " ; ".join(doublons)
                                     + tr(". Vous pouvez l'ignorer, ou l'enregistrer quand même."))
        self._doublons = doublons

    def _saisie(self) -> Saisie:
        lignes = self._lignes()
        total = self.total.valeur()
        somme = sum(l.prix or 0 for l in lignes)
        if (self.par_ligne.isChecked() and self._ecart_a_repartir and self.repartir.isChecked()
                and total is not None and somme > 0):
            # L'écart (port, remise) est réparti selon les prix ; la dernière ligne absorbe les centimes.
            reste = total
            for l in lignes[:-1]:
                l.prix = round((l.prix or 0) * total / somme, 2)
                reste -= l.prix
            lignes[-1].prix = round(reste, 2)
        return Saisie(
            fichier=self.chemin, magasin=self.magasin.currentText().strip(), adresse=self.adresse.text().strip(),
            telephone=self.telephone.text().strip(), email=self.email.text().strip(),
            site=self.site.text().strip(), date=self.date.valeur(),
            numero_facture=self.numero_facture.text().strip(), numero_commande=self.numero_commande.text().strip(),
            total=total, tva=self.tva.valeur(), moyen_paiement=origine(self.paiement.currentText().strip()),
            numero_suivi=self.suivi.text().strip(), en_ligne=self.en_ligne.isChecked(),
            occasion=bool(self.occasion.valeur()), lignes=lignes,
            un_achat_par_ligne=self.par_ligne.isChecked(), nom_achat=self.nom_unique.text().strip(),
            suivre_colis=self.suivre.isChecked(), texte=self.extraction.texte)

    def _valider(self) -> None:
        self.articles.setCurrentItem(None)      # termine une saisie en cours dans le tableau
        saisie = self._saisie()
        if saisie.un_achat_par_ligne and not saisie.lignes:
            self.message.setText(tr("Ajoutez au moins un article, ou choisissez « Un seul achat »."))
            return
        if not saisie.un_achat_par_ligne and saisie.total is None and not saisie.lignes:
            self.message.setText(tr("Indiquez au moins le total de la facture."))
            return
        self._actualiser_doublons()
        if self._doublons and not confirmer(
                self, tr("Doublon possible"), tr("Cette facture semble déjà enregistrée :\n\n- ")
                + "\n- ".join(self._doublons) + tr("\n\nL'enregistrer quand même ?"), tr("Enregistrer quand même")):
            return
        self.resultat = enregistrement.enregistrer(self.db, saisie)
        if self.ctx.traitement is not None:       # quantité, paiement par défaut, puis IA (nom court, marque...)
            self.ctx.traitement.apres_creation(self.resultat.achat_ids, self.extraction)
        self.ctx.modifie.emit()
        if self.resultat.colis_id:
            self.ctx.colis_ajoute.emit()
        self.accept()


class PageFactures(Page):
    titre = tr("Factures")

    def construire(self) -> None:
        self.setAcceptDrops(True)
        self.depot = ZoneDepot()
        self.depot.fichiers.connect(self.lire)
        self.depot.choisir.clicked.connect(self.choisir)
        self.etat = etiquette("", "petit", retour_ligne=True)
        self.disposition.addWidget(self.depot)
        self.disposition.addWidget(self.etat)

        self.tableau = Liste([tr("Date"), tr("Magasin"), tr("N° de facture"), tr("Total TTC"), tr("Achats liés")], self._actions)
        self.tableau.active.connect(self.ouvrir)
        self.carte = carte_liste(self.tableau)
        self.resume = etiquette("", "discret")
        self.resume.setContentsMargins(16, 0, 0, 0)
        self.vide = EcranVide("factures", tr("Aucune facture enregistrée"), tr("Glissez un PDF ou une photo dans le cadre "
                                          "au-dessus : l'appli lit le magasin, la date et les articles."))
        enregistrees = QWidget()
        enregistrees.setLayout(colonne(self.resume, self.carte, self.vide, None, espace=10))

        # File « À vérifier » : factures lues mais pas sûres, rien n'est enregistré avant vérification.
        self.attente = Liste([tr("Fichier"), tr("Ajoutée le"), tr("À vérifier")], self._actions_attente)
        self.attente.active.connect(self._verifier_attente)
        self.carte_attente = carte_liste(self.attente)
        self.vide_attente = EcranVide("factures", tr("Rien à vérifier"), tr("Toutes les factures déposées sont traitées."))
        self.actions_attente = QWidget()
        self.actions_attente.setLayout(rangee(
            etiquette(tr("Rien n'est enregistré tant que vous n'avez pas validé."), "aide", retour_ligne=True),
            bouton(tr("Tout vérifier"), lambda: self.ctx.traitement.verifier_tout())))
        self.actions_attente.layout().setStretch(0, 1)
        self.actions_attente.layout().setContentsMargins(16, 0, 0, 0)
        attente = QWidget()
        attente.setLayout(colonne(self.actions_attente, self.carte_attente, self.vide_attente, None, espace=10))

        self.onglets = Onglets()
        self.onglets.addTab(enregistrees, tr("Factures enregistrées"))
        self.onglets.addTab(attente, tr("À vérifier"))
        self.disposition.addWidget(self.onglets, 1)
        self.ctx.traitement.file_changee.connect(lambda _: self.perimer())
        self._en_cours = 0
        coller = QShortcut(QKeySequence(QKeySequence.StandardKey.Paste), self)
        coller.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        coller.activated.connect(self.coller)

    def _actions(self, ident: int) -> list[Entree]:
        return [Entree(tr("Ouvrir le fichier"), lambda: self.ouvrir(ident)), Entree(trait=True),
                Entree(tr("Supprimer"), lambda: self.supprimer(ident), danger=True)]

    def _actions_attente(self, ident: int) -> list[Entree]:
        return [Entree(tr("Vérifier"), lambda: self._verifier_attente(ident)), Entree(trait=True),
                Entree(tr("Retirer de la file"), lambda: self._retirer_attente(ident), danger=True)]

    def rafraichir(self) -> None:
        disponible, message = lecture.etat_ocr()
        if not self._en_cours:
            # Seulement si la lecture des images ne marche pas (sinon, rien à dire).
            self.etat.setText("" if disponible else message)
            self.etat.setVisible(not disponible)
            definir_niveau(self.etat, "rouge")
        factures = enregistrement.lister(self.db)
        self.tableau.remplir([(f["id"], [
            cel_date(f["date_facture"]), f["magasin"] or "",
            Cel(JUSTIFICATIF, niveau="orange", aide=JUSTIFICATIF) if f["nature"] == "justificatif" else (f["numero_facture"] or ""),
            cel_euro(f["total_ttc"]),
            Cel(f["achats"] or tr("aucun achat lié"), niveau="" if f["achats"] else "gris")]) for f in factures],
            {f["id"]: Rendu("factures", f["magasin"] or tr("Magasin inconnu"), ", ".join(x for x in (
                date_fr(f["date_facture"]) if f["date_facture"] else "",
                JUSTIFICATIF if f["nature"] == "justificatif" else f["numero_facture"] or "",
                f["achats"] or tr("aucun achat lié")) if x),
                euro(f["total_ttc"]) if f["total_ttc"] is not None else "") for f in factures})
        self.resume.setText(pluriel(len(factures), "facture") if factures else "")
        for w in (self.carte, self.resume):
            w.setVisible(bool(factures))
        self.vide.setVisible(not factures)
        en_attente = automatique.en_attente(self.db)
        raisons = {a["id"]: " ; ".join(t for _, t in json.loads(a["raisons"] or "[]")) for a in en_attente}
        self.attente.remplir([(a["id"], [a["nom_original"] or "", cel_date(a["ajoute_le"]),
                                         Cel(raisons[a["id"]], niveau="orange")])
                              for a in en_attente],
                             {a["id"]: Rendu("factures", a["nom_original"] or "facture", raisons[a["id"]],
                                             date_fr(a["ajoute_le"][:10]), "secondaire", niveau_detail="orange")
                              for a in en_attente})
        self.carte_attente.setVisible(bool(en_attente))
        self.actions_attente.setVisible(bool(en_attente))
        self.vide_attente.setVisible(not en_attente)
        self.onglets.setTabText(1, tr("À vérifier ({0})", len(en_attente)) if en_attente else tr("À vérifier"))

    # --- file « À vérifier » et créations automatiques -----------------------------------

    def _verifier_attente(self, attente_id) -> None:
        if attente_id is None:
            message(tr("Choisissez d'abord une facture de la file."), "orange")
            return
        self.ctx.traitement.verifier(attente_id)

    def _retirer_attente(self, attente_id=None) -> None:
        attente_id = attente_id if attente_id is not None else self.attente.ident()
        if attente_id is not None:
            supprimer_avec_annulation(self.db, tr("Facture retirée de la file « À vérifier »."),
                                      lambda: automatique.retirer_attente(self.db, attente_id), self.ctx.modifie.emit)

    # --- dépôt sur toute la page ----------------------------------------------------------

    def dragEnterEvent(self, evenement):
        self.depot.dragEnterEvent(evenement)

    def dragLeaveEvent(self, evenement):
        self.depot.dragLeaveEvent(evenement)

    def dropEvent(self, evenement):
        self.depot.dropEvent(evenement)

    # --- lecture --------------------------------------------------------------------------

    def choisir(self) -> None:
        from ..choix_fichier import choisir_fichiers
        fichiers = choisir_fichiers(tr("Choisir des factures"), lecture.EXTENSIONS)
        if fichiers:
            self.lire([str(f) for f in fichiers])

    def lire(self, fichiers: list[str]) -> None:
        """Factures déposées ou choisies : création automatique si tout est sûr, sinon file « À vérifier »."""
        self.ctx.traitement.deposer(fichiers)

    def _echec(self, message: str) -> None:
        self._en_cours = 0
        self.rafraichir()
        informer(self, tr("Lecture impossible"), tr("La lecture a échoué :\n{0}", message), erreur=True)

    def _verifier(self, analyses: list[tuple]) -> None:
        self._en_cours = max(0, self._en_cours - len(analyses))
        self.rafraichir()
        enregistrees, vues = 0, 0
        for numero, (chemin, lu, extraction, empreinte) in enumerate(analyses, start=1):
            position = f"{numero}/{len(analyses)} " if len(analyses) > 1 else ""
            # L'écran de vérification s'affiche en page entière, dans la fenêtre (« ← Retour » pour revenir).
            dialogue = DialogueVerification(self.window(), self.ctx, chemin, lu, extraction, empreinte, position)
            vues += 1
            if executer(dialogue):
                enregistrees += 1
            elif dialogue.retour_demande:
                break
        if len(analyses) > 1 or enregistrees:
            texte = tr("{0} sur {1}", pluriel(enregistrees, 'facture enregistrée', 'factures enregistrées'),
                       len(analyses))
            if vues < len(analyses):
                texte += tr(" ({0} non vérifiée{1} : ", len(analyses) - vues,
                            's' if len(analyses) - vues > 1 else '')
                texte += tr("déposez-les de nouveau pour les traiter)")
            message(texte + ".", "ok" if enregistrees else "info")

    def coller(self) -> None:
        """Ctrl+V sur la page Factures : une image ou des fichiers copiés sont lus comme des factures déposées."""
        zone = ZoneFichiers("", lecture.EXTENSIONS)
        zone.fichiers.connect(lambda fichiers: self.lire([str(f) for f in fichiers]))
        zone.coller()
        zone.deleteLater()

    # --- liste ----------------------------------------------------------------------------

    def ouvrir(self, facture_id) -> None:
        """« Ouvrir le fichier » : la facture s'affiche dans la visionneuse de l'appli."""
        if facture_id is None:
            message(tr("Choisissez d'abord une facture dans la liste."), "orange")
            return
        facture = self.db.lire("factures", facture_id)
        if facture:
            ouvrir_fichier(facture["fichier"] or "", facture["nom_original"] or "")

    def supprimer(self, facture_id=None) -> None:
        """Suppression immédiate, avec « Annuler » pendant quelques secondes (les achats liés sont conservés)."""
        facture_id = facture_id if facture_id is not None else self.tableau.ident()
        if facture_id is None:
            return
        supprimer_avec_annulation(self.db, tr("Facture supprimée (les achats liés sont conservés)."),
                                  lambda: enregistrement.supprimer_facture(self.db, facture_id), self.ctx.modifie.emit)
