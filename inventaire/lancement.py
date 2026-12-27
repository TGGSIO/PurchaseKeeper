"""Démarrage de l'appli : instance unique, sauvegarde automatique, fenêtre, services."""

from __future__ import annotations

import ctypes
import getpass
import os
import sys
import tempfile
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QLockFile, QProcess, QThreadPool, QTimer, Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from . import NOM_APPLI, VERSION, chemins, echanges, mac, mise_a_jour, reserve, securite
from .base import Base, sauvegarde_auto
from .langues import tr

NOM_INSTANCE = "PurchaseKeeper-" if mac.ICI else "InventaireDepenses-instance-"     # (nom court exigé sur Mac)


def _journal(texte: str) -> None:
    try:
        with open(chemins.dossier_base() / "journal.log", "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {texte}\n")
    except OSError:
        pass


def resume_erreur(type_, trace) -> str:
    """Erreur décrite SANS son message ni les valeurs en jeu (qui peuvent contenir des données : nom d'un achat,
    texte d'une facture, adresse...) : seulement le type d'erreur et les endroits du programme concernés."""
    lieux = [f"{Path(f.filename).name}:{f.lineno} ({f.name})" for f in traceback.extract_tb(trace)][-6:]
    return f"{type_.__name__} — " + " <- ".join(reversed(lieux))


def _erreur_imprevue(type_, valeur, trace) -> None:
    """Une erreur non prévue est notée dans le journal et signalée par un message dans l'appli
    (jamais une fenêtre séparée), au lieu de disparaître en silence. Ni le journal ni le message ne
    contiennent de données."""
    from .achats import CopieImpossible
    from .securite import Verrouille
    if issubclass(type_, Verrouille):
        return              # une tâche s'est terminée pendant le verrouillage : elle sera refaite plus tard
    if issubclass(type_, CopieImpossible):
        from .ui.hote import message
        message(str(valeur), "rouge", duree=15000)
        return
    _journal(resume_erreur(type_, trace))
    from .ui.hote import message
    message(tr("Une erreur inattendue s'est produite ({0}). L'appli continue de fonctionner ; l'endroit du "
               "problème est noté dans {1}.", type_.__name__, chemins.dossier_base() / 'journal.log'), "rouge")


def _message_au_prochain_demarrage(texte: str, niveau: str = "info") -> None:
    """Message affiché dans l'appli au prochain démarrage (après une restauration, par exemple)."""
    config = chemins.lire_config()
    config["message_demarrage"] = {"texte": texte, "niveau": niveau}
    chemins.ecrire_config(config)


class FenetreErreur(QMainWindow):
    """Seule fenêtre de l'appli quand la base ne peut pas être ouverte : le message, « Quitter », et au besoin une
    autre issue (texte du bouton, action)."""

    def __init__(self, texte: str, autre: tuple | None = None):
        super().__init__()
        self.setWindowTitle(NOM_APPLI)
        self.resize(640, 260)
        label = QLabel(texte)
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        quitter = QPushButton(tr("Quitter"))
        quitter.clicked.connect(QApplication.instance().quit)
        centre = QWidget()
        disposition = QVBoxLayout(centre)
        disposition.setContentsMargins(24, 24, 24, 24)
        disposition.addWidget(label, 1)
        boutons = QHBoxLayout()
        boutons.addStretch(1)
        if autre:
            b = QPushButton(autre[0])
            b.clicked.connect(autre[1])
            boutons.addWidget(b)
        boutons.addWidget(quitter)
        disposition.addLayout(boutons)
        self.setCentralWidget(centre)


