"""Panneaux communs : fiche d'un achat, « Si ça tombe en panne », vente, dossier SAV.

Tous s'affichent DANS la fenêtre principale (une feuille au milieu), jamais dans une fenêtre séparée.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon
from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QWidget

from .. import achats, chemins, regles, sav
from ..base import ETATS
from ..factures import enregistrement
from ..outils import date_fr, euro, pluriel
from .composants import (Champ, ChampChoix, ChampDate, ChampEntier, ChampMontant, Formulaire, Liste, Rendu, bouton,
                         carte_liste, colonne, confirmer, definir_niveau, etiquette, executer, informer, rangee,
                         zone_defilante)
from .controles import Bouton, Carte, Entree, Groupe, Interrupteur, MenuFlou, Onglets
from .envers import numero
from . import theme
from .etiquettes import Jauge, part_restante
from .fichiers import EXTENSIONS_FACTURES, EXTENSIONS_IMAGES, ZoneFichiers, pixmap, voir_fichier
from .hote import Panneau, message, supprimer_avec_annulation
from ..langues import donnee, majuscule, origine, tr

FILTRE_IMAGES = tr("Images (*.jpg *.jpeg *.png *.webp *.bmp)")
FILTRE_FACTURES = tr("Factures (*.pdf *.jpg *.jpeg *.png)")
FILTRE_PIECES = tr("Tous les fichiers (*.*)")


def ouvrir_fichier(relatif_ou_chemin, titre: str = "", retirer=None) -> bool:
    """« Ouvrir » : affiche le fichier dans la visionneuse intégrée de l'appli (pas dans un autre programme)."""
    return voir_fichier(relatif_ou_chemin, titre, retirer) is not None


def ouvrir_lien(adresse: str) -> None:
    if adresse:
        if "://" not in adresse:
            adresse = "https://" + adresse
        QDesktopServices.openUrl(QUrl(adresse))


def choix_categories(db, vide: str = tr("Aucune")) -> list[tuple]:
    return [(None, vide)] + [(c["id"], donnee(c["nom"])) for c in db.categories()]


def choix_magasins(db, vide: str = "") -> list[tuple]:
    return [(None, vide)] + [(m["id"], m["nom"]) for m in db.tous("SELECT id, nom FROM magasins ORDER BY nom")]


