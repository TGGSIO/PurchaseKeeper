"""Réglages : apparence, sécurité, catégories, données et sauvegardes, lecture des factures.

Version simplifiée (décembre 2026). Retiré de l'écran : icône près de l'horloge,
lancement au démarrage, notifications, Ship24 et Discord, calendrier Apple, estimation de valeur, IA locale,
budgets, perte de valeur par catégorie. Les réglages déjà enregistrés restent dans la base, inchangés."""

from __future__ import annotations

import csv
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QAbstractItemView, QApplication, QHeaderView, QTableWidget, QTableWidgetItem, QWidget

from ... import VERSION, alerte_garantie, chemins, copie_disque, echanges, langues, mise_a_jour, securite
from ... import achats as achats_
from ...factures import lecture
from ...outils import decimal, lire_saisie, pluriel
from .. import theme
from ..composants import (ChampChoix, Page, bouton, carte_liste, colonne, confirmer, definir_niveau, etiquette, informer,
                          rangee)
from ..controles import Groupe, Interrupteur, Repli
from ..hote import supprimer_avec_annulation
from ..maj import ServiceMaj
from ..veille import Veille
from .parametres_securite import CarteSecurite
from ...langues import LANGUES, donnee, origine, tr


def changer_langue(parent, ctx, choisie: str) -> bool:
    """Demande, note la langue, puis relance l'appli. Aussi appelé par le bouton en bas à gauche."""
    if not confirmer(parent, tr("Langue"), tr("L'appli va redémarrer pour changer de langue."), tr("Redémarrer")):
        return False
    chemins.ecrire_config({**chemins.lire_config(), "langue": choisie})
    ctx.redemarrer.emit()
    return True


