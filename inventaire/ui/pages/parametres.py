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

from ... import NOM_APPLI, VERSION, chemins, echanges, securite
from ... import achats as achats_
from ...factures import lecture
from ...outils import lire_montant, pluriel
from .. import theme
from ..composants import (ChampChoix, Page, bouton, carte_liste, colonne, confirmer, definir_niveau, etiquette, informer,
                          rangee)
from ..controles import Groupe, Interrupteur, Repli
from ..hote import supprimer_avec_annulation
from .parametres_securite import CarteSecurite


class PageParametres(Page):
    titre = "Réglages"

    def construire(self) -> None:
        self._chargement = False
        self.disposition.setSpacing(26)
        self.carte_securite = CarteSecurite(self.ctx)
        for bloc in (self._groupe_general(), self._groupe_donnees(), self.carte_securite, self._groupe_ocr(),
                     self._bloc_categories()):
            self.disposition.addWidget(bloc)
        version = etiquette(f"{NOM_APPLI}, version {VERSION}", "aide")
        version.setContentsMargins(16, 0, 0, 0)
        self.disposition.addWidget(version)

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
        self.theme = ChampChoix([("clair", "Clair"), ("sombre", "Sombre"), ("auto", "Automatique (suit Windows)")])
        self.theme.currentIndexChanged.connect(self._changer_theme)
        groupe = Groupe("Apparence")
        groupe.addRow("Thème", self.theme)
        return groupe

    def _bloc_categories(self) -> Repli:
        self.categories = QTableWidget(0, 3)
        self.categories.setHorizontalHeaderLabels(["Catégorie", "Perte de valeur par an (%)", "Budget mensuel (€)"])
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
        boutons = rangee(bouton("Ajouter une catégorie", self._ajouter_categorie),
                         bouton("Supprimer la catégorie", self._supprimer_categorie, danger=True), None)
        contenu = QWidget()
        contenu.setLayout(colonne(carte_liste(self.categories), etiquette(
            "Double-cliquez sur un nom pour le modifier.", "aide"), boutons, espace=10))
        contenu.layout().itemAt(1).widget().setContentsMargins(16, 0, 16, 0)
        self.repli_categories = Repli("Catégories d'achats", contenu)
        return self.repli_categories

    def _groupe_donnees(self) -> QWidget:
        self.dossier = etiquette("", "aide", retour_ligne=True)
        self.dossier.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.sauvegardes = etiquette("", "aide", retour_ligne=True)
        groupe = Groupe("Données et sauvegarde")
        groupe.addRow("Dossier des données", bouton("Changer de dossier…", self._changer_dossier), aide=self.dossier)
        groupe.addRow("Sauvegarde complète", bouton("Sauvegarder…", self._sauvegarder, principal=True),
                      aide="Un seul fichier ZIP avec la base, les photos et les factures")
        groupe.addRow("Restaurer une sauvegarde", bouton("Restaurer…", self._restaurer),
                      aide="Remplace les données actuelles, qui sont mises de côté")
        groupe.addRow("Importer des achats", bouton("Importer…", self._importer), aide="Depuis un fichier CSV")
        self.etat_sauvegarde = etiquette("", "petit", retour_ligne=True)
        self.etat_sauvegarde.hide()
        return self._avec_note(groupe, self.etat_sauvegarde, self.sauvegardes, etiquette(
            "Avec le mot de passe activé, la sauvegarde complète est chiffrée : pour la restaurer, il faudra le mot de "
            "passe (ou la clé de secours) en vigueur au moment de la sauvegarde.", "aide", retour_ligne=True))

    def _groupe_ocr(self) -> QWidget:
        self.ocr = etiquette("", "petit", retour_ligne=True)
        self.mode_auto = Interrupteur("Créer les achats automatiquement",
                                      "Seulement quand tous les contrôles sont bons. Sinon, la facture va dans "
                                      "« À vérifier ».")
        self.mode_auto.toggled.connect(lambda actif: self._enregistrer("factures_auto", actif))
        self.paiement_defaut = ChampChoix([("", "Aucun")] + [(m, m) for m in achats_.MOYENS_PAIEMENT])
        self.paiement_defaut.currentIndexChanged.connect(
            lambda _: self._enregistrer("paiement_defaut", self.paiement_defaut.valeur() or ""))
        self.lots = ChampChoix([("quantite", "Une fiche avec la quantité"), ("objets", "Une fiche par objet")])
        self.lots.currentIndexChanged.connect(lambda _: self._enregistrer("lots_mode", self.lots.valeur()))
        groupe = Groupe("Lecture des factures")
        groupe.addRow("", self.mode_auto)
        groupe.addRow("Moyen de paiement par défaut", self.paiement_defaut,
                      aide="Utilisé quand la facture n'en indique pas (marqué « supposé » dans la fiche)")
        groupe.addRow("« Lot de 4 » sur la facture", self.lots, aide="Quantité 4 sur une fiche, ou 4 fiches")
        return self._avec_note(
            groupe, self.ocr,
            etiquette("Les PDF sont lus directement ; les images et les PDF scannés passent par la reconnaissance de "
                      "caractères. Tout se fait sur ce PC, rien n'est envoyé sur Internet.", "aide", retour_ligne=True),
            etiquette("Contrôles : magasin trouvé, date valide, total égal à la somme des lignes, chaque chiffre retrouvé "
                      "dans la facture, pas de doublon. Chaque création automatique peut être annulée depuis la fiche de "
                      "l'achat.", "aide", retour_ligne=True))

    # --- affichage ------------------------------------------------------------------------

    def rafraichir(self) -> None:
        self._chargement = True
        self.theme.definir(self.db.param("theme", "sombre"))
        self.mode_auto.setChecked(self.db.param_oui("factures_auto", True))
        self.paiement_defaut.definir(self.db.param("paiement_defaut", ""))
        self.lots.definir(self.db.param("lots_mode", "quantite"))

        categories = self.db.categories()
        self.categories.setRowCount(len(categories))
        for r, c in enumerate(categories):
            nom = QTableWidgetItem(c["nom"])
            nom.setData(Qt.ItemDataRole.UserRole, c["id"])
            self.categories.setItem(r, 0, nom)
            taux = QTableWidgetItem(f"{c['depreciation']:g}".replace(".", ","))
            taux.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.categories.setItem(r, 1, taux)
            budget_categorie = QTableWidgetItem("" if not c["budget"] else f"{c['budget']:.2f}".replace(".", ","))
            budget_categorie.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.categories.setItem(r, 2, budget_categorie)

        self.categories.setFixedHeight(40 * len(categories) + 2)
        self.dossier.setText(str(chemins.dossier_donnees()))
        fichiers = sorted((chemins.dossier_donnees() / "sauvegardes").glob("inventaire_*.db"))
        derniere = datetime.fromtimestamp(fichiers[-1].stat().st_mtime).strftime("%d/%m/%Y à %H:%M") if fichiers else ""
        self.sauvegardes.setText(
            "La base est sauvegardée automatiquement à chaque démarrage (les 14 dernières sont gardées dans le "
            f"sous-dossier « sauvegardes »). {pluriel(len(fichiers), 'sauvegarde')} disponible"
            f"{'s' if len(fichiers) > 1 else ''}" + (f", la dernière du {derniere}." if derniere else "."))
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
                nom = item.text().strip()
                if not nom:
                    raise ValueError("Le nom ne peut pas être vide.")
                self.db.modifier("categories", ident, {"nom": nom})
            elif item.column() == 1:
                taux = lire_montant(item.text())
                if taux is None or not 0 <= taux <= 100:
                    raise ValueError("La perte de valeur doit être un nombre entre 0 et 100.")
                self.db.modifier("categories", ident, {"depreciation": taux})
            else:
                budget = lire_montant(item.text())
                if budget is not None and budget < 0:
                    raise ValueError("Le budget ne peut pas être négatif.")
                self.db.modifier("categories", ident, {"budget": budget or None})
        except sqlite3.IntegrityError:
            informer(self, "Catégories", "Une catégorie porte déjà ce nom.", erreur=True)
        except ValueError as exc:
            informer(self, "Catégories", str(exc), erreur=True)
        # Le tableau est rechargé juste après : on laisse d'abord Qt finir la saisie en cours.
        QTimer.singleShot(0, self.ctx.modifie.emit)

    def _ajouter_categorie(self) -> None:
        nom, numero = "Nouvelle catégorie", 2
        while self.db.valeur("SELECT 1 FROM categories WHERE nom = ?", (nom,)):
            nom, numero = f"Nouvelle catégorie {numero}", numero + 1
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
        message = f"Supprimer la catégorie « {item.text()} » ?"
        if nombre:
            message += f"\n{pluriel(nombre, 'achat')} resteront sans catégorie."
        supprimer_avec_annulation(self.db, message.replace(f"Supprimer la catégorie « {item.text()} » ?",
                                                           f"Catégorie « {item.text()} » supprimée.").strip(),
                                  lambda: self.db.supprimer("categories", ident), self.ctx.modifie.emit)

    # --- données --------------------------------------------------------------------------

    def _changer_dossier(self) -> None:
        actuel = chemins.dossier_donnees()
        from ..choix_fichier import choisir_dossier
        choisi = choisir_dossier("Choisir le dossier des données", actuel)
        if not choisi or Path(choisi) == actuel:
            return
        cible = Path(choisi)
        if (cible / chemins.NOM_BASE).exists():
            if not confirmer(self, "Dossier des données",
                             "Ce dossier contient déjà des données de l'appli.\nLes utiliser telles quelles ? "
                             "(vos données actuelles restent dans l'ancien dossier)", "Utiliser ce dossier"):
                return
        else:
            if not confirmer(self, "Dossier des données",
                             f"Copier vos données dans :\n{cible}\n\nL'ancien dossier est conservé tel quel, vous "
                             "pourrez le supprimer ensuite. L'appli va redémarrer.", "Copier et redémarrer"):
                return
            try:
                self.db.cx.commit()
                if self.db.chiffree:
                    # Base chiffrée : copiée telle quelle, avec le fichier des clés (sans lui, rien ne s'ouvrirait).
                    self.db.sauver()
                    shutil.copy2(chemins.chemin_base(), cible / chemins.NOM_BASE)
                    shutil.copy2(securite.chemin_config(actuel), securite.chemin_config(cible))
                else:
                    from ...base import copier_base
                    copier_base(chemins.chemin_base(), cible / chemins.NOM_BASE)
                for nom in chemins.SOUS_DOSSIERS:
                    shutil.copytree(actuel / nom, cible / nom, dirs_exist_ok=True)
            except OSError as exc:
                informer(self, "Dossier des données", f"La copie a échoué :\n{exc}", erreur=True)
                return
        chemins.definir_dossier_donnees(cible)
        self.ctx.redemarrer.emit()

    def _sauvegarder(self) -> None:
        from ..choix_fichier import choisir_enregistrement
        defaut = Path.home() / "Documents" / f"inventaire_sauvegarde_{datetime.now():%Y-%m-%d}.zip"
        choisi = choisir_enregistrement("Sauvegarde complète", defaut, (".zip",))
        if choisi is None:
            return
        chemin = str(choisi)
        try:
            self.db.cx.commit()
            echanges.sauvegarde_zip(chemin, self.db)
        except OSError as exc:
            informer(self, "Sauvegarde", f"La sauvegarde a échoué ({type(exc).__name__}).", erreur=True)
            return
        taille = Path(chemin).stat().st_size / 1_048_576
        # Vérification d'intégrité : la sauvegarde est relue en entier (déchiffrée en mémoire) avant d'annoncer
        # qu'elle est bonne.
        try:
            echanges.verifier_zip(chemin, coffre_=securite.coffre())
        except Exception as exc:  # noqa: BLE001
            self.etat_sauvegarde.setText(f"La sauvegarde du {datetime.now():%d/%m/%Y à %H:%M} n'a PAS passé la "
                                         f"vérification ({type(exc).__name__}). Recommencez sur un autre disque.")
            definir_niveau(self.etat_sauvegarde, "rouge")
            self.etat_sauvegarde.show()
            informer(self, "Sauvegarde", "La sauvegarde n'a pas passé la vérification.", erreur=True)
            return
        chiffree = "chiffrée, " if echanges.est_sauvegarde_chiffree(chemin) else ""
        self.etat_sauvegarde.setText(f"Dernière sauvegarde complète : {chemin} ({chiffree}{taille:.1f} Mo), "
                                     "vérifiée : elle se relit en entier sans erreur.")
        definir_niveau(self.etat_sauvegarde, "ok")
        self.etat_sauvegarde.show()
        informer(self, "Sauvegarde terminée et vérifiée",
                 f"Base, photos et factures enregistrées dans :\n{chemin}\n({chiffree}{taille:.1f} Mo)")

    def _restaurer(self, chemin: str = "") -> None:
        if not chemin:
            from ..choix_fichier import choisir_fichier
            choisi = choisir_fichier("Restaurer une sauvegarde", (".zip",))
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
                    informer(self, "Restauration", "Mot de passe ou clé de secours incorrect pour cette sauvegarde.",
                             erreur=True)
                except echanges.SauvegardeInvalide as exc:
                    informer(self, "Restauration impossible", str(exc), erreur=True)
                    return
        if not confirmer(self, "Restaurer une sauvegarde",
                         "Les données actuelles seront remplacées par celles de la sauvegarde.\n"
                         "Elles ne sont pas effacées : elles sont mises de côté dans un dossier "
                         "« avant_restauration… ».\n\nL'appli va redémarrer. Continuer ?", "Restaurer"):
            return
        self.ctx.restaurer.emit(chemin, secret)

    def _importer(self, chemin: str = "") -> None:
        if not chemin:
            from ..choix_fichier import choisir_fichier
            choisi = choisir_fichier("Importer des achats", (".csv", ".txt"))
            chemin = str(choisi) if choisi else ""
        if not chemin:
            return
        try:
            rapport = echanges.importer_achats(self.db, chemin)
        except (OSError, ValueError, csv.Error) as exc:      # fichier illisible, mauvais encodage, CSV abîmé
            informer(self, "Import", f"Le fichier n'a pas pu être lu : {exc}", erreur=True)
            return
        self.ctx.modifie.emit()
        lignes = [f"{pluriel(rapport.importes, 'achat importé', 'achats importés')}."]
        if rapport.ignores:
            lignes.append(f"{pluriel(rapport.ignores, 'ligne ignorée', 'lignes ignorées')}.")
        if rapport.colonnes_ignorees:
            lignes.append("Colonnes non reconnues : " + ", ".join(rapport.colonnes_ignorees) + ".")
        if rapport.erreurs:
            lignes.append("")
            lignes.extend(rapport.erreurs[:12])
            if len(rapport.erreurs) > 12:
                lignes.append(f"… et {len(rapport.erreurs) - 12} autres remarques.")
        informer(self, "Import terminé", "\n".join(lignes), erreur=not rapport.importes)