class DialogueAchat(Panneau):
    """Ajout ou modification d'un achat."""

    def __init__(self, parent: QWidget, ctx, achat_id: int | None = None, valeurs: dict | None = None):
        super().__init__(parent)
        self.ctx, self.db = ctx, ctx.db
        self.achat_id = achat_id
        self.achat = dict(self.db.lire("achats", achat_id)) if achat_id else {}
        self.achat.update(valeurs or {})
        self._photos_en_attente: list[Path] = []
        self._factures_en_attente: list[Path] = []     # fichiers de factures ajoutés avant l'enregistrement
        self._factures_a_lier: list[int] = []          # factures déjà enregistrées, à lier à l'enregistrement
        self.suite = None                              # à faire une fois la fiche fermée (duplication, suppression)
        self.setWindowTitle(self.achat.get("nom") or tr("Achat") if achat_id else tr("Nouvel achat"))
        self.setMinimumSize(680, 720)

        self.onglets = onglets = Onglets(espace=6)
        onglets.layout().setAlignment(onglets.segments, Qt.AlignmentFlag.AlignHCenter)
        onglets.addTab(self._defilant(self._onglet_fiche()), tr("Fiche"))
        onglets.addTab(self._defilant(self._onglet_garantie()), tr("Garantie et notes"))
        onglets.addTab(self._defilant(self._onglet_fichiers()), tr("Photos et factures"))

        self.message = etiquette("", niveau="rouge", retour_ligne=True)
        self.message.hide()
        self.b_enregistrer = bouton(tr("Enregistrer"), self._enregistrer, principal=True)
        bas = [self.message]
        from ..factures import automatique
        creation = automatique.creation_de_l_achat(self.db, achat_id) if achat_id else None
        if creation:
            bas.append(rangee(etiquette(tr("Créé automatiquement le {0} à partir de « {1} ».",
                                           date_fr(creation['date'][:10]), creation['fichier']), "petit", retour_ligne=True),
                              bouton(tr("Annuler la création automatique"), self._annuler_creation, danger=True, court=True)))
            bas[-1].setStretch(0, 1)
        if achat_id:
            bas.extend(self._ligne_commande())
            self.nom.textChanged.connect(lambda nom: self.setWindowTitle(nom.strip() or tr("Achat")))
        for i, element in enumerate(bas):
            ligne = colonne(element, espace=0)
            ligne.setContentsMargins(22, 0, 22, 0)
            bas[i] = ligne
        boutons = rangee(*(self._actions() if achat_id else []), None, bouton(tr("Annuler"), self.reject),
                         self.b_enregistrer)
        boutons.setContentsMargins(22, 2, 22, 0)
        self.setLayout(colonne(self._resume(), onglets, *bas, boutons, espace=10))
        self.layout().setContentsMargins(0, 0, 0, 18)
        self.layout().setStretch(1, 1)
        self._actualiser_infos()
        self._initiales = self._donnees()

    @staticmethod
    def _defilant(page: QWidget) -> QWidget:
        page.layout().setContentsMargins(22, 8, 22, 20)
        return zone_defilante(page)

    # --- haut de la fiche et actions ------------------------------------------------------

    def _resume(self) -> QWidget:
        """Le prix et la garantie, toujours visibles en haut de la fiche ; ils suivent la saisie."""
        self.resume_prix = etiquette("", "prixFiche")
        self.resume_garantie = etiquette("", "petit")
        self.jauge = Jauge()
        haut = QWidget()
        haut.setLayout(rangee(self.resume_prix, colonne(None, self.resume_garantie, self.jauge, None, espace=6),
                              espace=28))
        haut.layout().setStretch(1, 1)
        haut.layout().setContentsMargins(22, 0, 22, 4)
        if not self.achat_id:              # (montrer un élément pas encore placé ouvrirait une petite fenêtre)
            haut.hide()
        return haut

    def _actions(self):
        """Les actions de la page Achats, sur la fiche elle-même."""
        self.b_supprimer = bouton(tr("Supprimer"), self._supprimer, danger=True,
                                  aide=tr("Supprime l'achat ; « Annuler » reste possible quelques secondes"))
        self.b_dupliquer = bouton(tr("Dupliquer"), self._dupliquer, aide=tr("Crée une copie de l'achat, à modifier ensuite"))
        self.b_panne = bouton(tr("Si ça tombe en panne"), self._panne,
                              aide=tr("Facture, numéro de série, garantie restante et message SAV prêt à copier"))
        for b in (self.b_supprimer, self.b_dupliquer, self.b_panne):
            b.setProperty("fiche", True)
        return self.b_supprimer, self.b_dupliquer, self.b_panne

    def _panne(self) -> None:
        executer(DialoguePanne(self, self.ctx, self.achat_id))
        achat = self.db.lire("achats", self.achat_id)
        if achat is not None and achat["etat"] and self.etat.valeur() == self._initiales["etat"] != achat["etat"]:
            self.etat.definir(achat["etat"])                   # un dossier SAV vient d'être ouvert : « En panne »
            self._initiales["etat"] = achat["etat"]

    def change(self) -> bool:
        """Vrai si la fiche contient une saisie qui n'est pas encore enregistrée."""
        return self._donnees() != self._initiales

    def _dupliquer(self) -> None:
        if self.change() and not confirmer(
                self, tr("Saisie non enregistrée"), tr("La copie part de la fiche enregistrée : ce que vous venez de changer "
                "sera perdu. Pour le garder, annulez puis enregistrez d'abord."), tr("Dupliquer quand même")):
            return
        fenetre, ctx, ident = self.window(), self.ctx, self.achat_id
        self.suite = lambda: dupliquer_achat(fenetre, ctx, ident)
        self.reject()

    def _supprimer(self) -> None:
        ctx, ident = self.ctx, self.achat_id
        self.suite = lambda: supprimer_achat(ctx, ident)
        self.reject()

    # --- onglets --------------------------------------------------------------------------

    def _onglet_fiche(self) -> QWidget:
        a = self.achat
        self.nom = QLineEdit(a.get("nom") or "")
        self.categorie = ChampChoix(choix_categories(self.db), a.get("categorie_id"))
        self.marque = QLineEdit(a.get("marque") or "")
        self.modele = QLineEdit(a.get("modele") or "")
        self.numero_serie = numero(QLineEdit(a.get("numero_serie") or ""))
        self.prix = ChampMontant(a.get("prix_ttc"))
        self.tva = ChampMontant(a.get("tva"), indication=tr("facultatif"))
        self.date_achat = ChampDate(a.get("date_achat") or (None if self.achat_id else date.today()))
        self.date_reception = ChampDate(a.get("date_reception"))
        self.magasin = ChampChoix(choix_magasins(self.db), a.get("magasin_id"), modifiable=True)
        self.numero_commande = numero(QLineEdit(a.get("numero_commande") or ""))
        self.paiement = ChampChoix([("", "")] + [(m, donnee(m)) for m in achats.MOYENS_PAIEMENT],
                                   a.get("moyen_paiement") or "", modifiable=True)
        self.en_ligne = Interrupteur(tr("Achat en ligne ou à distance"), tr("Ouvre le droit de retour de 14 jours"))
        self.en_ligne.setChecked(bool(a.get("en_ligne")))
        self.occasion = ChampChoix([(0, tr("Neuf")), (1, tr("Occasion"))], 1 if a.get("occasion") else 0)
        self.etat = ChampChoix([(e, majuscule(donnee(e))) for e in ETATS], a.get("etat") or "en service")

        self.quantite = ChampEntier(a.get("quantite") or 1)
        self.quantite.setMaximumWidth(70)
        self.lot = ChampEntier(a.get("lot"), "—")              # pièces par lot, écrit dans la désignation
        self.lot.setMaximumWidth(70)
        self.lot.setToolTip(tr("Nombre de pièces dans un lot (« lot de 30 », « coffret de 30 ») : ce n'est pas la "
                            "quantité achetée"))
        self.numero_serie.setPlaceholderText(tr("à saisir plus tard (rarement écrit sur la facture)"))
        # Valeurs supposées (IA, réglage par défaut) : étiquette orange, corrigeable d'un clic.
        self._supposes = achats.supposes(a) if a else set()
        self._etiquettes_supposees: dict[str, Bouton] = {}
        widgets = {"nom": self.nom, "categorie_id": self.categorie, "marque": self.marque, "modele": self.modele,
                   "moyen_paiement": self.paiement, "quantite": self.quantite}
        for champ, widget in widgets.items():
            self._etiquettes_supposees[champ] = self._etiquette_suppose(champ)
            signal = widget.textEdited if isinstance(widget, QLineEdit) else (
                widget.currentIndexChanged if isinstance(widget, ChampChoix) else None)
            if signal is not None:
                signal.connect(lambda *_, c=champ: self._garder_suppose(c))      # corrigé à la main : plus supposé
        e = self._etiquettes_supposees

        objet = Groupe()
        objet.addRow(tr("Nom *"), rangee(self.nom, e["nom"]))
        objet.addRow(tr("Catégorie"), rangee(e["categorie_id"], self.categorie))
        objet.addRow(tr("Marque"), rangee(self.marque, e["marque"]))
        objet.addRow(tr("Modèle"), rangee(self.modele, e["modele"]))
        objet.addRow(tr("Numéro de série"), rangee(self.numero_serie, bouton(
            tr("Coller une liste…"), self._coller_numeros, aide=tr("Pour un lot : un numéro par ligne"), court=True)))
        objet.addRow(tr("Quantité achetée"), rangee(e["quantite"], self.quantite, etiquette(tr("pièces par lot"), "discret"),
                                                self.lot))
        grille = Groupe(tr("Prix et dates"))
        grille.addRow(tr("Prix TTC"), self.prix)
        grille.addRow(tr("Dont TVA"), self.tva)
        part = a.get("part_frais") or 0
        if part and a.get("prix_ttc") is not None:
            # Prix payé = prix écrit sur la facture − sa part de remise (rabais) + sa part de port.
            quoi = tr("remise ou rabais {0}", euro(-part)) if part < 0 else tr("port {0}", euro(part))
            grille.addRow("", etiquette(tr("Prix avant remise : {0} ; {1} : {2}",
                                           euro(round(a['prix_ttc'] - part, 2)), tr('déduit') if part < 0 else tr('ajouté'),
                                           quoi), "petit", retour_ligne=True))
        # Montant de la capture corrigé automatiquement (chiffre mal lu, port de quelques centimes) : en orange
        # jusqu'à « C'est bon » (ou une correction du prix à la main).
        self.montants_a_confirmer = a.get("montants_a_confirmer") or ""
        self.note_montants = etiquette(self.montants_a_confirmer, "petit", niveau="orange", retour_ligne=True)
        self.b_montants_ok = bouton(tr("C'est bon"), self._confirmer_montants, court=True,
                                    aide=tr("Les montants sont les bons : ils ne sont plus marqués « à confirmer »"))
        ligne_montants = QWidget()
        ligne_montants.setLayout(rangee(self.note_montants, self.b_montants_ok, marge=0))
        if not self.montants_a_confirmer:
            ligne_montants.hide()
        self.ligne_montants = ligne_montants
        grille.addRow("", ligne_montants)
        self.prix.textEdited.connect(lambda _: (self._confirmer_montants(), self._actualiser_infos()))
        grille.addRow(tr("Date d'achat"), self.date_achat)
        self.reception_a_confirmer = bool(a.get("reception_a_confirmer"))
        self.note_reception = etiquette(tr("à confirmer"), "petit", niveau="orange")
        self.b_confirmer_reception = bouton(tr("Confirmer"), self._confirmer_reception, court=True,
                                            aide=tr("La date est la bonne : elle n'est plus marquée « à confirmer »"))
        for w in (self.note_reception, self.b_confirmer_reception):
            if not self.reception_a_confirmer:
                w.hide()
        self.date_reception.changee.connect(self._confirmer_reception)       # une date saisie à la main est sûre
        grille.addRow(tr("Date de réception"), rangee(self.note_reception, self.b_confirmer_reception, self.date_reception))
        commande = Groupe(tr("Achat"))
        commande.addRow(tr("Magasin"), self.magasin)
        commande.addRow(tr("Numéro de commande"), self.numero_commande)
        commande.addRow(tr("Moyen de paiement"), rangee(e["moyen_paiement"], self.paiement))
        commande.addRow(tr("Neuf ou occasion"), self.occasion)
        commande.addRow(tr("État"), self.etat)
        commande.addRow("", self.en_ligne)
        for champ in (self.date_achat, self.date_reception):
            champ.changee.connect(self._actualiser_infos)
        self.en_ligne.toggled.connect(self._actualiser_infos)
        self.occasion.currentIndexChanged.connect(self._actualiser_infos)
        page = QWidget()
        page.setLayout(colonne(objet, grille, commande, None, espace=20))
        return page

    def _onglet_garantie(self) -> QWidget:
        a = self.achat
        self.garantie_mois = ChampEntier(a.get("garantie_commerciale_mois"))
        self.garantie_mois.setMaxLength(3)
        self.garantie_mois.textChanged.connect(self._actualiser_infos)
        self.lieu = QLineEdit(a.get("lieu_stockage") or "")
        self.lieu.setPlaceholderText(tr("Bureau, garage, carton n° 3..."))
        self.lien = QLineEdit(a.get("lien") or "")
        self.lien.setPlaceholderText(tr("Lien vers la page du produit ou le manuel"))
        self.notes = QPlainTextEdit(a.get("notes") or "")
        self.info_garantie = etiquette("", retour_ligne=True)
        self.info_retour = etiquette("", retour_ligne=True)

        for info in (self.info_garantie, self.info_retour):
            info.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        droits = Groupe()
        droits.addRow(tr("Garantie"), self.info_garantie)
        droits.addRow(tr("Retour"), self.info_retour)
        droits.addRow(tr("Garantie commerciale"), rangee(self.garantie_mois, etiquette(tr("mois"), "discret")),
                      aide=tr("En plus de la garantie légale"))
        autres = Groupe(tr("Rangement et notes"))
        autres.addRow(tr("Lieu de stockage"), self.lieu)
        autres.addRow(tr("Lien ou manuel"), rangee(self.lien, bouton(
            tr("Ouvrir"), lambda: ouvrir_lien(self.lien.text().strip()), court=True)))
        self.notes.setFixedHeight(150)
        autres.addRow(tr("Notes"), self.notes)
        page = QWidget()
        page.setLayout(colonne(droits, autres, None, espace=20))
        return page

    def _onglet_fichiers(self) -> QWidget:
        self.liste_photos = QListWidget()
        self.liste_photos.setViewMode(QListWidget.ViewMode.IconMode)
        self.liste_photos.setIconSize(QSize(110, 110))
        self.liste_photos.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.liste_photos.setMovement(QListWidget.Movement.Static)
        self.liste_photos.setSpacing(6)
        self.liste_photos.setFixedHeight(170)
        self.liste_photos.itemDoubleClicked.connect(lambda item: self._ouvrir_photo())
        self.depot_photos = ZoneFichiers(tr("Photos : JPG ou PNG, plusieurs à la fois"), EXTENSIONS_IMAGES,
                                         tr("Ajouter des photos…"), tr("Ajouter des photos"))
        self.depot_photos.fichiers.connect(self._ajouter_photos)
        self.factures = Liste([tr("Facture"), tr("Date"), tr("Montant")], lambda ident: [
            Entree(tr("Ouvrir"), lambda: self._ouvrir_facture(ident)), Entree(tr("Délier"), lambda: self._delier_facture(ident))])
        self.factures.active.connect(self._ouvrir_facture)
        self.carte_factures = carte_liste(self.factures)
        self.depot_factures = ZoneFichiers(tr("Factures : PDF, JPG ou PNG, plusieurs à la fois"), EXTENSIONS_FACTURES,
                                           tr("Ajouter une facture…"), tr("Ajouter des factures"))
        self.depot_factures.fichiers.connect(self._ajouter_factures)
        page = QWidget()
        self.b_ouvrir_photo = bouton(tr("Ouvrir"), self._ouvrir_photo, aide=tr("Afficher la photo choisie dans l'appli"), court=True)
        self.b_retirer_photo = bouton(tr("Retirer"), self._retirer_photo, danger=True, court=True)
        titre_photos = rangee(etiquette(tr("Photos"), "sousTitre"), None, self.b_ouvrir_photo, self.b_retirer_photo)
        titre_factures = rangee(etiquette(tr("Factures"), "sousTitre"), None,
                                bouton(tr("Lier une facture déjà enregistrée…"), self._lier_facture, court=True))
        for titre in (titre_photos, titre_factures):
            titre.setContentsMargins(16, 0, 0, 0)
        note = etiquette(tr("Pour lire une facture automatiquement (magasin, articles, total), déposez-la plutôt dans la "
                         "page Factures."), "aide", retour_ligne=True)
        note.setContentsMargins(16, 0, 16, 0)
        page.setLayout(colonne(titre_photos, self.liste_photos, self.depot_photos, 12, titre_factures,
                               self.carte_factures, self.depot_factures, note, None, espace=8))
        self.depot_photos.ecouter_coller(page)            # Ctrl+V : une image collée devient une photo
        self._charger_fichiers()
        return page

    # --- valeurs supposées ---------------------------------------------------------------

    def _etiquette_suppose(self, champ: str) -> Bouton:
        """Petite étiquette orange « supposé » : un clic propose « C'est bon » ou « Effacer »."""
        b = Bouton(tr("supposé"))
        b.setObjectName("suppose")
        b.setToolTip(tr("Valeur devinée (IA ou réglage par défaut), pas lue sur la facture. Cliquez pour la garder ou "
                     "l'effacer."))
        b.setFont(theme.police(12.5))
        b.entrees = [Entree(tr("C'est bon, je garde"), lambda: self._garder_suppose(champ)),
                     Entree(tr("Revenir au titre de la facture"), self._nom_d_origine) if champ == "nom" else
                     Entree(tr("Effacer cette valeur"), lambda: self._effacer_suppose(champ))]
        b.clicked.connect(lambda _=False: MenuFlou.montrer(b, b.entrees))
        if champ not in self._supposes:
            b.hide()
        return b

    def _garder_suppose(self, champ: str) -> None:
        self._supposes.discard(champ)
        if champ in self._etiquettes_supposees:
            self._etiquettes_supposees[champ].hide()

    def _effacer_suppose(self, champ: str) -> None:
        {"categorie_id": lambda: self.categorie.definir(None), "marque": self.marque.clear,
         "modele": self.modele.clear, "moyen_paiement": lambda: self.paiement.setEditText(""),
         "quantite": lambda: self.quantite.definir(1)}[champ]()
        self._garder_suppose(champ)

    def _nom_d_origine(self) -> None:
        if self.achat.get("titre_facture"):
            self.nom.setText(self.achat["titre_facture"])
        self._garder_suppose("nom")

    def _marquer_suppose(self, champ: str) -> None:
        self._supposes.add(champ)
        if champ in self._etiquettes_supposees:
            self._etiquettes_supposees[champ].show()

    def _coller_numeros(self) -> None:
        """Lot : coller une liste de numéros de série (un par ligne)."""
        reponse = Formulaire.demander(self, tr("Numéros de série du lot"), [
            Champ("numeros", tr("Numéros"), "long", aide=tr("Un numéro par ligne"))],
            {"numeros": "\n".join(n.strip() for n in self.numero_serie.text().split(",") if n.strip())},
            texte_bouton=tr("Utiliser ces numéros"), largeur=460,
            introduction=tr("Collez la liste des numéros de série (un par ligne). Ils sont gardés ensemble sur la fiche."))
        if reponse is not None:
            numeros = [n.strip() for n in reponse["numeros"].replace(";", "\n").splitlines() if n.strip()]
            self.numero_serie.setText(", ".join(numeros))
            if len(numeros) > (self.quantite.valeur() or 1):
                self.quantite.definir(len(numeros))

    # --- commande et ré-analyse (version 1.7) ---------------------------------------------

    def _ligne_commande(self) -> list:
        """Commande dont l'achat fait partie, « Ré-analyser cette facture » et l'annulation d'une ré-analyse."""
        from ..factures import commandes
        elements = []
        groupe = commandes.de_l_achat(self.db, self.achat_id)
        if groupe:
            c = groupe["commande"]
            autres = [a for a in groupe["articles"] if a["id"] != self.achat_id]
            texte = (tr("Commande {0} ({1}) : {2}, total {3}", c['numero'] or tr('sans numéro'),
                        c['magasin'] or tr('magasin inconnu'), pluriel(len(groupe['articles']), 'article'),
                        euro(groupe['total'])))
            if autres:
                texte += tr(", avec ") + ", ".join(
                    f"{a['nom']}" + (tr(" (reçu le {0})", date_fr(a['date_reception'])) if a["date_reception"] else "")
                    for a in autres[:4]) + ("…" if len(autres) > 4 else "")
            # (bouton « Voir les commandes » retiré avec l'onglet Commandes : simplification 2026-12)
            elements.append(etiquette(texte + ".", "petit", retour_ligne=True))
        actions = []
        if any(f["fichier"] for f in achats.factures_liees(self.db, self.achat_id)):
            actions.append(bouton(tr("Ré-analyser cette facture"), self._reanalyser,
                                  aide=tr("Relire la facture et la redécouper (plusieurs articles ou plusieurs factures) ; "
                                       "annulable ensuite")))
        reanalyse = commandes.reanalyse_active(self.db, self.achat_id)
        if reanalyse:
            actions.append(bouton(tr("Annuler la ré-analyse"), lambda: self._annuler_reanalyse(reanalyse["id"]),
                                  danger=True, aide=tr("Remettre la facture et ses achats comme avant le {0}",
                                                       date_fr(reanalyse['date'][:10]))))
        if actions:
            for b in actions:
                b.setProperty("court", True)
            elements.append(rangee(*actions, None))
        return elements

    def _reanalyser(self) -> None:
        from .decoupage import ouvrir_reanalyse
        achat_id = self.achat_id
        self.reject()                                  # la fiche se ferme : ses données vont changer
        ouvrir_reanalyse(self.ctx, achat_id)

    def _annuler_reanalyse(self, ident: int) -> None:
        from ..factures import commandes
        if confirmer(self, tr("Annuler la ré-analyse"), tr("Remettre la facture et ses achats exactement comme avant la "
                                                    "ré-analyse ?"), tr("Annuler la ré-analyse")):
            fait = commandes.annuler_reanalyse(self.db, ident)
            self.ctx.modifie.emit()
            message(tr("Ré-analyse annulée : tout est comme avant.") if fait else tr("Déjà annulée."), "ok" if fait else "orange")
            self.reject()

    def _confirmer_montants(self) -> None:
        self.montants_a_confirmer = ""
        self.ligne_montants.hide()

    def _confirmer_reception(self) -> None:
        self.reception_a_confirmer = False
        for w in (self.note_reception, self.b_confirmer_reception):
            w.hide()

    def _annuler_creation(self) -> None:
        from ..factures import automatique
        creation = automatique.creation_de_l_achat(self.db, self.achat_id) if self.achat_id else None
        if creation and confirmer(self, tr("Annuler la création automatique"),
                                  tr("Supprimer ce que l'appli a créé à partir de « {0} » ({1}) : achats, "
                                     "facture et colis ?", creation['fichier'], creation['resume']), tr("Annuler la création")):
            automatique.annuler(self.db, creation["id"])
            self.ctx.modifie.emit()
            message(tr("Création automatique annulée."), "ok")
            self.reject()

    # --- informations en direct -----------------------------------------------------------

    def _actualiser_infos(self) -> None:
        garantie = regles.info_garantie(self.date_achat.valeur(), self.date_reception.valeur(),
                                        bool(self.occasion.valeur()), self.garantie_mois.valeur())
        self.info_garantie.setText(garantie.texte)
        definir_niveau(self.info_garantie, garantie.niveau)
        self.resume_garantie.setText(garantie.texte)
        definir_niveau(self.resume_garantie, garantie.niveau if garantie.niveau == "orange" else "")
        self.jauge.definir(part_restante(garantie), garantie.niveau)
        prix = self.prix.valeur()
        self.resume_prix.setText(euro(prix) if prix is not None else tr("prix inconnu"))
        retour = regles.info_retour(self.en_ligne.isChecked(), self.date_reception.valeur())
        self.info_retour.setText(retour.texte)
        definir_niveau(self.info_retour, {"depasse": "gris"}.get(retour.niveau, retour.niveau))

    # --- photos et factures ---------------------------------------------------------------

    def _charger_fichiers(self) -> None:
        self.liste_photos.clear()
        lignes, rendus = [], {}
        if self.achat_id:
            for photo in achats.photos(self.db, self.achat_id):
                self._ajouter_vignette(chemins.absolu(photo["fichier"]), photo["id"])
            lignes = [(f["id"], [(tr("Justificatif d'achat (pas une facture TVA)") if f["nature"] == "justificatif" else
                                  f"{f['magasin'] or tr('Facture')} {f['numero_facture'] or ''}".strip())
                                 + (f" ({f['nom_original']})" if f["nom_original"] else ""),
                                 date_fr(f["date_facture"]), euro(f["total_ttc"]) if f["total_ttc"] is not None else ""])
                      for f in achats.factures_liees(self.db, self.achat_id)]
        for chemin in self._photos_en_attente:
            self._ajouter_vignette(chemin, None)
        # Factures ajoutées à un achat pas encore enregistré : identifiant négatif = position dans l'attente.
        lignes += [(-n - 1, [tr("{0} (ajoutée à l'enregistrement)", chemin.name), "", ""])
                   for n, chemin in enumerate(self._factures_en_attente)]
        for ident, (nom, jour, montant) in lignes:
            rendus[ident] = Rendu("factures", nom, jour, montant)
        self.factures.remplir(lignes, rendus)
        self.carte_factures.setVisible(bool(lignes))
        for w in (self.liste_photos, self.b_ouvrir_photo, self.b_retirer_photo):
            w.setVisible(self.liste_photos.count() > 0)

    def _ajouter_vignette(self, chemin: Path | None, photo_id: int | None) -> None:
        if chemin is None:
            return
        image = pixmap(chemin)                       # déchiffrée en mémoire si besoin
        item = QListWidgetItem(chemin.name[:18])
        if not image.isNull():
            item.setIcon(QIcon(image.scaled(220, 220, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation)))
        item.setData(Qt.ItemDataRole.UserRole, photo_id)
        item.setData(Qt.ItemDataRole.UserRole + 1, str(chemin))
        item.setToolTip(tr("{0} (double-cliquez pour l'ouvrir)", chemin.name))
        self.liste_photos.addItem(item)

    def _ajouter_photos(self, fichiers: list[Path]) -> None:
        with self.db.ensemble():
            for fichier in fichiers:
                if self.achat_id:
                    achats.ajouter_photo(self.db, self.achat_id, Path(fichier))
                else:
                    self._photos_en_attente.append(Path(fichier))   # copiées à l'enregistrement
        self._charger_fichiers()
        message(f"{pluriel(len(fichiers), 'photo ajoutée', 'photos ajoutées')}"
                + ("" if self.achat_id else tr(" : copie dans l'appli à l'enregistrement de l'achat")) + ".", "ok")

    def _ajouter_factures(self, fichiers: list[Path]) -> None:
        with self.db.ensemble():
            for fichier in fichiers:
                if self.achat_id:
                    enregistrement.joindre_fichier(self.db, self.achat_id, Path(fichier))
                else:
                    self._factures_en_attente.append(Path(fichier))
        self._charger_fichiers()
        message(f"{pluriel(len(fichiers), 'facture ajoutée', 'factures ajoutées')}"
                + ("" if self.achat_id else tr(" : copie dans l'appli à l'enregistrement de l'achat")) + ".", "ok")
        if self.achat_id:
            self.ctx.modifie.emit()

    def _ouvrir_photo(self) -> None:
        item = self.liste_photos.currentItem() or (self.liste_photos.item(0) if self.liste_photos.count() == 1 else None)
        if item is None:
            message(tr("Choisissez d'abord une photo dans la liste.") if self.liste_photos.count()
                    else tr("Aucune photo : ajoutez-en avec la zone ci-dessus."), "orange")
            return
        photo_id = item.data(Qt.ItemDataRole.UserRole)
        retirer = (lambda: self._retirer_photo(photo_id, item.data(Qt.ItemDataRole.UserRole + 1)))
        ouvrir_fichier(item.data(Qt.ItemDataRole.UserRole + 1), retirer=retirer)

    def _retirer_photo(self, photo_id=None, chemin: str | None = None) -> None:
        if chemin is None:
            item = self.liste_photos.currentItem()
            if item is None:
                return
            photo_id, chemin = item.data(Qt.ItemDataRole.UserRole), item.data(Qt.ItemDataRole.UserRole + 1)
        if photo_id is None:
            self._photos_en_attente = [p for p in self._photos_en_attente if str(p) != chemin]
            self._charger_fichiers()
        else:
            supprimer_avec_annulation(self.db, tr("Photo retirée."), lambda: achats.supprimer_photo(self.db, photo_id),
                                      self._charger_fichiers)

    def _ouvrir_facture(self, facture_id) -> None:
        if facture_id is None and self.factures.rowCount() == 1:
            facture_id = self.factures.item(0, 0).data(Qt.ItemDataRole.UserRole)
        if facture_id is None:
            message(tr("Choisissez d'abord une facture dans la liste.") if self.factures.rowCount()
                    else tr("Aucune facture : ajoutez-en avec la zone ci-dessus."), "orange")
            return
        if facture_id < 0:
            ouvrir_fichier(self._factures_en_attente[-facture_id - 1])
            return
        facture = self.db.lire("factures", facture_id)
        if facture and facture["fichier"]:
            ouvrir_fichier(facture["fichier"], retirer=lambda: self._delier_facture(facture_id))
        else:
            message(tr("Cette facture n'a pas de fichier enregistré."), "orange")

    def _lier_facture(self) -> None:
        lignes = self.db.tous(
            "SELECT f.id, f.date_facture, f.numero_facture, f.total_ttc, m.nom AS magasin FROM factures f "
            "LEFT JOIN magasins m ON m.id = f.magasin_id WHERE f.id NOT IN "
            "(SELECT facture_id FROM achat_factures WHERE achat_id = ?) ORDER BY f.date_facture DESC",
            (self.achat_id or -1,))
        if not lignes:
            informer(self, tr("Lier une facture"), tr("Aucune autre facture enregistrée : ajoutez un fichier avec la zone "
                                               "« Factures »."))
            return
        choix = [(l["id"], f"{date_fr(l['date_facture'])}, {l['magasin'] or '?'}, {l['numero_facture'] or tr('sans numéro')}"
                           f", {euro(l['total_ttc'])}") for l in lignes]
        reponse = Formulaire.demander(self, tr("Lier une facture"), [Champ("facture", tr("Facture"), "choix", choix)],
                                      texte_bouton=tr("Lier"), largeur=560)
        if not reponse:
            return
        if self.achat_id:
            self.db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)",
                             (self.achat_id, reponse["facture"]))
        else:
            self._factures_a_lier.append(reponse["facture"])
            message(tr("La facture sera liée à l'enregistrement de l'achat."), "ok")
        self._charger_fichiers()

    def _delier_facture(self, facture_id=None) -> None:
        facture_id = facture_id if facture_id is not None else self.factures.ident()
        if facture_id is None:
            return
        if facture_id < 0:
            del self._factures_en_attente[-facture_id - 1]
        elif self.achat_id:
            self.db.executer("DELETE FROM achat_factures WHERE achat_id = ? AND facture_id = ?",
                             (self.achat_id, facture_id))
            message(tr("Facture déliée (elle reste dans la page Factures)."), "ok")
        self._charger_fichiers()

    # --- enregistrement -------------------------------------------------------------------

    def _donnees(self) -> dict:
        """Ce que contient la fiche, tel qu'il serait enregistré (le magasin peut être un nom tapé à la main)."""
        return {
            "nom": self.nom.text().strip(), "categorie_id": self.categorie.valeur(),
            "marque": self.marque.text().strip(), "modele": self.modele.text().strip(), "numero_serie": self.numero_serie.text().strip(),
            "date_achat": self.date_achat.valeur(), "date_reception": self.date_reception.valeur(),
            "prix_ttc": self.prix.valeur(), "tva": self.tva.valeur(), "magasin_id": self.magasin.valeur(),
            "numero_commande": self.numero_commande.text().strip(),
            "moyen_paiement": origine(self.paiement.currentText().strip()),
            "en_ligne": self.en_ligne.isChecked(), "occasion": bool(self.occasion.valeur()),
            "garantie_commerciale_mois": self.garantie_mois.valeur(), "lieu_stockage": self.lieu.text().strip(),
            "etat": self.etat.valeur(), "notes": self.notes.toPlainText().strip(), "lien": self.lien.text().strip(),
            "reception_a_confirmer": 1 if self.reception_a_confirmer and self.date_reception.valeur() else 0,
            "quantite": max(1, self.quantite.valeur() or 1), "lot": self.lot.valeur(),
            "champs_supposes": ",".join(sorted(self._supposes)),
            "montants_a_confirmer": self.montants_a_confirmer or None,
        }

    def _enregistrer(self) -> None:
        nom = self.nom.text().strip()
        if not nom:
            self.message.setText(tr("Le nom est obligatoire."))
            definir_niveau(self.message, "rouge")
            self.message.show()
            return
        donnees = self._donnees()
        if isinstance(donnees["magasin_id"], str):        # nom tapé à la main : magasin créé si besoin
            donnees["magasin_id"] = self.db.id_magasin(donnees["magasin_id"])
        # Prêt, prix réel de revente, état de l'objet et projets ne sont plus dans la fiche : ils ne sont pas
        # envoyés ici, donc les valeurs déjà enregistrées restent telles quelles dans la base.
        if self.achat_id and self.db.lire("achats", self.achat_id) is None:
            self.achat_id = None                 # supprimé entre-temps depuis la liste : la saisie recrée l'achat
        elif self.achat_id:                      # seulement ce qui a été changé ici : l'état mis par un dossier SAV ou
            donnees = {c: v for c, v in donnees.items() if v != self._initiales[c]}     # la marque trouvée par l'IA restent
        with self.db.ensemble():                 # un fichier illisible : rien n'est enregistré, la fiche reste ouverte
            achat_id = achats.enregistrer(self.db, donnees, self.achat_id)
            for chemin in self._photos_en_attente:
                achats.ajouter_photo(self.db, achat_id, chemin)
            for chemin in self._factures_en_attente:       # copiées dans le dossier de l'appli et liées
                enregistrement.joindre_fichier(self.db, achat_id, chemin)
            for facture_id in self._factures_a_lier:
                self.db.executer("INSERT OR IGNORE INTO achat_factures (achat_id, facture_id) VALUES (?, ?)",
                                 (achat_id, facture_id))
        self.achat_id = achat_id
        self._photos_en_attente, self._factures_en_attente, self._factures_a_lier = [], [], []
        self.ctx.modifie.emit()
        message(tr("Achat « {0} » enregistré.", nom), "ok")
        self.accept()


