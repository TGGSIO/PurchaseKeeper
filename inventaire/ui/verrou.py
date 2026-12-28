"""Écrans de sécurité affichés DANS la fenêtre principale : création du mot de passe (premier lancement),
écran de verrouillage, clé de secours. Rien n'y montre une donnée de l'inventaire."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QEventLoop, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QLineEdit, QProgressBar, QStackedWidget, QWidget

from .. import NOM_APPLI, chemins, migration_securite, securite
from . import theme
from .composants import bouton, colonne, definir_niveau, etiquette, rangee
from .controles import Defilement, Fond, Interrupteur
from .envers import numero
from .hote import Panneau
from .illustrations import Illustration
from ..langues import revenir, tr

AVERTISSEMENT = (tr("Sans le mot de passe NI la clé de secours, vos données sont définitivement illisibles : "
                 "personne ne pourra les récupérer, pas même l'auteur de l'appli."))


def afficher_maintenant() -> None:
    """Montre le texte « en cours » avant un calcul. Les touches et les clics attendent : Entrée appuyée deux fois ne
    lance pas deux vérifications."""
    QGuiApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)


def champ_mot_de_passe(indication: str) -> QLineEdit:
    champ = QLineEdit()
    champ.setEchoMode(QLineEdit.EchoMode.Password)
    champ.setPlaceholderText(indication)
    champ.setMinimumWidth(240)
    return champ


def case_afficher(*champs: QLineEdit) -> Interrupteur:
    case = Interrupteur(tr("Afficher"))
    case.setFixedWidth(120)
    case.toggled.connect(lambda oui: [c.setEchoMode(QLineEdit.EchoMode.Normal if oui else QLineEdit.EchoMode.Password)
                                      for c in champs])
    return case


class Solidite(QWidget):
    """Indicateur de solidité du mot de passe (barre + conseil simple)."""

    NIVEAUX = {0: "rouge", 1: "rouge", 2: "orange", 3: "vert", 4: "vert"}

    def __init__(self):
        super().__init__()
        self.barre = QProgressBar()
        self.barre.setRange(0, 4)
        self.barre.setTextVisible(False)
        self.barre.setFixedHeight(5)
        self.texte = etiquette("", "petit", retour_ligne=True)
        self.setLayout(colonne(self.barre, self.texte, espace=4))
        self.evaluer("")

    def evaluer(self, mot_de_passe: str) -> int:
        score, conseil = securite.solidite(mot_de_passe)
        self.barre.setValue(max(score, 0))
        self.barre.setStyleSheet(f"QProgressBar::chunk {{ background: {theme.couleurs[self.NIVEAUX[score]]}; border-radius: 2px; }}")
        self.texte.setText(conseil)
        return score


class CleSecours(QWidget):
    """La clé de secours : affichée en grand, « Copier », « Enregistrer dans un fichier », case « J'ai noté »."""

    notee = Signal(bool)
    demande_fichier = Signal(object)       # tout premier écran : c'est lui qui montre le choix du fichier

    def __init__(self, cle: str = ""):
        super().__init__()
        self.cle = etiquette("", "bandeau")
        police = QFont("Consolas")
        police.setPointSize(13)
        police.setBold(True)
        self.cle.setFont(police)
        self.cle.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.cle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.etat = etiquette("", retour_ligne=True)
        self.case = Interrupteur(tr("J'ai noté ma clé de secours dans un endroit sûr"))
        self.case.toggled.connect(self.notee.emit)
        self.setLayout(colonne(
            etiquette(tr("Votre clé de secours"), "titre2"),
            etiquette(tr("Elle remplace le mot de passe si vous l'oubliez. Notez-la sur papier ou enregistrez-la sur une "
                      "clé USB rangée à part, pas dans le dossier de l'appli."), "discret", retour_ligne=True),
            self.cle,
            rangee(None, bouton(tr("Copier"), self.copier), bouton(tr("Enregistrer dans un fichier…"), self.enregistrer), None),
            self.etat, etiquette(AVERTISSEMENT, niveau="orange", retour_ligne=True), self.case, espace=10))
        self.definir(cle)

    def definir(self, cle: str) -> None:
        self._cle = cle
        self.cle.setText(cle)
        self.case.setChecked(False)
        self.etat.setText("")

    def copier(self) -> None:
        QGuiApplication.clipboard().setText(self._cle)
        self.etat.setText(tr("Clé copiée. Collez-la dans un endroit sûr, puis videz le presse-papiers."))
        definir_niveau(self.etat, "ok")

    def enregistrer(self) -> None:
        from .choix_fichier import choisir_enregistrement, documents
        defaut = documents() / tr("Inventaire - cle de secours.txt")
        from .hote import hote
        if hote() is None:              # création du mot de passe : la fenêtre n'a pas encore ses pages
            self.demande_fichier.emit(defaut)
            return
        chemin = choisir_enregistrement(tr("Enregistrer la clé de secours"), defaut, (".txt",))
        if chemin:
            self.ecrire(chemin)

    def ecrire(self, chemin: Path) -> None:
        try:
            Path(chemin).write_text(
                tr("{0} : clé de secours\n\n{1}\n\nElle permet de choisir un nouveau mot de passe si vous "
                   "oubliez le vôtre. Gardez ce fichier hors de l'ordinateur (clé USB, papier).\n", NOM_APPLI,
                   self._cle), encoding="utf-8")
        except OSError as exc:
            self.etat.setText(tr("Enregistrement impossible ({0}).", type(exc).__name__))
            definir_niveau(self.etat, "rouge")
            return
        self.etat.setText(tr("Clé enregistrée dans : {0}", chemin))
        definir_niveau(self.etat, "ok")


