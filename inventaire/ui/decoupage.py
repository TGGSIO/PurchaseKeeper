"""Écran de découpage d'un fichier qui contient plusieurs factures (ou une facture et un avoir).

En page entière, dans la fenêtre : à gauche ce que l'appli a trouvé (documents, contrôle du total de chacun,
doublons) et le tableau des articles, modifiable ; à droite le fichier. On peut fusionner deux lignes, séparer
une ligne de quantité N en N objets, changer le prix ou la quantité, retirer ou ajouter une ligne. Rien n'est
enregistré avant « Valider et enregistrer ».

Sert aussi à « Ré-analyser cette facture » depuis la fiche d'un ancien achat (enregistrement annulable).
"""

from __future__ import annotations

import copy
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QLineEdit, QPlainTextEdit, QSplitter, QTableWidget,
                               QTableWidgetItem, QWidget)

from .. import achats, suggestions
from ..factures import commandes, decoupage
from ..factures.commandes import Commun
from ..factures.decoupage import Analyse, Article, Document
from ..factures.lecture import Lecture
from ..outils import date_fr, decimal, lire_date, lire_saisie, pluriel
from .composants import (ChampChoix, ChampDate, ChampMontant, EtiquetteSouple, MessageBas, RangeeSouple, bouton, colonne,
                         confirmer, definir_douteux, definir_niveau, etiquette, rangee, zone_defilante)
from . import theme
from .controles import Groupe, Interrupteur, Onglets
from .dialogues import choix_categories, choix_magasins
from .fichiers import Visionneuse
from .hote import PanneauPage, message
from ..langues import defaire, donnee, origine, tr

COLONNES = [tr("Document"), tr("Article"), tr("Qté"), tr("Prix unitaire"), tr("Prix avant remise"), tr("Prix payé"), tr("Date d'achat"),
            tr("Réception"), tr("Catégorie")]
DOC, NOM, QTE, UNITAIRE, TOTAL, PAYE, ACHAT, RECEPTION, CATEGORIE = range(9)


def _montant(valeur: float | None) -> str:
    return decimal(valeur)