def modifier_achat(parent: QWidget, ctx, achat_id: int | None = None, valeurs: dict | None = None) -> int | None:
    """Ouvre la fiche d'un achat. Renvoie son identifiant s'il a été enregistré."""
    dialogue = DialogueAchat(parent, ctx, achat_id, valeurs)
    faite = []

    def suite() -> None:
        """« Dupliquer » ou « Supprimer » depuis la fiche, une seule fois."""
        if dialogue.suite is not None and not faite:
            faite.append(True)
            dialogue.suite()
    # Si une autre fiche attend sur une autre page, `executer` ne rend la main qu'après elle : d'où ce second chemin.
    dialogue.finished.connect(lambda _: QTimer.singleShot(0, suite))
    if executer(dialogue):
        return dialogue.achat_id
    suite()
    return None


def dupliquer_achat(parent: QWidget, ctx, achat_id: int) -> int:
    """Crée une copie de l'achat, puis ouvre sa fiche. Renvoie l'identifiant de la copie."""
    copie = achats.dupliquer(ctx.db, achat_id)
    ctx.modifie.emit()
    modifier_achat(parent, ctx, copie)
    return copie


def supprimer_achat(ctx, achat_id: int) -> None:
    """Supprime un achat, avec « Annuler » pendant quelques secondes."""
    achat = ctx.db.lire("achats", achat_id)
    if achat is None:
        return
    supprimer_avec_annulation(ctx.db, tr("« {0} » supprimé (les factures liées restent dans la page Factures).",
                                         achat['nom']), lambda: achats.supprimer(ctx.db, achat_id), ctx.modifie.emit)