class _Cadre(QWidget):
    """Contenu étroit au milieu de la fenêtre, sous une image. Il défile si la fenêtre est petite."""

    LARGEUR = 440

    def __init__(self, *elements, image: bool = True):
        super().__init__()
        self.setObjectName("fond")
        self.dessin = Illustration("verrou")
        if not image:                      # (montrer un élément pas encore placé ouvrirait une petite fenêtre)
            self.dessin.hide()
        colonne_ = QWidget()
        colonne_.setFixedWidth(self.LARGEUR)
        colonne_.setLayout(colonne(rangee(None, self.dessin, None), *elements, espace=12))
        fond = Fond()
        fond.setLayout(colonne(None, rangee(None, colonne_, None), None))
        fond.layout().setContentsMargins(20, 50, 20, 30)
        self.setLayout(colonne(Defilement(fond, "page")))


def _centre(texte: str, nom: str):
    label = etiquette(texte, nom, retour_ligne=True)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return label


class NouveauMotDePasse(QWidget):
    """Mot de passe + confirmation + solidité. `valeur()` renvoie le mot de passe s'il est acceptable."""

    def __init__(self, indication: str = tr("Mot de passe (10 caractères au moins)")):
        super().__init__()
        self.mdp = champ_mot_de_passe(indication)
        self.confirmation = champ_mot_de_passe(tr("Le même, une seconde fois"))
        self.solidite = Solidite()
        self.mdp.textChanged.connect(self.solidite.evaluer)
        self.setLayout(colonne(rangee(self.mdp, case_afficher(self.mdp, self.confirmation)), self.solidite,
                               self.confirmation, espace=8))

    def erreur(self) -> str:
        m = self.mdp.text()
        if len(m) < securite.LONGUEUR_MINIMUM:
            return tr("Le mot de passe doit faire au moins {0} caractères.", securite.LONGUEUR_MINIMUM)
        if m != self.confirmation.text():
            return tr("Les deux mots de passe ne sont pas identiques.")
        if securite.solidite(m)[0] < 1:
            return tr("Ce mot de passe est trop facile à deviner.")
        return ""

    def vider(self) -> None:
        self.mdp.clear()
        self.confirmation.clear()