class PageDecoupage(PanneauPage):
    def __init__(self, parent: QWidget | None, ctx, chemin: Path, lu: Lecture, analyse: Analyse, empreinte: str,
                 raisons: list[tuple[str, str]] | None = None, reanalyse: tuple[int, int | None] | None = None,
                 pieces_jointes: list[Path] | None = None):
        super().__init__(parent)
        self.ctx, self.db = ctx, ctx.db
        self.chemin, self.lu, self.empreinte = Path(chemin), lu, empreinte
        self.documents: list[Document] = copy.deepcopy(analyse.documents)
        self.reanalyse = reanalyse                   # (facture, achat) : ré-analyse d'une facture déjà importée
        self.pieces_jointes = [Path(p) for p in pieces_jointes or [] if p]    # autres captures d'une commande
        self.raisons = list(raisons or [])
        self.resultat = None
        self.retour_demande = False
        self.b_retour.clicked.disconnect()
        self.b_retour.clicked.connect(self._retour)
        self.setWindowTitle(tr("Ré-analyser la facture : {0}", self.chemin.name) if reanalyse
                            else tr("Découper la facture : {0}", self.chemin.name))
        self._lignes: list[tuple[int, Article]] = []       # ligne du tableau -> (document, article)
        self._remplissage = False
        self._relecture = ""                         # message affiché pendant la relecture des montants

        sauf =(reanalyse[0],) if reanalyse else ()
        self.doublons = [commandes.doublon(self.db, d, sauf) for d in self.documents]
        if not reanalyse and empreinte and self.db.valeur("SELECT id FROM factures WHERE empreinte = ?", (empreinte,)):
            self.doublons = [d or tr("ce fichier a déjà été importé") for d in self.doublons]

        gauche = QWidget()
        gauche.setLayout(colonne(self._entete(), self._groupe_documents(), self._groupe_articles(),
                                 self._groupe_commun(), None, espace=20))
        gauche.layout().setContentsMargins(20, 6, 14, 20)
        droite = Onglets(espace=10)
        droite.addTab(Visionneuse(self.chemin), tr("Fichier"))
        texte = QPlainTextEdit((lu.texte or tr("(aucun texte lu)")).replace("\f", tr("\n— page suivante —\n")))
        texte.setReadOnly(True)
        droite.addTab(texte, tr("Texte lu"))
        # La colonne de gauche s'adapte à la largeur (jamais de débordement à droite) ; seul le tableau des articles
        # défile horizontalement si ses colonnes ne tiennent pas.
        self.zone_gauche = zone_defilante(gauche)
        self.zone_gauche.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.gauche = gauche
        separateur = QSplitter()
        separateur.setChildrenCollapsible(False)
        separateur.addWidget(self.zone_gauche)
        cote_droit = QWidget()
        cote_droit.setLayout(colonne(droite))
        cote_droit.layout().setContentsMargins(6, 6, 20, 0)
        separateur.addWidget(cote_droit)
        separateur.setStretchFactor(0, 3)
        separateur.setStretchFactor(1, 2)
        separateur.setSizes([680, 420])
        droite.setMinimumWidth(250)
        self.separateur = separateur

        aide = etiquette(tr("Rien n'est enregistré avant de valider."), "aide", retour_ligne=True)
        self.message = MessageBas(aide)
        self.b_ia = bouton(tr("Corriger les totaux avec l'IA"), self._corriger_avec_ia,
                           aide=tr("L'IA locale relit les documents dont le total ne tombe pas juste ; sa proposition "
                                "n'est reprise que si tout est vérifié"))
        self.b_valider = bouton(tr("Valider et enregistrer"), self._valider, principal=True)
        bas = rangee(aide, self.message, self.b_ia,
                     bouton(tr("Ignorer ce fichier"), self.reject), self.b_valider)
        bas.setStretch(0, 1)
        bas.setStretch(1, 1)
        bas.setContentsMargins(20, 0, 20, 16)
        self.setLayout(colonne(separateur, bas, espace=12))
        self.layout().setStretch(0, 1)
        self._remplir()
        if not reanalyse:
            QTimer.singleShot(0, self._relire_montants)

    # --- construction ---------------------------------------------------------------------

    def _entete(self) -> QWidget:
        analyse = Analyse(self.documents)
        texte = tr("Ce fichier contient {0}.", analyse.resume())
        if self.reanalyse:
            texte += (tr(" Les anciens achats de cette facture sont réutilisés (photos, documents et SAV restent "
                      "attachés) ; tout peut être annulé ensuite."))
        if self.raisons:
            texte += tr(" À vérifier : ") + " ; ".join(t for _, t in self.raisons) + "."
        # Texte complet, à la ligne : la hauteur suit la largeur réelle (jamais de dernière ligne coupée).
        self.bandeau = EtiquetteSouple(texte, "bandeau", "orange" if self.raisons else "ok")
        return self.bandeau

    def _groupe_documents(self) -> Groupe:
        self.grille_docs = Groupe(tr("Documents trouvés ({0})", len(self.documents)))
        self.cases, self.ports, self.remises, self.totaux, self.verdicts = [], [], [], [], []
        self.livraisons: dict[int, ChampDate] = {}
        self.notes_livraison: dict = {}
        for i, doc in enumerate(self.documents):
            case = Interrupteur(doc.libelle())
            case.setToolTip(doc.libelle())
            # Un résumé de commande est un document d'achat comme une facture : toujours coché au départ (même
            # doublon : il est alors signalé en orange et redemandé à la validation).
            case.setChecked(not self.doublons[i] or doc.nature == "justificatif")
            case.toggled.connect(lambda _: self._actualiser())
            port, remise, total = ChampMontant(doc.port, tr("port")), ChampMontant(doc.remise, tr("remise")), \
                ChampMontant(doc.total)
            for champ in (port, remise, total):
                champ.setMinimumWidth(66)
                champ.setMaximumWidth(95)
                champ.editingFinished.connect(self._lire_montants_docs)
            verdict = EtiquetteSouple("", "petit")
            self.cases.append(case)
            self.ports.append(port)
            self.remises.append(remise)
            self.totaux.append(total)
            self.verdicts.append(verdict)
            # Sur trois lignes : le document, ses montants, le verdict (tient dans un panneau étroit).
            nom_remise = tr("Rabais") if doc.nature == "justificatif" else tr("Remise")
            montants = RangeeSouple(
                rangee(etiquette(tr("Port"), "discret"), port, etiquette(nom_remise, "discret"), remise, None, espace=5),
                rangee(etiquette(tr("Total"), "discret"), total, None, espace=5))
            detail = colonne(case, montants, verdict, espace=6)
            if doc.nature == "justificatif":
                # Date de livraison : jamais sur un résumé de commande ; à compléter ici (sinon « à confirmer »).
                livraison = ChampDate(doc.date_livraison)
                livraison.changee.connect(lambda i=i: self._date_livraison(i))
                self.livraisons[i] = livraison
                detail.addLayout(rangee(etiquette(tr("Date de livraison"), "discret"), livraison, None))
                self.notes_livraison[i] = etiquette("", "petit", retour_ligne=True)
                detail.addWidget(self.notes_livraison[i])
            self.grille_docs.addRow("", detail)
        return self.grille_docs

    def _groupe_articles(self) -> Groupe:
        self.categories = choix_categories(self.db)
        self.tableau = QTableWidget(0, len(COLONNES))
        self.tableau.setHorizontalHeaderLabels(COLONNES)
        self.tableau.verticalHeader().setVisible(False)
        self.tableau.verticalHeader().setDefaultSectionSize(40)
        self.tableau.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tableau.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tableau.setObjectName("liste")
        self.tableau.setShowGrid(False)
        self.tableau.setWordWrap(False)
        entete = self.tableau.horizontalHeader()
        entete.setFont(theme.police(12.5))
        # Largeurs calculées d'après le contenu (_ajuster_colonnes) ; si tout ne tient pas, le tableau défile
        # horizontalement, et le texte complet d'une case s'affiche au survol.
        entete.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        entete.setStretchLastSection(False)
        entete.setMinimumSectionSize(40)
        self.tableau.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tableau.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.tableau.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.tableau.setMinimumWidth(260)
        self.tableau.setMinimumHeight(260)
        self.tableau.itemChanged.connect(self._cellule_modifiee)
        actions = RangeeSouple(rangee(
            bouton(tr("Fusionner"), self._fusionner, court=True,
                   aide=tr("Réunir les lignes choisies (Ctrl + clic) : deux lignes pour un même objet, ou une "
                        "désignation coupée en deux")),
            bouton(tr("Séparer"), self._separer, aide=tr("Une ligne de quantité 3 devient 3 objets"), court=True),
            None, espace=5), rangee(
            bouton(tr("Ajouter"), self._ajouter, aide=tr("Ajouter une ligne d'article"), court=True),
            bouton(tr("Retirer"), self._retirer, danger=True, aide=tr("Retirer les lignes choisies"), court=True), None,
            espace=5))
        actions.setContentsMargins(10, 0, 8, 0)
        aide = etiquette(tr("Double-clic sur une case pour la modifier ; Ctrl + clic pour choisir plusieurs lignes. Le port "
                         "et la remise sont répartis sur les articles au prorata de leur prix (la commande garde aussi "
                         "leur montant)."), "aide", retour_ligne=True)
        aide.setContentsMargins(14, 0, 14, 0)
        groupe = Groupe(tr("Articles détectés"))
        contenu = QWidget()
        contenu.setLayout(colonne(self.tableau, actions, aide, espace=8))
        contenu.layout().setContentsMargins(2, 0, 2, 12)
        groupe.corps.addWidget(contenu)
        return groupe

    def _groupe_commun(self) -> Groupe:
        e = next((d.extraction for d in self.documents if d.extraction.magasin), self.documents[0].extraction)
        self.magasin = ChampChoix([(m[1], m[1]) for m in choix_magasins(self.db)], e.magasin, modifiable=True)
        self.magasin.setEditText(e.magasin)
        self.paiement = ChampChoix([("", "")] + [(m, donnee(m)) for m in achats.MOYENS_PAIEMENT], e.moyen_paiement,
                                   modifiable=True)
        self.en_ligne = Interrupteur(tr("Achat en ligne ou à distance"))
        self.en_ligne.setToolTip(tr("Ouvre le droit de retour de 14 jours, compté depuis la réception de chaque article"))
        self.en_ligne.setChecked(e.en_ligne)
        self.occasion = ChampChoix([(False, tr("Neuf")), (True, tr("Occasion"))], False)
        for liste in (self.magasin, self.paiement):        # largeur fixe : un long nom ne fait pas déborder la page
            liste.setSizeAdjustPolicy(ChampChoix.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            liste.setMinimumContentsLength(14)
        suivi = next((d.extraction.numero_suivi for d in self.documents if d.extraction.numero_suivi), "")
        self.suivi = QLineEdit(suivi)
        self.suivi.setPlaceholderText(tr("aucun numéro de suivi trouvé"))
        self.suivre = Interrupteur(tr("Suivre ce colis"))
        self.suivre.setChecked(bool(suivi))
        groupe = Groupe(tr("Commun à tout le fichier"))
        groupe.addRow(tr("Magasin"), self.magasin)
        groupe.addRow(tr("Moyen de paiement"), self.paiement)
        groupe.addRow(tr("Neuf ou occasion"), self.occasion)
        groupe.addRow("", self.en_ligne)
        groupe.addRow(tr("N° de suivi"), self.suivi)
        groupe.addRow("", self.suivre)
        return groupe

    # --- tableau --------------------------------------------------------------------------

    def _remplir(self) -> None:
        self._remplissage = True
        self.tableau.setRowCount(0)
        self._lignes = [(i, a) for i, d in enumerate(self.documents) for a in d.articles]
        self._payes = self._prix_payes()
        for r, (i, a) in enumerate(self._lignes):
            doc = self.documents[i]
            self.tableau.insertRow(r)
            libelle = {"avoir": tr("Avoir "), "justificatif": tr("Justificatif ")}.get(doc.nature, tr("Facture ")) + (
                doc.numero or doc.extraction.numero_commande or tr("n° {0}", i + 1))
            cellule_doc = QTableWidgetItem(libelle)
            cellule_doc.setFlags(cellule_doc.flags() & ~Qt.ItemFlag.ItemIsEditable)
            cellule_doc.setToolTip(doc.libelle() + (tr(" (remboursement d'un article)") if doc.nature == "avoir" else ""))
            self.tableau.setItem(r, DOC, cellule_doc)
            cellule_nom = QTableWidgetItem(a.nom)
            cellule_nom.setToolTip(a.nom)                      # nom complet au survol s'il est coupé
            if a.illisible and not a.nom.strip():              # illisible : vide en orange plutôt qu'un nom faux
                cellule_nom.setBackground(QColor(240, 164, 60, 70))
                cellule_nom.setToolTip(tr("Nom illisible sur la capture : double-cliquez pour le saisir"))
            self.tableau.setItem(r, NOM, cellule_nom)
            for c, valeur in ((QTE, str(a.quantite)), (UNITAIRE, _montant(a.prix_unitaire)), (TOTAL, _montant(a.prix)),
                              (PAYE, _montant(self._payes[r])), (ACHAT, date_fr(a.date_achat)),
                              (RECEPTION, date_fr(a.date_reception))):
                item = QTableWidgetItem(valeur)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                                      if c in (QTE, UNITAIRE, TOTAL, PAYE) else Qt.AlignmentFlag.AlignCenter)
                if c == PAYE:                                  # calculé : port et remise répartis
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    item.setToolTip(tr("Prix réellement payé pour cet article : remise (ou rabais) et port répartis "
                                    "au prorata des prix. C'est ce prix qui sera enregistré."))
                self.tableau.setItem(r, c, item)
            if a.categorie_id is None and doc.nature != "avoir":
                a.categorie_id = self.db.id_categorie(suggestions.categorie_probable(a.nom), creer=False)
                a.categorie_suggeree = "règles" if a.categorie_id is not None else ""
            choix = ChampChoix(self.categories, a.categorie_id)
            choix.setMinimumWidth(0)
            choix.setSizeAdjustPolicy(ChampChoix.SizeAdjustPolicy.AdjustToContents)
            suggeree = {"IA": tr("suggérée par l'IA locale"), "règles": tr("suggérée d'après le nom")}.get(a.categorie_suggeree)
            choix.setToolTip(tr("{0} ({1}, à valider)", choix.currentText(), suggeree) if suggeree else choix.currentText())
            if suggeree:
                definir_douteux(choix, True)                    # orange : à valider
            choix.currentIndexChanged.connect(lambda _, art=a, ch=choix: (
                setattr(art, "categorie_id", ch.valeur()), setattr(art, "categorie_suggeree", ""),
                definir_douteux(ch, False), ch.setToolTip(ch.currentText())))
            choix.setEnabled(doc.nature != "avoir")
            self.tableau.setCellWidget(r, CATEGORIE, choix)
        self._remplissage = False
        self._ajuster_colonnes()
        self._actualiser()

    def _ajuster_colonnes(self) -> None:
        """Chaque colonne prend la largeur de son contenu le plus long (en-tête compris). La désignation est bornée
        (texte complet au survol) ; le reste défile horizontalement dans le tableau si la place manque."""
        t = self.tableau
        texte, entete = t.fontMetrics(), t.horizontalHeader().fontMetrics()
        marge = 36
        for c in (DOC, QTE, UNITAIRE, TOTAL, PAYE, ACHAT, RECEPTION, NOM):
            largeurs = [entete.horizontalAdvance(COLONNES[c])] + [
                texte.horizontalAdvance(t.item(r, c).text()) for r in range(t.rowCount()) if t.item(r, c)]
            largeur = max(largeurs) + marge
            if c == NOM:
                largeur = min(max(largeur, 200), 380)
            t.setColumnWidth(c, largeur)
        listes = [t.cellWidget(r, CATEGORIE) for r in range(t.rowCount()) if t.cellWidget(r, CATEGORIE)]
        plus_long = max((texte.horizontalAdvance(libelle) for _, libelle in self.categories), default=100)
        t.setColumnWidth(CATEGORIE, max([entete.horizontalAdvance(COLONNES[CATEGORIE]) + marge, plus_long + 48]
                                        + [l.sizeHint().width() + 8 for l in listes]))

    def _cellule_modifiee(self, item: QTableWidgetItem) -> None:
        if self._remplissage:
            return
        r, c = item.row(), item.column()
        if r >= len(self._lignes):
            return
        _, a = self._lignes[r]
        texte = item.text().strip()
        if c == NOM:
            a.nom = texte
            self._remplissage = True
            item.setToolTip(texte)
            self._remplissage = False
        elif c == QTE:
            quantite = max(1, int(lire_saisie(texte) or 1))
            unitaire = a.prix_unitaire
            a.quantite = quantite
            if unitaire is not None:
                a.prix = round(unitaire * quantite, 2)            # même prix unitaire, nouveau total
        elif c == UNITAIRE:
            unitaire = lire_saisie(texte)
            a.prix = None if unitaire is None else round(unitaire * a.quantite, 2)
        elif c == TOTAL:
            a.prix = lire_saisie(texte)
        elif c in (ACHAT, RECEPTION):
            jour = lire_date(texte) if texte else None
            if texte and jour is None:
                self.message.setText(tr("Date illisible : « {0} » (format JJ/MM/AAAA).", texte))
                return
            valeur = jour.isoformat() if jour else None
            if c == ACHAT:
                a.date_achat = valeur
            else:
                a.date_reception, a.reception_a_confirmer = valeur, False
        self._remplir_ligne(r, a)
        self._actualiser()

    def _prix_payes(self) -> list[float | None]:
        """Prix payé de chaque ligne du tableau : prix − sa part de remise (rabais) + sa part de port."""
        parts = {}
        for doc in self.documents:
            for a, part in zip(doc.articles, decoupage.repartir(doc.articles, doc.port, doc.remise)):
                parts[id(a)] = part
        return [None if a.prix is None else round(a.prix + parts.get(id(a), 0), 2) for _, a in self._lignes]

    def _remplir_ligne(self, r: int, a: Article) -> None:
        self._remplissage = True
        for c, valeur in ((QTE, str(a.quantite)), (UNITAIRE, _montant(a.prix_unitaire)), (TOTAL, _montant(a.prix)),
                          (ACHAT, date_fr(a.date_achat)), (RECEPTION, date_fr(a.date_reception))):
            self.tableau.item(r, c).setText(valeur)
        self._remplissage = False
        self._actualiser_payes()

    def _actualiser_payes(self) -> None:
        self._remplissage = True
        self._payes = self._prix_payes()
        for r, paye in enumerate(self._payes):
            if self.tableau.item(r, PAYE):
                self.tableau.item(r, PAYE).setText(_montant(paye))
        self._remplissage = False

    def _choisies(self) -> list[int]:
        return sorted({i.row() for i in self.tableau.selectedIndexes()})

    def _fusionner(self) -> None:
        lignes = self._choisies()
        if len(lignes) < 2:
            self.message.setText(tr("Choisissez au moins deux lignes (Ctrl + clic) pour les fusionner."))
            return
        docs = {self._lignes[r][0] for r in lignes}
        if len(docs) > 1:
            self.message.setText(tr("Ces lignes viennent de documents différents : on ne peut fusionner que des lignes "
                                 "d'un même document."))
            return
        i = docs.pop()
        articles = [self._lignes[r][1] for r in lignes]
        fusion = articles[0]
        for autre in articles[1:]:
            fusion = decoupage.fusionner(fusion, autre)
        doc = self.documents[i]
        position = next(n for n, x in enumerate(doc.articles) if x is articles[0])
        doc.articles = [a for a in doc.articles if all(a is not x for x in articles)]
        doc.articles.insert(position, fusion)
        self.message.setText("")
        self._remplir()

    def _separer(self) -> None:
        lignes = self._choisies()
        if len(lignes) != 1 or self._lignes[lignes[0]][1].quantite <= 1:
            self.message.setText(tr("Choisissez une ligne dont la quantité est supérieure à 1."))
            return
        i, a = self._lignes[lignes[0]]
        doc = self.documents[i]
        position = next(n for n, x in enumerate(doc.articles) if x is a)
        doc.articles[position:position + 1] = decoupage.separer(a)
        self.message.setText("")
        self._remplir()

    def _ajouter(self) -> None:
        lignes = self._choisies()
        i = self._lignes[lignes[0]][0] if lignes else next(
            (n for n, d in enumerate(self.documents) if d.nature != "avoir"), 0)
        modele = self.documents[i].articles[0] if self.documents[i].articles else Article("")
        self.documents[i].articles.append(Article("", 1, None, modele.date_achat, modele.date_reception,
                                                  modele.reception_a_confirmer))
        self._remplir()
        r = next(n for n, (d, a) in enumerate(self._lignes) if a is self.documents[i].articles[-1])
        self.tableau.setCurrentCell(r, NOM)
        self.tableau.editItem(self.tableau.item(r, NOM))

    def _retirer(self) -> None:
        lignes = self._choisies()
        if not lignes:
            self.message.setText(tr("Choisissez la ou les lignes à retirer."))
            return
        for r in lignes:
            i, a = self._lignes[r]
            self.documents[i].articles = [x for x in self.documents[i].articles if x is not a]
        self.message.setText("")
        self._remplir()

    # --- contrôles en direct --------------------------------------------------------------

    def _lire_montants_docs(self) -> None:
        for doc, port, remise, total in zip(self.documents, self.ports, self.remises, self.totaux):
            doc.port, doc.remise = port.valeur(), abs(remise.valeur() or 0) or None
            doc.extraction.total = total.valeur()
            # Un montant corrigé automatiquement que vous changez n'est plus « à confirmer » : c'est le vôtre.
            actuels = {"rabais": doc.remise, "port": doc.port, "total": doc.total}
            for champ in [c for c in doc.corrections if c in actuels]:
                if round(actuels[champ] or 0, 2) != round(doc.corrections[champ][1] or 0, 2):
                    del doc.corrections[champ]
        self._actualiser_payes()
        self._actualiser()

    def _actualiser(self) -> None:
        for i, (doc, verdict) in enumerate(zip(self.documents, self.verdicts)):
            if not self.cases[i].isChecked():
                texte, niveau = (tr("Ignoré : {0}.", self.doublons[i]) if self.doublons[i] else
                                 tr("Ignoré (non coché) : rien ne sera créé pour ce document.")), "gris"
            else:
                texte = doc.explication_total() + (tr(" (corrigé par l'IA)") if doc.origine == "IA" else "")
                niveau = "ok" if doc.coherent else "orange"
                if doc.corrections:
                    texte += tr(". {0} : vérifiez sur la capture, à droite.", doc.note_corrections())
                    niveau = "orange"
                elif not doc.coherent and doc.nature == "justificatif":
                    from ..factures.resume_commande import note_possibles
                    if doc.possibles:
                        texte += f". {note_possibles(doc.possibles)}"
                    texte += (tr(". Le compte ne tombe pas juste au centime : corrigez si besoin le port, le rabais, le "
                              "total ou le prix de l'article (double-clic dans le tableau), puis validez. Vous pouvez "
                              "aussi valider tel quel."))
                elif not doc.coherent:
                    niveau = "orange" if doc.ecart is not None and abs(doc.ecart) < 0.10 else "rouge"
                illisibles = sum(1 for a in doc.articles if a.illisible and not a.nom.strip())
                if illisibles:
                    texte += (tr(" {0} sur la capture : saisissez-le dans la case en orange.",
                                 pluriel(illisibles, 'nom d’article illisible', 'noms d’articles illisibles')))
                    niveau = "orange"
                suggerees = [a for a in doc.articles if a.categorie_suggeree == "IA"]
                if suggerees:
                    texte += tr(" Catégorie suggérée par l'IA locale (cadre orange) : à valider.")
                if self._relecture and not doc.coherent:
                    texte += f" {self._relecture}"
                if self.doublons[i]:
                    texte = tr("Doublon : {0}. Décochez-le pour ne rien créer en double. {1}", self.doublons[i],
                               texte)
                    niveau = "orange"
            verdict.setText(texte)
            definir_niveau(verdict, niveau)
        for i, note in self.notes_livraison.items():
            if self.documents[i].date_livraison is None:
                note.setText(tr("Date de livraison inconnue : en attendant, le délai de retour de 14 jours et la garantie "
                             "partent de la date de commande (« à confirmer »). Complétez-la dès réception."))
                definir_niveau(note, "orange")
            else:
                note.setText(tr("Les délais de retour et de garantie partent de cette date de livraison."))
                definir_niveau(note, "ok")
        a_corriger = [d for d, c in zip(self.documents, self.cases) if c.isChecked() and not d.coherent]
        self.b_ia.setVisible(False)          # simplification 2026-12 : bouton IA retiré de l'écran

    def _date_livraison(self, i: int) -> None:
        """Date de livraison saisie (ou effacée) : la réception de chaque article suit, délais recalculés."""
        from ..factures import resume_commande
        valeur = self.livraisons[i].valeur()
        self.documents[i].date_livraison = date.fromisoformat(valeur) if valeur else None
        resume_commande.dater(self.documents[i])
        self._remplir()

    def _documents_choisis(self) -> list[Document]:
        return [d for d, c in zip(self.documents, self.cases) if c.isChecked()]

    # --- relecture des montants d'un résumé de commande qui ne tombe pas juste ---------------

    def _a_relire(self) -> list[int]:
        return [i for i, d in enumerate(self.documents) if d.nature == "justificatif" and not d.coherent]

    def _relire_montants(self) -> None:
        """À l'ouverture, pour une capture (comme à son dépôt) : noms des articles et vendeur relus sans la photo
        ni le logo ; si le compte ne tombe pas juste, la zone des montants relue en plus grand, puis l'IA sur
        l'image ; enfin la catégorie suggérée par l'IA locale. Hors du fil principal ; rien n'est jamais décoché,
        tout reste modifiable."""
        if not self.ouvert():
            return
        if not any(d.nature == "justificatif" for d in self.documents) or self.lu.methode != "ocr":
            self._suggerer_categories()
            return
        from ..factures import lecture
        fichiers = [self.chemin] + self.pieces_jointes
        montants = bool(self._a_relire())
        self._relecture = tr("Relecture agrandie des montants en cours…") if montants else ""
        self._actualiser()
        self.ctx.en_fond(lambda: [lecture.relire_capture(f, montants=montants) for f in fichiers],
                         self._apres_relecture, lambda _erreur: self._apres_relecture([]))

    def _appliquer_relectures(self, relectures: list[tuple[dict, str]]) -> None:
        from ..factures import resume_commande
        for i in self._a_relire():
            if resume_commande.reconcilier(self.documents[i], relectures):
                doc = self.documents[i]
                self.ports[i].definir(doc.port)
                self.remises[i].definir(doc.remise)
                self.totaux[i].definir(doc.total)

    def _apres_relecture(self, relues: list) -> None:
        if not self.ouvert():
            return
        from ..factures import lecture, resume_commande
        zooms = [t for r in relues for t in r.montants]
        for doc in self.documents:
            if doc.nature == "justificatif":
                for relue in relues:
                    resume_commande.appliquer_relecture(doc, relue.articles)
                doc.relectures = zooms
        vendeur = next((d.extraction.magasin for d in self.documents if d.nature == "justificatif"), "")
        if vendeur and vendeur != self.magasin.currentText():
            self.magasin.setEditText(vendeur)                 # le nom exact écrit sur la capture
        self._appliquer_relectures([(resume_commande.montants(resume_commande.lire(t)), "zoom") for t in zooms])
        self._relecture = ""
        ia = self.ctx.ia
        if not self._a_relire() or ia is None or ia.en_cours() or not ia.fonction_active("factures")[0]:
            self._remplir()
            self._suggerer_categories()
            return
        from ..ia import resume_commande as ia_resume
        fichiers = [self.chemin] + self.pieces_jointes
        texte = lecture.SEPARATEUR_PAGES.join([self.lu.texte] + zooms)

        def travail(client, progression):
            images = [image for f in fichiers for image in lecture.images_pour_ia(f, pages=1)]
            return ia_resume.lire(client, images, texte, client.reglages.corrections)

        def fini(resultat) -> None:
            if self.ouvert():
                self._relecture = ""
                self._appliquer_relectures([(resume_commande.montants(resultat[0] if resultat else None), "ia")])
                self._remplir()
                self._suggerer_categories()

        self._relecture = tr("L'IA locale relit la capture…")
        self._remplir()
        if not ia.lancer("factures", travail, fini, lambda _texte, _indisponible: fini(None),
                         tr("L'IA locale relit les montants de la capture…")):
            fini(None)

    def _suggerer_categories(self) -> None:
        """Articles sans catégorie : l'IA locale en suggère une (vérifiée dans la liste), présélectionnée en orange.
        Rien n'est enregistré sans « Valider et enregistrer »."""
        ia = self.ctx.ia
        sans = [a for d in self.documents if d.nature != "avoir" for a in d.articles
                if a.categorie_id is None and a.nom.strip()]
        if not sans or ia is None or ia.en_cours() or not ia.fonction_active("fiches")[0]:
            return
        from ..ia import enrichissement
        categories = [(c["id"], c["nom"]) for c in self.db.tous("SELECT id, nom FROM categories ORDER BY ordre, nom")]
        noms = [a.nom for a in sans]

        def travail(client, progression):
            resultats = []
            for n, nom in enumerate(noms):
                progression(n, len(noms), tr("L'IA locale propose une catégorie pour « {0} »…", nom[:40]))
                proposees = enrichissement.proposer(client, 0, nom, categories, client.reglages.corrections)
                resultats.append(next((s for s in proposees if s.champ == "categorie_id"), None))
            return resultats

        def fini(resultats) -> None:
            if not self.ouvert():
                return
            for article, suggestion in zip(sans, resultats or []):
                if suggestion is not None and article.categorie_id is None:
                    article.categorie_id, article.categorie_suggeree = suggestion.valeur, "IA"
            self._remplir()

        ia.lancer("fiches", travail, fini, lambda _texte, _indisponible: None,
                  tr("L'IA locale suggère les catégories…"))

    # --- IA -------------------------------------------------------------------------------

    def _corriger_avec_ia(self) -> None:
        from ..ia import decoupage as ia_decoupage
        cibles = [i for i, (d, c) in enumerate(zip(self.documents, self.cases)) if c.isChecked() and not d.coherent]
        documents = [copy.deepcopy(self.documents[i]) for i in cibles]

        def travail(client, progression):
            resultats = []
            for n, doc in enumerate(documents):
                progression(n, len(documents), tr("L'IA relit {0}…", doc.libelle()))
                resultats.append(ia_decoupage.corriger(client, doc, client.reglages.corrections))
            return resultats

        def fini(resultats) -> None:
            if not self.ouvert():
                return
            notes = []
            for i, (corrige, explication) in zip(cibles, resultats):
                if corrige is not None:
                    self.documents[i] = corrige
                    self.ports[i].definir(corrige.port)
                    self.remises[i].definir(corrige.remise)
                    notes.append(f"{corrige.libelle()} : {explication}")
                else:
                    notes.append(tr("{0} : À VÉRIFIER — {1}", self.documents[i].libelle(), explication))
            self._remplir()
            message(" ; ".join(notes), "ok" if all(c is not None for c, _ in resultats) else "orange", duree=12000)

        self.ctx.ia.lancer("factures", travail, fini, lambda texte, _: message(texte, "orange"),
                           tr("L'IA locale relit les totaux…"))

    # --- validation -----------------------------------------------------------------------

    def _retour(self) -> None:
        self.retour_demande = True
        self.reject()

    def _valider(self) -> None:
        self.tableau.setCurrentItem(None)
        self._lire_montants_docs()
        documents = self._documents_choisis()
        avant = [(d, d.articles, d.corrections) for d in documents]
        try:
            self._valider_documents(documents)
        finally:
            if self.resultat is None:            # refusé ou impossible : le tableau garde toutes ses lignes
                for doc, articles, corrections in avant:
                    doc.articles, doc.corrections = articles, corrections

    def _valider_documents(self, documents: list[Document]) -> None:
        if not documents:
            self.message.setText(tr("Aucun document coché : rien à enregistrer (« Ignorer ce fichier » pour quitter)."))
            return
        if any(a.illisible and not a.nom.strip() for d in documents for a in d.articles):
            self.message.setText(tr("Un nom d'article est illisible sur la capture : saisissez-le dans la case en orange "
                                 "(double-clic), ou retirez la ligne."))
            return
        for doc in documents:
            doc.articles = [a for a in doc.articles if a.nom.strip()]
            doc.corrections = {}                 # vous avez vu les montants corrigés et validé : ils sont confirmés
        if not any(d.articles for d in documents if d.nature != "avoir"):     # factures et justificatifs d'achat
            self.message.setText(tr("Aucun article à enregistrer."))
            return
        incoherents = [d for d in documents if not d.coherent]
        if incoherents and not confirmer(
                self, tr("Total qui ne tombe pas juste"),
                tr("Pour ") + ", ".join(d.libelle() for d in incoherents) + tr(", les articles + port − remise ne font pas "
                "le total de la facture. Les montants enregistrés seront ceux du tableau. Enregistrer quand même ?"),
                tr("Enregistrer quand même")):
            return
        doublons = [self.doublons[i] for i, d in enumerate(self.documents)
                    if self.doublons[i] and any(d is x for x in documents)]
        if doublons and not confirmer(self, tr("Doublon"), tr("Déjà importé : ") + " ; ".join(doublons)
                                      + tr(". L'enregistrer quand même ?"), tr("Enregistrer quand même")):
            return
        commun = Commun(magasin=self.magasin.currentText().strip(), moyen_paiement=origine(self.paiement.currentText().strip()),
                        en_ligne=self.en_ligne.isChecked(), occasion=bool(self.occasion.valeur()),
                        numero_suivi=self.suivi.text().strip(), suivre_colis=self.suivre.isChecked())
        e = next((d.extraction for d in self.documents if d.extraction.magasin == commun.magasin), None)
        if e is not None:
            commun.adresse, commun.telephone, commun.email, commun.site = e.adresse, e.telephone, e.email, e.site
        if self.reanalyse:
            facture_id, achat_id = self.reanalyse
            ident = commandes.reanalyser(self.db, facture_id, achat_id, documents, commun)
            self.resultat = {"reanalyse": ident}
            self.ctx.modifie.emit()
            message(tr("Facture ré-analysée : {0}.", Analyse(documents).resume()), "ok",
                    [(defaire(), lambda: self._annuler_reanalyse(ident))], duree=12000)
        else:
            r = commandes.enregistrer_documents(self.db, self.chemin, documents, commun,
                                                pieces_jointes=self.pieces_jointes)
            self.resultat = r
            if self.ctx.traitement is not None:
                self.ctx.traitement.apres_creation(r.achat_ids, documents[0].extraction)
            self.ctx.modifie.emit()
            if r.colis_id:
                self.ctx.colis_ajoute.emit()
            texte = f"{pluriel(len(r.achat_ids), 'achat créé', 'achats créés')} ({Analyse(documents).resume()})"
            if r.avoirs_non_rattaches:
                texte += tr(" ; avoir non rattaché : {0}", ', '.join(r.avoirs_non_rattaches))
            message(texte + ".", "ok")
        self.accept()

    def _annuler_reanalyse(self, ident: int) -> None:
        fait = commandes.annuler_reanalyse(self.db, ident)
        self.ctx.modifie.emit()
        message(tr("Ré-analyse annulée : la facture et ses achats sont comme avant.") if fait else
                tr("Cette ré-analyse a déjà été annulée."), "ok" if fait else "orange")