class InstanceUnique:
    """Une seule appli à la fois : la seconde demande à la première de se montrer, puis s'arrête.
    Le verrou est pris dès le lancement, avant que la première sache répondre : deux clics rapprochés ouvraient sinon
    deux applis sur la même base."""

    def __init__(self):
        utilisateur = "".join(c for c in getpass.getuser() if c.isalnum())
        suffixe = "".join(c for c in os.environ.get(chemins.VAR_DOSSIER_TEST, "") if c.isalnum())[-24:]
        self.nom = NOM_INSTANCE + utilisateur + suffixe
        self.serveur: QLocalServer | None = None
        self.verrou = QLockFile(str(Path(tempfile.gettempdir()) / f"{self.nom}.lock"))
        self.verrou.setStaleLockTime(0)            # (un verrou laissé par une appli arrêtée net est reconnu quand même)

    def deja_lancee(self) -> bool:
        for _ in range(20):                        # l'autre est en train de s'ouvrir ou de se fermer : 3 s au plus
            if self._appeler():
                return True
            if self.verrou.tryLock(150):
                return False
        return True

    def _appeler(self) -> bool:
        prise = QLocalSocket()
        prise.connectToServer(self.nom)
        if prise.waitForConnected(400):
            prise.write(b"montrer")
            prise.flush()
            prise.waitForBytesWritten(400)
            prise.disconnectFromServer()
            return True
        return False

    def ecouter(self, quand_appelee) -> None:
        QLocalServer.removeServer(self.nom)
        self.serveur = QLocalServer()
        self.serveur.newConnection.connect(lambda: (self.serveur.nextPendingConnection(), quand_appelee()))
        self.serveur.listen(self.nom)

    def ne_plus_repondre(self) -> None:
        if self.serveur is not None:
            self.serveur.close()
            self.serveur = None

    def fermer(self) -> None:
        self.ne_plus_repondre()
        self.verrou.unlock()


def _relancer(instance: InstanceUnique) -> None:
    """Redémarre l'appli (après un changement de dossier ou une restauration)."""
    instance.fermer()
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"     # le .exe relancé prépare ses propres fichiers
    if mac.ICI and mac.relancer((chemins.VAR_DOSSIER_TEST, "INVENTAIRE_LANGUE")):
        pass
    elif getattr(sys, "frozen", False):
        QProcess.startDetached(sys.executable, [])
    else:
        QProcess.startDetached(sys.executable, [str(Path(__file__).resolve().parent.parent / "main.py")])
    QApplication.instance().quit()


def _mettre_a_jour(exe: Path) -> None:
    """Tout est fermé : le nouveau fichier prend la place de l'appli, qui se relance. En cas d'échec, c'est l'ancienne
    version qui se rouvre. Rien ne doit être importé après le remplacement (l'appli lit ses modules dans son .exe)."""
    reussi = tr("Mise à jour terminée.")
    rate = tr("La mise à jour n'a pas pu s'installer. L'appli est restée comme avant.")
    QThreadPool.globalInstance().waitForDone(10000)          # plus personne ne lit dans l'ancien fichier
    try:
        mise_a_jour.remplacer(exe)
    except OSError as exc:
        _journal(f"Mise à jour impossible ({type(exc).__name__})")
        _message_au_prochain_demarrage(rate, "orange")
    else:
        _message_au_prochain_demarrage(reussi, "ok")
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    QProcess.startDetached(str(exe), [])