CONSEILS = (tr("Conseils : une phrase de plusieurs mots est facile à retenir et difficile à deviner "
            "(ex. « Mon vélo bleu dort au garage ! »). N'utilisez pas le mot de passe d'un autre site. "
            "Il n'est écrit nulle part : l'appli ne peut pas vous le rappeler."))


class EcranCreation(QStackedWidget):
    """Premier lancement de la version sécurisée : mot de passe, clé de secours, puis chiffrement des données."""

    pret = Signal(object, object)          # (coffre, rapport de migration)

    def __init__(self, dossier: Path | None = None):
        super().__init__()
        self.dossier = Path(dossier or chemins.dossier_donnees())
        self._config = self._cle = self.choix_fichier = None
        self._secours = ""

        # Étape 1 : le mot de passe
        self.nouveau = NouveauMotDePasse()
        self.erreur1 = etiquette("", retour_ligne=True)
        self.b_creer = bouton(tr("Continuer"), self._etape_cle, principal=True)
        self.nouveau.confirmation.returnPressed.connect(self._etape_cle)
        base_claire, fichiers = migration_securite.a_chiffrer(self.dossier)
        existant = (tr("Vos données actuelles (la base{0}) seront ensuite chiffrées. Une copie non "
                       "chiffrée est d'abord mise de côté par sécurité ; vous pourrez la supprimer dans "
                       "Réglages, partie Sécurité.", tr(' et ') + str(len(fichiers)) + tr(' fichiers') if fichiers else '')) if base_claire or fichiers else ""
        elements = [
            _centre(tr("Protéger l'appli par un mot de passe"), "prixFiche"),
            _centre(tr("Ce mot de passe sera demandé à chaque ouverture. Toutes vos données (achats, factures, photos, "
                    "documents, sauvegardes) seront chiffrées sur le disque : sans lui, elles sont illisibles."),
                    "discret"),
            self.nouveau, etiquette(CONSEILS, "petit", retour_ligne=True)]
        if existant:
            elements.append(etiquette(existant, "petit", retour_ligne=True))
        self.addWidget(_Cadre(*elements, self.erreur1, rangee(None, self.b_creer)))

        # Étape 2 : la clé de secours
        self.cle_secours = CleSecours()
        self.erreur2 = etiquette("", retour_ligne=True)
        self.b_terminer = bouton(tr("Terminer et chiffrer mes données"), self._terminer, principal=True)
        self.b_terminer.setEnabled(False)
        self.cle_secours.notee.connect(self.b_terminer.setEnabled)
        self.cle_secours.demande_fichier.connect(self._choisir_fichier)
        self.addWidget(_Cadre(etiquette(tr("Étape 2 sur 2"), "discret"), self.cle_secours, self.erreur2,
                              rangee(bouton(revenir(), lambda: self.setCurrentIndex(0)), None, self.b_terminer)))

    def _etape_cle(self) -> None:
        probleme = self.nouveau.erreur()
        self.erreur1.setText(probleme)
        definir_niveau(self.erreur1, "rouge" if probleme else "")
        if probleme:
            return
        self._config, self._cle, self._secours = securite.preparer(self.nouveau.mdp.text())
        self.nouveau.vider()
        self.cle_secours.definir(self._secours)
        self.setCurrentIndex(1)

    def _choisir_fichier(self, defaut: Path) -> None:
        """Où enregistrer la clé : le choix s'affiche dans cet écran, puis on revient à la clé."""
        from .choix_fichier import PanneauChoixFichier
        panneau = PanneauChoixFichier(tr("Enregistrer la clé de secours"), (".txt",), "enregistrer", depart=defaut.parent,
                                      nom_defaut=defaut.name)
        page = QWidget()
        page.setObjectName("fond")
        page.setLayout(rangee(panneau, marge=40))
        self.choix_fichier = panneau

        def fini(code: int) -> None:
            self.setCurrentIndex(1)
            if code == Panneau.Accepted:
                self.cle_secours.ecrire(panneau.choix[0])
            self.removeWidget(page)
            page.deleteLater()
            self.choix_fichier = None
        panneau.finished.connect(fini)
        self.addWidget(page)
        self.setCurrentWidget(page)
        panneau.show()
        panneau.nom.setFocus()

    def _terminer(self) -> None:
        """Écrit la configuration, puis chiffre les données existantes (avec copie, vérification et retour arrière)."""
        self.erreur2.setText(tr("Chiffrement des données en cours…"))
        definir_niveau(self.erreur2, "")
        self.b_terminer.setEnabled(False)
        afficher_maintenant()
        coffre = securite.Coffre(self._cle)
        try:
            securite.ecrire_config(self.dossier, self._config)
        except OSError as exc:
            self._echec_chiffrement(exc)
            return
        try:
            rapport = migration_securite.migrer(self.dossier, coffre, self._progression)
        except migration_securite.MigrationEchouee as exc:
            # Rien n'a changé : les données restent en clair et le mot de passe n'est pas activé.
            securite.chemin_config(self.dossier).unlink(missing_ok=True)
            self._echec_chiffrement(exc)
            return
        self._cle = None
        self.pret.emit(coffre, rapport)

    def _echec_chiffrement(self, exc: Exception) -> None:
        self.erreur2.setText(tr("Le chiffrement n'a pas pu se faire ({0}). Rien n'a été modifié : vos "
                                "données sont intactes. Vérifiez la place libre sur le disque puis "
                                "réessayez.", exc))
        definir_niveau(self.erreur2, "rouge")
        self.b_terminer.setEnabled(True)

    def _progression(self, rang: int, total: int, _nom: str) -> None:
        self.erreur2.setText(tr("Chiffrement des données en cours… {0} / {1}", rang, total))
        afficher_maintenant()