def ouvrir_reanalyse(ctx, achat_id: int) -> bool:
    """« Ré-analyser cette facture » depuis la fiche d'un achat. Faux si l'achat n'a pas de facture lisible."""
    from ..factures import lecture
    from .. import chemins
    facture = next((f for f in achats.factures_liees(ctx.db, achat_id) if f["fichier"]), None)
    if facture is None:
        message(tr("Cet achat n'a pas de fichier de facture à ré-analyser."), "orange")
        return False
    chemin = chemins.absolu(facture["fichier"])
    if chemin is None or not chemin.is_file():
        message(tr("Le fichier de cette facture est introuvable."), "orange")
        return False
    texte = facture["texte"] or ""
    if decoupage.SEPARATEUR not in texte or not texte.strip():
        lu = lecture.lire_fichier(chemin)             # texte relu avec les pages (factures d'avant la 1.7)
    else:
        lu = Lecture(texte, "texte", texte.count(decoupage.SEPARATEUR) + 1)
    analyse = decoupage.decouper(lu.texte)
    if not analyse.documents or not analyse.nombre_articles:
        message(tr("Aucun article n'a pu être lu sur cette facture."), "orange")
        return False
    from .composants import executer
    page = PageDecoupage(None, ctx, chemin, lu, analyse, "", reanalyse=(facture["id"], achat_id))
    page.setWindowTitle(tr("Ré-analyser la facture : {0}", facture['nom_original'] or chemin.name))
    return executer(page)