class PageParametres(Page):
    titre = tr("Réglages")

    def construire(self) -> None:
        self._chargement = False
        self.disposition.setSpacing(26)
        if self.ctx.veille is None:
            self.ctx.veille = Veille(self.ctx)
        self.carte_securite = CarteSecurite(self.ctx)
        for bloc in (self._groupe_general(), self._groupe_donnees(), self._groupe_garanties(), self.carte_securite,
                     self._groupe_ocr(), self._bloc_categories(), self._groupe_maj()):
            self.disposition.addWidget(bloc)

    # --- groupes --------------------------------------------------------------------------

    @staticmethod
    def _avec_note(element: QWidget, *notes: QWidget) -> QWidget:
        """Un groupe et ses explications, en petit dessous."""
        for note in notes:
            note.setContentsMargins(16, 0, 16, 0)
        bloc = QWidget()
        bloc.setLayout(colonne(element, *notes, espace=8))
        return bloc

    def _groupe_general(self) -> Groupe:
        self.theme = ChampChoix([("clair", tr("Clair")), ("sombre", tr("Sombre")), ("auto", tr("Automatique (suit Windows)"))])
        self.theme.currentIndexChanged.connect(self._changer_theme)
        self.langue = ChampChoix(list(LANGUES.items()), langues.langue)
        self.langue.currentIndexChanged.connect(self._changer_langue)
        groupe = Groupe(tr("Apparence"))
        groupe.addRow(tr("Thème"), self.theme)
        groupe.addRow(tr("Langue"), self.langue)
        return groupe

    def _bloc_categories(self) -> Repli:
        self.categories = QTableWidget(0, 3)
        self.categories.setHorizontalHeaderLabels([tr("Catégorie"), tr("Perte de valeur par an (%)"), tr("Budget mensuel (€)")])
        self.categories.horizontalHeader().hide()
        self.categories.verticalHeader().setVisible(False)
        self.categories.verticalHeader().setDefaultSectionSize(40)
        self.categories.setObjectName("liste")
        self.categories.setShowGrid(False)
        self.categories.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.categories.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.categories.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.categories.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.categories.wheelEvent = lambda e: e.ignore()       # montré en entier : c'est la page qui défile
        self.categories.setColumnHidden(1, True)     # perte de valeur (servait à l'estimation de revente)
        self.categories.setColumnHidden(2, True)     # budget mensuel (budgets retirés)
        self.categories.itemChanged.connect(self._categorie_modifiee)
        boutons = rangee(bouton(tr("Ajouter une catégorie"), self._ajouter_categorie),
                         bouton(tr("Supprimer la catégorie"), self._supprimer_categorie, danger=True), None)
        contenu = QWidget()
        conseil = etiquette(tr("Double-cliquez sur un nom pour le modifier."), "aide")
        conseil.setContentsMargins(16, 0, 16, 0)
        contenu.setLayout(colonne(carte_liste(self.categories), conseil, boutons, espace=10))
        self.repli_categories = Repli(tr("Catégories d'achats"), contenu)
        return self.repli_categories

    def _groupe_donnees(self) -> QWidget:
        self.dossier = etiquette("", "aide", retour_ligne=True)
        self.dossier.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.sauvegardes = etiquette("", "aide", retour_ligne=True)
        groupe = Groupe(tr("Données et sauvegarde"))
        groupe.addRow(tr("Dossier des données"), bouton(tr("Changer de dossier…"), self._changer_dossier), aide=self.dossier)
        groupe.addRow(tr("Sauvegarde complète"), bouton(tr("Sauvegarder…"), self._sauvegarder, principal=True),
                      aide=tr("Un seul fichier ZIP avec la base, les photos et les factures"))
        self.copie_etat = etiquette("", "aide", retour_ligne=True)
        self.copie_choisir = bouton(tr("Choisir…"), self._choisir_copie)
        self.copie_arreter = bouton(tr("Arrêter"), self._arreter_copie)
        boutons = QWidget()
        boutons.setLayout(rangee(self.copie_arreter, self.copie_choisir))
        groupe.addRow(tr("Copie sur un autre disque"), boutons, aide=self.copie_etat)
        self.ctx.veille.change.connect(self._afficher_copie)
        self._afficher_copie()
        groupe.addRow(tr("Restaurer une sauvegarde"), bouton(tr("Restaurer…"), self._restaurer),
                      aide=tr("Remplace les données actuelles, qui sont mises de côté"))
        groupe.addRow(tr("Importer des achats"), bouton(tr("Importer…"), self._importer), aide=tr("Depuis un fichier CSV"))
        self.etat_sauvegarde = etiquette("", "petit", retour_ligne=True)
        self.etat_sauvegarde.hide()
        return self._avec_note(groupe, self.etat_sauvegarde, self.sauvegardes, etiquette(
            tr("Avec le mot de passe activé, la sauvegarde complète est chiffrée : pour la restaurer, il faudra le mot de "
            "passe (ou la clé de secours) en vigueur au moment de la sauvegarde."), "aide", retour_ligne=True))

    def _groupe_garanties(self) -> Groupe:
        self.alerte = ChampChoix([(0, tr("Jamais")), (7, tr("1 semaine avant")), (30, tr("1 mois avant")),
                                  (90, tr("3 mois avant"))])
        self.alerte.currentIndexChanged.connect(self._changer_alerte)
        groupe = Groupe(tr("Garanties"))
        groupe.addRow(tr("Prévenir avant la fin"), self.alerte,
                      aide=tr("Notification au démarrage de Windows, même appli fermée. Le nom de l'objet n'y figure pas."))
        return groupe

    def _changer_alerte(self) -> None:
        if not self._chargement:
            alerte_garantie.definir_delai(self.alerte.valeur(), self.ctx.veille.fins())

    def _afficher_copie(self) -> None:
        dossier, faite, veille = copie_disque.choisi(), copie_disque.derniere(), self.ctx.veille
        niveau = "aide"
        if dossier is None:
            texte = tr("Chaque semaine, automatiquement. Protège vos données si ce disque tombe en panne.")
        elif veille.en_cours:
            texte = tr("Copie en cours…")
        elif veille.erreur:
            texte, niveau = tr("La dernière copie a échoué. Dossier : {0}", dossier), "rouge"
        elif copie_disque.trouver() is None:
            texte, niveau = tr("Disque non branché. Dossier : {0}", dossier), "orange"
        elif faite is None:
            texte = tr("Chaque semaine, dans {0}", dossier)
        else:
            texte = tr("Chaque semaine, dans {0}. Dernière : {1}", dossier, f"{faite:%d/%m/%Y}")
        self.copie_etat.setText(texte)
        definir_niveau(self.copie_etat, niveau)
        self.copie_choisir.setText(tr("Choisir…") if dossier is None else tr("Changer…"))
        self.copie_choisir.setEnabled(not veille.en_cours)
        self.copie_arreter.setVisible(dossier is not None)

    def _choisir_copie(self) -> None:
        from ..choix_fichier import choisir_dossier
        choisi = choisir_dossier(tr("Choisir un dossier sur un autre disque"), copie_disque.trouver())
        if not choisi:
            return
        dossier = Path(choisi)
        if dossier.resolve().is_relative_to(chemins.dossier_donnees().resolve()):
            informer(self, "", tr("Choisissez un dossier en dehors de celui des données."), erreur=True)
            return
        if copie_disque.meme_disque(dossier) and not confirmer(
                self, tr("Même disque"), tr("Ce dossier est sur le même disque que vos données. Si ce disque tombe en "
                                            "panne, la copie sera perdue aussi."), tr("Utiliser quand même")):
            return
        self.ctx.veille.choisir(dossier)

    def _arreter_copie(self) -> None:
        if confirmer(self, tr("Copie sur un autre disque"),
                     tr("Il n'y aura plus de copie automatique. Celles déjà faites restent sur le disque."), tr("Arrêter")):
            self.ctx.veille.choisir(None)

    def _groupe_ocr(self) -> QWidget:
        self.ocr = etiquette("", "petit", retour_ligne=True)
        self.mode_auto = Interrupteur(tr("Créer les achats automatiquement"),
                                      tr("Seulement quand tous les contrôles sont bons. Sinon, la facture va dans "
                                      "« À vérifier »."))
        self.mode_auto.toggled.connect(lambda actif: self._enregistrer("factures_auto", actif))
        self.paiement_defaut = ChampChoix([("", tr("Aucun"))] + [(m, donnee(m)) for m in achats_.MOYENS_PAIEMENT])
        self.paiement_defaut.currentIndexChanged.connect(
            lambda _: self._enregistrer("paiement_defaut", self.paiement_defaut.valeur() or ""))
        self.lots = ChampChoix([("quantite", tr("Une fiche avec la quantité")), ("objets", tr("Une fiche par objet"))])
        self.lots.currentIndexChanged.connect(lambda _: self._enregistrer("lots_mode", self.lots.valeur()))
        groupe = Groupe(tr("Lecture des factures"))
        groupe.addRow("", self.mode_auto)
        groupe.addRow(tr("Moyen de paiement par défaut"), self.paiement_defaut,
                      aide=tr("Utilisé quand la facture n'en indique pas (marqué « supposé » dans la fiche)"))
        groupe.addRow(tr("« Lot de 4 » sur la facture"), self.lots, aide=tr("Quantité 4 sur une fiche, ou 4 fiches"))
        return self._avec_note(
            groupe, self.ocr,
            etiquette(tr("Les PDF sont lus directement ; les images et les PDF scannés passent par la reconnaissance de "
                      "caractères. Tout se fait sur ce PC, rien n'est envoyé sur Internet."), "aide", retour_ligne=True),
            etiquette(tr("Contrôles : magasin trouvé, date valide, total égal à la somme des lignes, chaque chiffre retrouvé "
                      "dans la facture, pas de doublon. Chaque création automatique peut être annulée depuis la fiche de "
                      "l'achat."), "aide", retour_ligne=True))

    def _groupe_maj(self) -> Groupe:
        if self.ctx.maj is None:
            self.ctx.maj = ServiceMaj(self.ctx)
        maj = self.ctx.maj
        self.maj_etat = etiquette("", "aide", retour_ligne=True)
        self.maj_chercher = bouton(tr("Chercher"), lambda: maj.chercher())
        self.maj_installer = bouton(tr("Installer"), maj.accepter, principal=True)
        boutons = QWidget()
        boutons.setLayout(rangee(self.maj_chercher, self.maj_installer))
        self.maj_auto = Interrupteur(tr("Chercher à chaque démarrage"),
                                     tr("L'appli demande à GitHub la dernière version. Vos données ne sont pas envoyées."))
        self.maj_auto.toggled.connect(lambda actif: self._chargement or mise_a_jour.definir_automatique(actif))
        groupe = Groupe(tr("Mises à jour"))
        groupe.addRow(tr("Version {0}", VERSION), boutons, aide=self.maj_etat)
        groupe.addRow("", self.maj_auto)
        maj.change.connect(self._afficher_maj)
        self._afficher_maj()
        return groupe

    def _afficher_maj(self) -> None:
        maj = self.ctx.maj
        self.maj_etat.setText(maj.texte)
        self.maj_etat.setVisible(bool(maj.texte))
        definir_niveau(self.maj_etat, maj.niveau)
        self.maj_chercher.setVisible(maj.nouveaute is None)
        self.maj_chercher.setEnabled(not maj.occupe)
        self.maj_installer.setVisible(maj.nouveaute is not None)
        self.maj_installer.setText(tr("Installer") if maj.installable else tr("Voir la page"))
        self.maj_installer.setEnabled(not maj.installation)

    # --- affichage ------------------------------------------------------------------------

    def rafraichir(self) -> None:
        self._chargement = True
        self.theme.definir(self.db.param("theme", "sombre"))
        self.mode_auto.setChecked(self.db.param_oui("factures_auto", True))
        self.paiement_defaut.definir(self.db.param("paiement_defaut", ""))
        self.lots.definir(self.db.param("lots_mode", "quantite"))
        self.maj_auto.setChecked(mise_a_jour.automatique())
        self.alerte.definir(alerte_garantie.delai())
        self._afficher_copie()

        categories = self.db.categories()
        self.categories.setRowCount(len(categories))
        for r, c in enumerate(categories):
            nom = QTableWidgetItem(donnee(c["nom"]))
            nom.setData(Qt.ItemDataRole.UserRole, c["id"])
            self.categories.setItem(r, 0, nom)
            taux = QTableWidgetItem(decimal(c["depreciation"], "g"))
            taux.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.categories.setItem(r, 1, taux)
            budget_categorie = QTableWidgetItem(decimal(c["budget"] or None))
            budget_categorie.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.categories.setItem(r, 2, budget_categorie)

        self.categories.setFixedHeight(40 * len(categories) + 2)
        self.dossier.setText(str(chemins.dossier_donnees()))
        fichiers = sorted((chemins.dossier_donnees() / "sauvegardes").glob("inventaire_*.db"))
        derniere = datetime.fromtimestamp(fichiers[-1].stat().st_mtime).strftime(tr("%d/%m/%Y à %H:%M")) if fichiers else ""
        self.sauvegardes.setText(
            tr("La base est sauvegardée automatiquement à chaque démarrage (les 14 dernières sont gardées "
               "dans le sous-dossier « sauvegardes »). {0} disponible{1}", pluriel(len(fichiers), 'sauvegarde'),
               's' if len(fichiers) > 1 else '') + (tr(", la dernière du {0}.", derniere) if derniere else "."))
        disponible, message = lecture.etat_ocr()
        self.ocr.setText(message)
        definir_niveau(self.ocr, "ok" if disponible else "rouge")
        self.carte_securite.rafraichir()
        self._chargement = False

    # --- enregistrement immédiat ----------------------------------------------------------

    @staticmethod
    def _borne(valeur: int | None, defaut: int) -> int:
        return defaut if valeur is None else max(0, min(95, valeur))

    def _enregistrer(self, cle: str, valeur, reglage: bool = False) -> None:
        if self._chargement:
            return
        self.db.definir_param(cle, valeur)
        if reglage:
            self.ctx.reglages_modifies.emit()
        self.ctx.modifie.emit()

    def _changer_theme(self) -> None:
        if self._chargement:
            return
        self.db.definir_param("theme", self.theme.valeur())
        fenetre = self.window()
        if hasattr(fenetre, "changer_theme"):
            fenetre.changer_theme(self.theme.valeur())
        else:
            theme.appliquer(QApplication.instance(), self.theme.valeur())
        self.ctx.reglages_modifies.emit()
        self.ctx.modifie.emit()

    def _changer_langue(self) -> None:
        choisie = self.langue.valeur()
        if self._chargement or choisie == langues.langue:
            return
        if not changer_langue(self, self.ctx, choisie):
            self._chargement = True
            self.langue.definir(langues.langue)
            self._chargement = False

    # --- catégories -----------------------------------------------------------------------

    def _categorie_modifiee(self, item: QTableWidgetItem) -> None:
        if self._chargement:
            return
        ligne = item.row()
        ident = self.categories.item(ligne, 0).data(Qt.ItemDataRole.UserRole)
        if ident is None:
            return
        try:
            if item.column() == 0:
                nom = origine(item.text().strip())        # une catégorie de départ reste en français dans la base
                if not nom:
                    raise ValueError(tr("Le nom ne peut pas être vide."))
                self.db.modifier("categories", ident, {"nom": nom})
            elif item.column() == 1:
                taux = lire_saisie(item.text())
                if taux is None or not 0 <= taux <= 100:
                    raise ValueError(tr("La perte de valeur doit être un nombre entre 0 et 100."))
                self.db.modifier("categories", ident, {"depreciation": taux})
            else:
                budget = lire_saisie(item.text())
                if budget is not None and budget < 0:
                    raise ValueError(tr("Le budget ne peut pas être négatif."))
                self.db.modifier("categories", ident, {"budget": budget or None})
        except sqlite3.IntegrityError:
            informer(self, tr("Catégories"), tr("Une catégorie porte déjà ce nom."), erreur=True)
        except ValueError as exc:
            informer(self, tr("Catégories"), str(exc), erreur=True)
        # Le tableau est rechargé juste après : on laisse d'abord Qt finir la saisie en cours.
        QTimer.singleShot(0, self.ctx.modifie.emit)

    def _ajouter_categorie(self) -> None:
        nom, numero = tr("Nouvelle catégorie"), 2
        while self.db.valeur("SELECT 1 FROM categories WHERE nom = ?", (nom,)):
            nom, numero = tr("Nouvelle catégorie {0}", numero), numero + 1
        ident = self.db.id_categorie(nom)
        self.ctx.modifie.emit()
        self.repli_categories.ouvrir()
        for r in range(self.categories.rowCount()):
            if self.categories.item(r, 0).data(Qt.ItemDataRole.UserRole) == ident:
                self.categories.setCurrentCell(r, 0)
                self.categories.editItem(self.categories.item(r, 0))

    def _supprimer_categorie(self) -> None:
        ligne = self.categories.currentRow()
        if ligne < 0:
            return
        item = self.categories.item(ligne, 0)
        ident = item.data(Qt.ItemDataRole.UserRole)
        nombre = self.db.valeur("SELECT COUNT(*) FROM achats WHERE categorie_id = ?", (ident,), 0)
        message = tr("Supprimer la catégorie « {0} » ?", item.text())
        if nombre:
            message += tr("\n{0} resteront sans catégorie.", pluriel(nombre, 'achat'))
        supprimer_avec_annulation(self.db, message.replace(tr("Supprimer la catégorie « {0} » ?", item.text()),
                                                           tr("Catégorie « {0} » supprimée.", item.text())).strip(),
                                  lambda: self.db.supprimer("categories", ident), self.ctx.modifie.emit)

    # --- données --------------------------------------------------------------------------

    def _changer_dossier(self) -> None:
        actuel = chemins.dossier_donnees()
        from ..choix_fichier import choisir_dossier
        choisi = choisir_dossier(tr("Choisir le dossier des données"), actuel)
        if not choisi or Path(choisi) == actuel:
            return
        cible = Path(choisi)
        if (cible / chemins.NOM_BASE).exists():
            if not confirmer(self, tr("Dossier des données"),
                             tr("Ce dossier contient déjà des données de l'appli.\nLes utiliser telles quelles ? "
                             "(vos données actuelles restent dans l'ancien dossier)"), tr("Utiliser ce dossier")):
                return
        else:
            if cible.resolve().is_relative_to(actuel.resolve()):
                informer(self, "", tr("Choisissez un dossier en dehors de celui des données."), erreur=True)
                return
            if not confirmer(self, tr("Dossier des données"),
                             tr("Copier vos données dans :\n{0}\n\nL'ancien dossier est conservé tel quel, "
                                "vous pourrez le supprimer ensuite. L'appli va redémarrer.", cible), tr("Copier et redémarrer")):
                return
            try:
                self.db.cx.commit()
                for nom in (*chemins.SOUS_DOSSIERS, chemins.ATTENTE):
                    if (actuel / nom).is_dir():
                        shutil.copytree(actuel / nom, cible / nom, dirs_exist_ok=True)
                # La base en dernier : une copie interrompue ne passe jamais pour un dossier complet.
                provisoire = cible / (chemins.NOM_BASE + ".copie")
                if self.db.chiffree:
                    # Base chiffrée : copiée telle quelle, avec le fichier des clés (sans lui, rien ne s'ouvrirait).
                    self.db.sauver()
                    shutil.copy2(chemins.chemin_base(), provisoire)
                    shutil.copy2(securite.chemin_config(actuel), securite.chemin_config(cible))
                else:
                    from ...base import copier_base
                    copier_base(chemins.chemin_base(), provisoire)
                provisoire.replace(cible / chemins.NOM_BASE)
            except OSError as exc:
                informer(self, tr("Dossier des données"), tr("La copie a échoué :\n{0}", exc), erreur=True)
                return
        chemins.definir_dossier_donnees(cible)
        self.ctx.redemarrer.emit()

    def _sauvegarder(self) -> None:
        from ..choix_fichier import choisir_enregistrement, documents
        defaut = documents() / f"inventaire_sauvegarde_{datetime.now():%Y-%m-%d}.zip"
        choisi = choisir_enregistrement(tr("Sauvegarde complète"), defaut, (".zip",))
        if choisi is None:
            return
        chemin = str(choisi)
        try:
            self.db.cx.commit()
            echanges.sauvegarde_zip(chemin, self.db)
        except OSError as exc:
            informer(self, tr("Sauvegarde"), tr("La sauvegarde a échoué ({0}).", type(exc).__name__), erreur=True)
            return
        taille = Path(chemin).stat().st_size / 1_048_576
        # Vérification d'intégrité : la sauvegarde est relue en entier (déchiffrée en mémoire) avant d'annoncer
        # qu'elle est bonne.
        try:
            echanges.verifier_zip(chemin, coffre_=securite.coffre())
        except Exception as exc:  # noqa: BLE001
            self.etat_sauvegarde.setText(tr("La sauvegarde du {0} n'a PAS passé la vérification ({1}). "
                                            "Recommencez sur un autre disque.",
                                            f"{datetime.now():%d/%m/%Y à %H:%M}", type(exc).__name__))
            definir_niveau(self.etat_sauvegarde, "rouge")
            self.etat_sauvegarde.show()
            informer(self, tr("Sauvegarde"), tr("La sauvegarde n'a pas passé la vérification."), erreur=True)
            return
        chiffree = tr("chiffrée, ") if echanges.est_sauvegarde_chiffree(chemin) else ""
        self.etat_sauvegarde.setText(tr("Dernière sauvegarde complète : {0} ({1}{2} Mo), vérifiée : elle "
                                        "se relit en entier sans erreur.", chemin, chiffree, f"{taille:.1f}"))
        definir_niveau(self.etat_sauvegarde, "ok")
        self.etat_sauvegarde.show()
        informer(self, tr("Sauvegarde terminée et vérifiée"),
                 tr("Base, photos et factures enregistrées dans :\n{0}\n({1}{2} Mo)", chemin, chiffree,
                    f"{taille:.1f}"))

    def _restaurer(self, chemin: str = "") -> None:
        if not chemin:
            from ..choix_fichier import choisir_fichier
            choisi = choisir_fichier(tr("Restaurer une sauvegarde"), (".zip",))
            chemin = str(choisi) if choisi else ""
        if not chemin:
            return
        secret = ""
        if echanges.est_sauvegarde_chiffree(chemin):
            from ..composants import executer
            from ..verrou import PanneauSecretSauvegarde
            while True:
                panneau = PanneauSecretSauvegarde()
                if not executer(panneau):
                    return
                secret = panneau.secret.text()
                try:
                    echanges.verifier_zip(chemin, secret)
                    break
                except securite.MotDePasseIncorrect:
                    informer(self, tr("Restauration"), tr("Mot de passe ou clé de secours incorrect pour cette sauvegarde."),
                             erreur=True)
                except echanges.SauvegardeInvalide as exc:
                    informer(self, tr("Restauration impossible"), str(exc), erreur=True)
                    return
        if not confirmer(self, tr("Restaurer une sauvegarde"),
                         tr("Les données actuelles seront remplacées par celles de la sauvegarde.\n"
                         "Elles ne sont pas effacées : elles sont mises de côté dans un dossier "
                         "« avant_restauration… ».\n\nL'appli va redémarrer. Continuer ?"), tr("Restaurer")):
            return
        self.ctx.restaurer.emit(chemin, secret)

    def _importer(self, chemin: str = "") -> None:
        if not chemin:
            from ..choix_fichier import choisir_fichier
            choisi = choisir_fichier(tr("Importer des achats"), (".csv", ".txt"))
            chemin = str(choisi) if choisi else ""
        if not chemin:
            return
        try:
            rapport = echanges.importer_achats(self.db, chemin)
        except (OSError, ValueError, csv.Error) as exc:      # fichier illisible, mauvais encodage, CSV abîmé
            informer(self, tr("Import"), tr("Le fichier n'a pas pu être lu : {0}", exc), erreur=True)
            return
        self.ctx.modifie.emit()
        lignes = [f"{pluriel(rapport.importes, 'achat importé', 'achats importés')}."]
        if rapport.ignores:
            lignes.append(f"{pluriel(rapport.ignores, 'ligne ignorée', 'lignes ignorées')}.")
        if rapport.colonnes_ignorees:
            lignes.append(tr("Colonnes non reconnues : ") + ", ".join(rapport.colonnes_ignorees) + ".")
        if rapport.erreurs:
            lignes.append("")
            lignes.extend(rapport.erreurs[:12])
            if len(rapport.erreurs) > 12:
                lignes.append(tr("… et {0} autres remarques.", len(rapport.erreurs) - 12))
        informer(self, tr("Import terminé"), "\n".join(lignes), erreur=not rapport.importes)