class PanneauExport(Panneau):
    """Avant un export CSV / Excel : avertissement (le fichier sort de la protection de l'appli) et option
    « Chiffrer l'export avec un mot de passe »."""

    passager = True

    def __init__(self, format_: str):
        super().__init__()
        self.setWindowTitle(tr("Exporter les dépenses"))
        self.setMinimumWidth(560)
        self.format_ = format_
        avertissement = etiquette(
            tr("Le fichier exporté n'est PAS protégé par le mot de passe de l'appli : quiconque y a accès peut lire "
            "vos achats, prix et magasins. Gardez-le pour vous, ou chiffrez-le ci-dessous."), "bandeau",
            retour_ligne=True)
        definir_niveau(avertissement, "orange")
        self.chiffrer = Interrupteur(tr("Chiffrer l'export avec un mot de passe"))
        self.nouveau = NouveauMotDePasse(tr("Mot de passe de l'export (10 caractères au moins)"))
        self.nouveau.setVisible(False)
        self.chiffrer.toggled.connect(self.nouveau.setVisible)
        explication = (tr("Le classeur sera protégé par Excel lui-même : Excel demandera ce mot de passe à l'ouverture.")
                       if format_ == "xlsx" else
                       tr("Le CSV sera rangé dans un fichier ZIP protégé (chiffrement AES-256) : il s'ouvre avec 7-Zip, "
                       "WinRAR ou l'Explorateur de Windows 11 récent, qui demandent le mot de passe."))
        self.erreur = etiquette("", retour_ligne=True)
        self.setLayout(colonne(avertissement, self.chiffrer, self.nouveau, etiquette(explication, "petit",
                                                                                      retour_ligne=True),
                               self.erreur, None,
                               rangee(None, bouton(tr("Annuler"), self.reject),
                                      bouton(tr("Choisir l'emplacement…"), self._valider, principal=True)),
                               espace=14))
        self.layout().setContentsMargins(22, 0, 22, 18)

    def mot_de_passe(self) -> str | None:
        return self.nouveau.mdp.text() if self.chiffrer.isChecked() else None

    def _valider(self) -> None:
        if self.chiffrer.isChecked():
            probleme = self.nouveau.erreur()
            if probleme:
                self.erreur.setText(probleme)
                definir_niveau(self.erreur, "rouge")
                return
        self.accept()