class DialoguePanne(Panneau):
    """« Si ça tombe en panne » : tout ce qu'il faut pour contacter le SAV."""

    def __init__(self, parent: QWidget, ctx, achat_id: int):
        super().__init__(parent)
        self.ctx, self.db, self.achat_id = ctx, ctx.db, achat_id
        fiche = sav.fiche_panne(self.db, achat_id)
        achat, garantie, magasin = fiche["achat"], fiche["garantie"], fiche["magasin"]
        self.setWindowTitle(tr("Si ça tombe en panne"))
        self.setMinimumWidth(620)

        grille = Groupe()
        a_droite = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter

        def ligne(nom: str, valeur) -> None:
            valeur.setAlignment(a_droite)
            grille.addRow(nom, valeur)
        ligne(tr("Garantie"), etiquette(garantie.texte, niveau=garantie.niveau, retour_ligne=True))
        if garantie.fin_legale:
            detail = tr("légale jusqu'au {0}", date_fr(garantie.fin_legale))
            if garantie.fin_commerciale:
                detail += tr(", commerciale jusqu'au {0}", date_fr(garantie.fin_commerciale))
            ligne(tr("Détail"), etiquette(detail, "discret", retour_ligne=True))
        ligne(tr("Date d'achat"), etiquette(date_fr(achat["date_achat"]) + (tr(" (reçu le {0})",
                                                                           date_fr(achat['date_reception']))
                                                                        if achat["date_reception"] else "")))
        ligne(tr("Numéro de série"), self._copiable(achat["numero_serie"] or tr("non renseigné")))
        if achat["numero_commande"]:
            ligne(tr("Numéro de commande"), self._copiable(achat["numero_commande"]))
        if magasin:
            contact = [magasin["nom"]] + [magasin[c] for c in ("telephone", "email", "site", "adresse", "sav")
                                           if magasin[c]]
            ligne(tr("Magasin"), self._copiable("\n".join(contact)))
        else:
            ligne(tr("Magasin"), etiquette(tr("non renseigné"), "discret"))
        factures = fiche["factures"]
        if factures:
            for f in factures:
                grille.addRow(tr("Facture {0}", f['numero_facture'] or '').strip(), bouton(
                    tr("Ouvrir la facture"), lambda chemin=f["fichier"]: ouvrir_fichier(chemin or ""),
                    aide=tr("Afficher la facture dans l'appli"), court=True))
        else:
            ligne(tr("Facture"), etiquette(tr("aucune facture liée à cet achat"), "discret"))

        # La panne et le nom : écrits ici, ils complètent le message et le dossier PDF.
        self.panne, self.mon_nom = QLineEdit(), QLineEdit(self.db.param("mon_nom"))
        self.panne.setPlaceholderText(tr("Par exemple : ne s'allume plus depuis lundi"))
        self.mon_nom.setPlaceholderText(tr("facultatif"))
        self.panne.textEdited.connect(self._decrire)
        saisie = Groupe()
        saisie.addRow(tr("Que se passe-t-il ?"), self.panne)
        saisie.addRow(tr("Votre nom"), self.mon_nom)
        self._ligne_panne = sav.panne_a_decrire()

        self.message = QPlainTextEdit(fiche["message"])
        self.message.setMinimumHeight(170)
        self.message.setObjectName("nu")
        self.confirmation = etiquette("", niveau="ok")         # sans nom : sinon la couleur du niveau est ignorée
        carte = Carte(tr("Message pour le SAV, prêt à copier"), 12)
        carte.ajouter(self.message)
        note = etiquette(tr("Rappels indicatifs, pas des conseils juridiques."), "aide")
        note.setContentsMargins(16, 0, 16, 0)
        contenu = QWidget()
        contenu.setLayout(colonne(etiquette(achat["nom"], "titre2", retour_ligne=True), saisie, grille, carte, note,
                                  None,
                                  espace=16))
        contenu.layout().setContentsMargins(22, 0, 22, 14)
        self.b_pdf = bouton(tr("Créer le dossier PDF…"), self._creer_pdf, principal=True,
                            aide=tr("Le message, la photo et la facture dans un seul fichier, à envoyer au magasin"))
        boutons = rangee(bouton(tr("Ouvrir un dossier SAV"), self._ouvrir_dossier), None,
                         bouton(tr("Copier le message"), self._copier), self.b_pdf)
        boutons.setContentsMargins(22, 0, 22, 18)
        self.confirmation.setContentsMargins(22, 0, 22, 0)
        self.confirmation.setAlignment(a_droite)
        self.confirmation.hide()
        self.setLayout(colonne(zone_defilante(contenu), self.confirmation, boutons, espace=10))
        self.layout().setStretch(0, 1)

    @staticmethod
    def _copiable(texte: str):
        label = etiquette(texte, retour_ligne=True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return label

    def _dire(self, texte: str, niveau: str = "ok") -> None:
        self.confirmation.setText(texte)
        definir_niveau(self.confirmation, niveau)
        self.confirmation.show()
        self.ajuster()

    def _decrire(self, texte: str) -> None:
        """Ce qui est écrit en haut prend sa place dans le message, sans toucher au reste (il a pu être modifié)."""
        lignes = self.message.toPlainText().split("\n")
        debut = lignes.index(sav.avant_la_panne()) + 1 if sav.avant_la_panne() in lignes else 0
        if self._ligne_panne not in lignes[debut:]:
            return                                             # ligne réécrite à la main dans le message : on la garde
        nouvelle = texte.strip() or sav.panne_a_decrire()
        lignes[lignes.index(self._ligne_panne, debut)] = nouvelle
        self._ligne_panne = nouvelle
        self.message.setPlainText("\n".join(lignes))

    def _copier(self) -> None:
        QGuiApplication.clipboard().setText(self.message.toPlainText())
        self._dire(tr("Message copié."))

    def _creer_pdf(self) -> None:
        from .. import dossiers_pdf
        from .dossiers import creer, demander_emplacement
        if sav.panne_a_decrire() in self.message.toPlainText():
            self._dire(tr("Dites d'abord ce qui se passe."), "orange")
            self.panne.setFocus()
            return
        nom_objet = self.db.valeur("SELECT nom FROM achats WHERE id = ?", (self.achat_id,), "")
        chemin = demander_emplacement(tr("Dossier de panne"), f"{tr('panne')}_{nom_objet[:60]}.pdf")
        if chemin is None or not self.db.ouverte:
            return
        nom = self.mon_nom.text().strip()
        if nom != self.db.param("mon_nom"):
            self.db.definir_param("mon_nom", nom)
        contenu = dossiers_pdf.preparer_panne(self.db, self.achat_id, self.message.toPlainText(), nom)
        self.b_pdf.setEnabled(False)
        self._dire(tr("Création du PDF…"), "gris")
        creer(self.ctx, tr("Dossier de panne"), lambda: dossiers_pdf.panne(contenu), chemin, quand_fini=self._pdf_cree)

    def _pdf_cree(self, reussi: bool) -> None:
        self.b_pdf.setEnabled(True)
        self.confirmation.hide()

    def _ouvrir_dossier(self) -> None:
        if modifier_dossier_sav(self, self.ctx, achat_id=self.achat_id):
            self.accept()


class DialogueSAV(Panneau):
    """Dossier SAV : informations, statut, historique et pièces jointes."""

    def __init__(self, parent: QWidget, ctx, dossier_id: int | None = None, achat_id: int | None = None):
        super().__init__(parent)
        self.ctx, self.db, self.dossier_id = ctx, ctx.db, dossier_id
        dossier = dict(self.db.lire("sav_dossiers", dossier_id)) if dossier_id else {}
        self.setWindowTitle(tr("Dossier SAV") if dossier_id else tr("Nouveau dossier SAV"))
        self.setMinimumWidth(620)

        objets = [(a["id"], a["nom"]) for a in self.db.tous("SELECT id, nom FROM achats ORDER BY nom COLLATE NOCASE")]
        self.objet = ChampChoix(objets, dossier.get("achat_id") or achat_id)
        self.objet.setEnabled(not dossier_id)
        self.date_panne = ChampDate(dossier.get("date_panne") or (None if dossier_id else date.today()))
        self.description = QPlainTextEdit(dossier.get("description") or "")
        self.description.setMaximumHeight(90)
        self.date_envoi = ChampDate(dossier.get("date_envoi"))
        self.numero = QLineEdit(dossier.get("numero_dossier") or "")
        self.statut = ChampChoix([(s, majuscule(donnee(s))) for s in sav.STATUTS], dossier.get("statut") or "ouvert")

        grille = Groupe()
        grille.addRow(tr("Objet *"), self.objet)
        grille.addRow(tr("Statut"), self.statut)
        grille.addRow(tr("Date de la panne"), self.date_panne)
        grille.addRow(tr("Date d'envoi"), self.date_envoi)
        grille.addRow(tr("Numéro de dossier"), self.numero)
        grille.addRow(tr("Description"), self.description)

        contenu = colonne(grille, espace=16)
        contenu.setContentsMargins(22, 0, 22, 14)
        if dossier_id:
            self.historique = QListWidget()
            self.note = QLineEdit()
            self.note.setPlaceholderText(tr("Ajouter une note à l'historique (appel, courrier, réponse du SAV...)"))
            self.note.returnPressed.connect(self._ajouter_note)
            self.pieces = QListWidget()
            self.pieces.setFixedHeight(104)
            self.historique.setFixedHeight(130)
            self.pieces.itemDoubleClicked.connect(lambda item: self._ouvrir_piece())
            self.depot = ZoneFichiers(tr("Pièces jointes : tout type de fichier, plusieurs à la fois"), ("*",),
                                      tr("Joindre des fichiers…"), tr("Joindre des fichiers"))
            self.depot.fichiers.connect(self._joindre)
            titre_historique = rangee(etiquette(tr("Historique"), "sousTitre"))
            titre_pieces = rangee(etiquette(tr("Pièces jointes"), "sousTitre"), None,
                                  bouton(tr("Ouvrir"), self._ouvrir_piece, aide=tr("Afficher la pièce choisie dans l'appli"),
                                         court=True),
                                  bouton(tr("Retirer"), self._retirer_piece, danger=True, court=True))
            for titre in (titre_historique, titre_pieces):
                titre.setContentsMargins(16, 0, 0, 0)
            contenu.addLayout(colonne(titre_historique, self.historique,
                                      rangee(self.note, bouton(tr("Ajouter"), self._ajouter_note)), espace=8))
            contenu.addLayout(colonne(titre_pieces, self.pieces, self.depot, espace=8))
            self._charger()
        else:
            note = etiquette(tr("L'historique et les pièces jointes seront disponibles après la création."), "aide",
                             retour_ligne=True)
            note.setContentsMargins(16, 0, 16, 0)
            contenu.addWidget(note)
            contenu.addStretch(1)
        self.message = etiquette("", niveau="rouge")
        self.message.hide()
        self.b_enregistrer = bouton(tr("Enregistrer"), self._enregistrer, principal=True)
        boutons = rangee(self.message, None, bouton(tr("Fermer") if dossier_id else tr("Annuler"), self.reject),
                         self.b_enregistrer)
        boutons.setContentsMargins(22, 0, 22, 18)
        page = QWidget()
        page.setLayout(contenu)
        self.setLayout(colonne(zone_defilante(page), boutons, espace=10))
        self.layout().setStretch(0, 1)

    def _charger(self) -> None:
        self.historique.clear()
        for h in sav.historique(self.db, self.dossier_id):
            self.historique.addItem(f"{date_fr(h['date'][:10])} {h['date'][11:16]}   {h['texte']}")
        self.historique.scrollToBottom()
        self.pieces.clear()
        for p in sav.pieces(self.db, self.dossier_id):
            item = QListWidgetItem(p["nom_original"] or p["fichier"])
            item.setData(Qt.ItemDataRole.UserRole, p["fichier"])
            item.setData(Qt.ItemDataRole.UserRole + 1, p["id"])
            self.pieces.addItem(item)

    def _ouvrir_piece(self) -> None:
        item = self.pieces.currentItem() or (self.pieces.item(0) if self.pieces.count() == 1 else None)
        if item is None:
            message(tr("Choisissez d'abord une pièce jointe.") if self.pieces.count() else tr("Aucune pièce jointe."), "orange")
            return
        ouvrir_fichier(item.data(Qt.ItemDataRole.UserRole), item.text(),
                       retirer=lambda: self._retirer_piece(item.data(Qt.ItemDataRole.UserRole + 1)))

    def _retirer_piece(self, piece_id=None) -> None:
        if piece_id is None:
            item = self.pieces.currentItem()
            if item is None:
                return
            piece_id = item.data(Qt.ItemDataRole.UserRole + 1)
        supprimer_avec_annulation(self.db, tr("Pièce jointe retirée."), lambda: sav.supprimer_piece(self.db, piece_id),
                                  self._charger)

    def _ajouter_note(self) -> None:
        if self.note.text().strip():
            sav.ajouter_note(self.db, self.dossier_id, self.note.text())
            self.note.clear()
            self._charger()

    def _joindre(self, fichiers: list[Path]) -> None:
        with self.db.ensemble():
            for fichier in fichiers:
                sav.ajouter_piece(self.db, self.dossier_id, Path(fichier))
        self._charger()
        message(f"{pluriel(len(fichiers), 'pièce jointe ajoutée', 'pièces jointes ajoutées')}.", "ok")

    def _enregistrer(self) -> None:
        if self.dossier_id is not None and self.db.lire("sav_dossiers", self.dossier_id) is None:
            message(tr("Ce dossier n'existe plus : son achat a été supprimé."), "orange")
            self.reject()
            return
        if self.objet.valeur() is None:
            self.message.setText(tr("Choisissez l'objet concerné (ajoutez-le d'abord dans les Achats)."))
            self.message.show()
            return
        donnees = {"date_panne": self.date_panne.valeur(), "description": self.description.toPlainText().strip(),
                   "date_envoi": self.date_envoi.valeur(), "numero_dossier": self.numero.text().strip(),
                   "statut": self.statut.valeur()}
        with self.db.ensemble():
            if self.dossier_id is None:
                self.dossier_id = sav.creer(self.db, self.objet.valeur(), donnees["date_panne"], donnees["description"])
                self.db.modifier("achats", self.objet.valeur(), {"etat": "en panne"})
            sav.modifier(self.db, self.dossier_id, donnees)
        self.ctx.modifie.emit()
        self.accept()


def modifier_dossier_sav(parent: QWidget, ctx, dossier_id: int | None = None, achat_id: int | None = None) -> bool:
    return executer(DialogueSAV(parent, ctx, dossier_id, achat_id))