def principal(arguments: list[str]) -> int:
    reserve.installer()
    sys.excepthook = _erreur_imprevue
    if "--alerte" in arguments:
        from . import alerte_garantie
        return alerte_garantie.executer()
    try:
        # Sans cela, Windows regroupe l'appli avec « Python » dans la barre des tâches.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PurchaseKeeper")
    except (AttributeError, OSError):
        pass
    appli = QApplication(sys.argv[:1])
    appli.setApplicationName(NOM_APPLI)
    appli.setApplicationDisplayName(NOM_APPLI)
    appli.setApplicationVersion(VERSION)
    appli.setQuitOnLastWindowClosed(False)

    autotest = "--autotest" in arguments
    if autotest:
        # L'essai automatique n'écrit jamais dans le vrai coffre de mots de passe de Windows.
        from . import coffre
        coffre.utiliser_coffre_en_memoire()
    instance = InstanceUnique()
    if not autotest and instance.deja_lancee():
        return 0

    absent = chemins.dossier_absent()
    if absent is not None:
        # Sans ce message, l'appli s'ouvrait vide, dans un autre dossier, comme si tout avait été perdu.
        def dossier_habituel() -> None:
            chemins.definir_dossier_donnees(None)
            _relancer(instance)

        erreur = FenetreErreur(tr("Le dossier de vos données n'est pas accessible :\n{0}\n\nVos données ne sont pas "
                                  "perdues : branchez le disque, puis rouvrez l'appli.", absent),
                               (tr("Utiliser le dossier habituel"), dossier_habituel))
        erreur.show()
        appli.exec()
        return 1

    # Copies déchiffrées laissées par une session interrompue (coupure de courant...) : supprimées.
    securite.nettoyer_temporaires(tous_les_processus=True)

    # Sauvegarde automatique de la base à chaque démarrage (les 14 dernières sont gardées). Base chiffrée :
    # la sauvegarde l'est aussi ; son intégrité est vérifiée dès que la clé est disponible (déverrouillage).
    derniere_sauvegarde = None
    try:
        derniere_sauvegarde = sauvegarde_auto(chemins.chemin_base(), chemins.dossier_donnees() / "sauvegardes")
    except Exception as exc:  # noqa: BLE001 - une sauvegarde ratée ne doit pas empêcher de démarrer
        _journal(f"Sauvegarde automatique impossible ({type(exc).__name__})")

    dossier = chemins.dossier_donnees()
    if autotest and not securite.configure(dossier):
        # Essai automatique du .exe (dossier de test) : coffre créé avec un mot de passe d'essai.
        from . import autotest as essai
        essai.creer_coffre_essai(dossier)
    securisee = securite.configure(dossier)
    try:
        # Sécurité active : la base reste fermée jusqu'au mot de passe (écran de verrouillage dans la fenêtre).
        db = Base(chemins.chemin_base(), ouvrir=False)
        if not securisee and chemins.chemin_base().is_file() and securite.est_chiffre(chemins.chemin_base()):
            raise RuntimeError("base chiffrée mais fichier « securite.json » absent")
    except Exception as exc:  # noqa: BLE001
        _journal(f"Ouverture de la base impossible ({type(exc).__name__})")
        erreur = FenetreErreur(tr("La base de données ne peut pas être ouverte :\n{0}\n\nDossier : {1}\nUne "
                                  "copie récente se trouve dans le sous-dossier « sauvegardes ».", exc,
                                  chemins.dossier_donnees()))
        erreur.show()
        appli.exec()
        return 1

    # Imports tardifs : l'interface n'est chargée qu'une fois la base ouverte.
    from .ui import theme
    from .ui.contexte import Contexte
    from .ui.fenetre import Fenetre, icone_appli
    from .ui.ia import ServiceIA
    from .ui.maj import ServiceMaj
    from .ui.traitement import TraitementFactures
    from .ui.veille import Veille

    # Le thème est connu avant le déverrouillage (réglage sans donnée, gardé dans config.json).
    theme.appliquer(appli, chemins.lire_config().get("theme", "sombre"))
    appli.setWindowIcon(icone_appli())
    ctx = Contexte(db)
    ctx.ia = ServiceIA(ctx)
    ctx.traitement = TraitementFactures(ctx)
    ctx.maj = ServiceMaj(ctx)
    ctx.veille = Veille(ctx)
    fenetre = Fenetre(ctx)
    premier_deverrouillage = [True]

    def deverrouillee() -> None:
        """Après le mot de passe : thème, messages en attente, vérification de la sauvegarde."""
        theme_choisi = db.param("theme", "sombre")
        theme.appliquer(appli, theme_choisi)
        config = chemins.lire_config()
        if config.get("theme") != theme_choisi:
            config["theme"] = theme_choisi
            chemins.ecrire_config(config)
        fenetre.appliquer_reglages()
        if premier_deverrouillage[0]:
            premier_deverrouillage[0] = False
            if "--demo" in arguments and os.environ.get(chemins.VAR_DOSSIER_TEST):
                from . import demo
                demo.remplir(db)
                ctx.modifie.emit()
            if "message_demarrage" in config:                 # message laissé par une restauration
                attente = config.pop("message_demarrage")
                chemins.ecrire_config(config)
                fenetre.hote.message(attente.get("texte", ""), attente.get("niveau", "info"), duree=15000)
            verifier_sauvegarde_du_jour()
            if not autotest:
                ctx.maj.au_demarrage()
                QTimer.singleShot(3000, ctx.veille.demarrer)

    def verifier_sauvegarde_du_jour() -> None:
        from .base import verifier_sauvegarde
        c = securite.coffre()
        if derniere_sauvegarde is None or c is None or not securite.est_chiffre(derniere_sauvegarde):
            return
        if verifier_sauvegarde(derniere_sauvegarde, c):
            fenetre.hote.message(tr("Sauvegarde automatique du jour faite et vérifiée : elle est chiffrée et "
                                 "s'ouvre correctement."), "ok")
        else:
            _journal(tr("Sauvegarde automatique : vérification échouée"))
            fenetre.hote.message(tr("La sauvegarde automatique du jour n'a pas passé la vérification. Faites une "
                                 "sauvegarde complète dans Réglages > Données."), "rouge", duree=20000)

    def verrouillee() -> None:
        ctx.ia.annuler()

    ctx.deverrouillage.connect(deverrouillee)
    ctx.verrouillage.connect(verrouillee)

    def restaurer(chemin: str, secret: str = "") -> None:
        from .ui.hote import message
        try:
            echanges.verifier_zip(chemin, secret or None)
        except echanges.SecretRequis:
            message(tr("Restauration impossible : cette sauvegarde est chiffrée, il faut son mot de passe."), "rouge")
            return
        except securite.MotDePasseIncorrect:
            message(tr("Restauration impossible : mot de passe ou clé de secours incorrect pour cette sauvegarde."),
                    "rouge")
            return
        except echanges.SauvegardeInvalide as exc:
            message(tr("Restauration impossible : {0}", exc), "rouge")
            return
        verrouillee()
        db.fermer()
        try:
            ancien = echanges.restaurer_zip(chemin, secret or None)
            _message_au_prochain_demarrage(tr("Restauration terminée : les données ont été restaurées. Les "
                                              "anciennes sont dans : {0}", ancien), "ok")
        except Exception as exc:  # noqa: BLE001
            _journal(tr("Restauration impossible ({0})", type(exc).__name__))
            _message_au_prochain_demarrage(tr("La restauration a échoué ({0}) : rien n'a été remplacé.",
                                              type(exc).__name__), "rouge")
        securite.verrouiller()
        _relancer(instance)

    from . import corbeille
    corbeille.vider()                                 # fichiers supprimés lors de la dernière session
    ctx.redemarrer.connect(lambda: (db.fermer(), securite.verrouiller(), _relancer(instance)))
    ctx.restaurer.connect(restaurer)
    a_mettre_a_jour = []

    def fermer_pour_mise_a_jour() -> None:
        a_mettre_a_jour.append(Path(sys.executable))
        db.fermer()                                   # derniers changements écrits (chiffrés)
        securite.verrouiller()
        instance.fermer()
        appli.quit()

    ctx.maj.pret.connect(fermer_pour_mise_a_jour)
    if db.ouverte:                                    # (sans sécurité : ne se produit plus qu'en tests)
        deverrouillee()

    if autotest:
        sortie = Path(arguments[arguments.index("--autotest") + 1])

        def essayer() -> None:
            code_essai = 3                            # une erreur imprévue arrête l'essai au lieu de le laisser ouvert
            try:
                from . import autotest as essai
                code_essai = essai.lancer(appli, ctx, fenetre, sortie)
            finally:
                appli.exit(code_essai)

        QTimer.singleShot(300, essayer)
        code = appli.exec()
        ctx.ia.annuler()
        QThreadPool.globalInstance().waitForDone(5000)      # une tâche de fond ne doit pas finir après l'appli
        db.fermer()
        securite.verrouiller()
        return code

    if getattr(sys, "frozen", False):                 # restes d'une mise à jour
        mise_a_jour.effacer(mise_a_jour.nouveau(Path(sys.executable)))
        QTimer.singleShot(15000, lambda: mise_a_jour.effacer(mise_a_jour.ancien(Path(sys.executable))))
    instance.ecouter(fenetre.montrer)
    fenetre.show()
    # Pendant que l'on tape son mot de passe : de quoi lire les factures, sans jamais faire attendre.
    QTimer.singleShot(700, lambda: ctx.en_fond(lambda: reserve.sortir(en_avance=True)))
    code = appli.exec()
    reserve.arreter()
    instance.ne_plus_repondre()       # rouverte aussitôt, l'appli attend la fin de l'enregistrement
    ctx.ia.annuler()                  # une tâche d'IA en cours aussi (rien n'avait encore été enregistré)
    try:
        db.fermer()                   # derniers changements écrits (chiffrés)
    except Exception as exc:  # noqa: BLE001 - disque plein ou débranché
        _journal(f"Enregistrement impossible à la fermeture ({type(exc).__name__})")
    securite.verrouiller()            # clé effacée, copies déchiffrées temporaires supprimées
    if a_mettre_a_jour:
        _mettre_a_jour(a_mettre_a_jour[0])
    instance.fermer()
    return code