class PanneauSecretSauvegarde(Panneau):
    """Restauration d'une sauvegarde chiffrée : son mot de passe (ou sa clé de secours), dans la fenêtre."""

    passager = True

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("Sauvegarde chiffrée"))
        self.setMinimumWidth(520)
        self.secret = champ_mot_de_passe(tr("Mot de passe ou clé de secours"))
        self.secret.returnPressed.connect(self._valider)
        self.erreur = etiquette("", retour_ligne=True)
        self.setLayout(colonne(
            etiquette(tr("Cette sauvegarde est chiffrée. Entrez le mot de passe de l'appli au moment où elle a été faite, "
                      "ou la clé de secours de cette époque. Après la restauration, votre mot de passe ACTUEL reste "
                      "celui qui ouvre l'appli."), "discret", retour_ligne=True),
            rangee(self.secret, case_afficher(self.secret)), self.erreur, None,
            rangee(None, bouton(tr("Annuler"), self.reject), bouton(tr("Continuer"), self._valider, principal=True)),
            espace=14))
        self.layout().setContentsMargins(22, 0, 22, 18)

    def _valider(self) -> None:
        if not self.secret.text():
            return
        self.accept()


class EcranVerrou(QStackedWidget):
    """Écran de verrouillage : mot de passe, ou clé de secours pour en choisir un nouveau."""

    deverrouille = Signal(object)          # coffre

    def __init__(self, dossier: Path | None = None):
        super().__init__()
        self.dossier = Path(dossier or chemins.dossier_donnees())
        self.mdp = champ_mot_de_passe(tr("Mot de passe"))
        self.mdp.returnPressed.connect(self._essayer)
        self.etat = etiquette("", retour_ligne=True)
        self.b_ouvrir = bouton(tr("Déverrouiller"), self._essayer, principal=True)
        self.addWidget(_Cadre(
            _centre(tr("{0} est verrouillée", NOM_APPLI), "prixFiche"),
            _centre(tr("Entrez votre mot de passe pour afficher vos données."), "discret"),
            rangee(self.mdp, case_afficher(self.mdp)), self.etat,
            rangee(None, self.b_ouvrir, None),
            rangee(None, bouton(tr("Mot de passe oublié ? Utiliser la clé de secours"), lambda: self._mode(1), lien=True),
                   None)))

        self.secours = numero(QLineEdit())
        self.secours.setPlaceholderText("XXXX-XXXX-XXXX-XXXX-XXXX-XXXX-XXXX")
        self.nouveau = NouveauMotDePasse(tr("Nouveau mot de passe (10 caractères au moins)"))
        self.etat_secours = etiquette("", retour_ligne=True)
        self.b_secours = bouton(tr("Choisir ce nouveau mot de passe"), self._essayer_secours, principal=True)
        self.addWidget(_Cadre(
            _centre(tr("Clé de secours"), "prixFiche"),
            etiquette(tr("Entrez la clé de secours notée lors de la création du mot de passe (les tirets et les "
                      "majuscules n'ont pas d'importance), puis choisissez un nouveau mot de passe. Vos données ne "
                      "changent pas."), "discret", retour_ligne=True),
            self.secours, self.nouveau, etiquette(AVERTISSEMENT, "petit", retour_ligne=True), self.etat_secours,
            rangee(bouton(revenir(), lambda: self._mode(0)), None, self.b_secours)))

        self._attente_fin = 0.0
        self.minuterie = QTimer(self)
        self.minuterie.setInterval(500)
        self.minuterie.timeout.connect(self._decompte)

    def _mode(self, index: int) -> None:
        self.setCurrentIndex(index)
        (self.mdp if index == 0 else self.secours).setFocus()

    def preparer(self) -> None:
        """Affiché : champs vides, attente éventuelle restante (même après un redémarrage)."""
        self.mdp.clear()
        self.secours.clear()
        self.nouveau.vider()
        self.etat.setText("")
        self.etat_secours.setText("")
        self._mode(0)
        try:
            attente = securite.attente_restante(securite.lire_config(self.dossier))
        except (OSError, ValueError):
            attente = 0
        if attente:
            self._attendre(attente, tr("Trop d'essais."))

    def _attendre(self, secondes: int, raison: str) -> None:
        self._raison = raison
        self._attente_fin = time.monotonic() + secondes
        self.minuterie.start()
        self._decompte()

    def _decompte(self) -> None:
        reste = int(self._attente_fin - time.monotonic() + 0.999)
        bloque = reste > 0
        for b in (self.b_ouvrir, self.b_secours):
            b.setEnabled(not bloque)
        if bloque:
            texte = tr("{0} Nouvel essai possible dans {1} s.", self._raison, reste)
            for etiq in (self.etat, self.etat_secours):
                etiq.setText(texte)
                definir_niveau(etiq, "rouge")
        else:
            self.minuterie.stop()
            for etiq in (self.etat, self.etat_secours):
                if etiq.text().startswith(self._raison):
                    etiq.setText(tr("Vous pouvez réessayer."))
                    definir_niveau(etiq, "")

    def _echec(self, exc: Exception, etiq) -> None:
        if isinstance(exc, (securite.MotDePasseIncorrect, securite.TropDEssais)) and exc.attente:
            self._attendre(exc.attente, tr("Incorrect.") if isinstance(exc, securite.MotDePasseIncorrect) else
                           tr("Trop d'essais."))
        elif isinstance(exc, securite.MotDePasseIncorrect):
            etiq.setText(tr("Incorrect. Vérifiez les majuscules et la langue du clavier."))
            definir_niveau(etiq, "rouge")
        else:
            etiq.setText(tr("Le fichier de sécurité est illisible ({0}). Vos données ne sont pas modifiées.",
                            type(exc).__name__))
            definir_niveau(etiq, "rouge")

    def _essayer(self) -> None:
        if not self.b_ouvrir.isEnabled() or not self.mdp.text():
            return
        self.etat.setText(tr("Vérification…"))
        definir_niveau(self.etat, "")
        self.b_ouvrir.setEnabled(False)          # Entrée appuyée une seconde fois : ignorée pendant l'affichage
        afficher_maintenant()
        self.b_ouvrir.setEnabled(True)
        try:
            coffre = securite.deverrouiller(self.dossier, self.mdp.text())
        except Exception as exc:  # noqa: BLE001 - mot de passe faux, attente, fichier abîmé
            self.mdp.selectAll()
            self._echec(exc, self.etat)
            return
        self.mdp.clear()
        self.etat.setText("")
        self.deverrouille.emit(coffre)

    def _essayer_secours(self) -> None:
        if not self.b_secours.isEnabled():
            return
        probleme = self.nouveau.erreur()
        if probleme:
            self.etat_secours.setText(probleme)
            definir_niveau(self.etat_secours, "rouge")
            return
        try:
            coffre = securite.deverrouiller_secours(self.dossier, self.secours.text())
        except Exception as exc:  # noqa: BLE001
            self._echec(exc, self.etat_secours)
            return
        securite.changer_mot_de_passe(self.dossier, coffre, self.nouveau.mdp.text())
        self.secours.clear()
        self.nouveau.vider()
        self.deverrouille.emit(coffre)
