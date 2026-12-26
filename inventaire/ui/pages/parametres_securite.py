"""Paramètres > Sécurité : mot de passe, clé de secours, verrouillage automatique, anciennes copies en clair."""

from __future__ import annotations

from PySide6.QtWidgets import QWidget

from ... import chemins, migration_securite, securite
from ..composants import ChampChoix, bouton, colonne, confirmer, definir_niveau, etiquette, rangee
from ..controles import Groupe, Interrupteur, Repli
from ..verrou import AVERTISSEMENT, CleSecours, NouveauMotDePasse, case_afficher, champ_mot_de_passe
from ...langues import tr
from ...outils import decimal


def taille_lisible(octets: int) -> str:
    if octets >= 1_048_576:
        return tr("{0} Mo", decimal(octets / 1_048_576, ".1f"))
    return tr("{0} Ko", max(1, octets // 1024))


class CarteSecurite(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx, self.db = ctx, ctx.db
        self._chargement = False
        self.etat_general = etiquette("", "petit", retour_ligne=True)

        # Mot de passe
        self.ancien = champ_mot_de_passe(tr("Mot de passe actuel"))
        self.nouveau = NouveauMotDePasse(tr("Nouveau mot de passe (10 caractères au moins)"))
        self.etat_mdp = etiquette("", retour_ligne=True)
        formulaire = QWidget()
        formulaire.setLayout(colonne(
            rangee(self.ancien, case_afficher(self.ancien)), self.nouveau, self.etat_mdp,
            etiquette(tr("Vos données ne sont pas modifiées : seule la clé qui les protège est rechiffrée. "
                      "La clé de secours reste valable."), "aide", retour_ligne=True),
            rangee(None, bouton(tr("Changer le mot de passe"), self._changer_mot_de_passe)), espace=10))
        formulaire.layout().setContentsMargins(4, 4, 0, 6)
        self.bloc_mdp = Repli(tr("Changer le mot de passe"), formulaire)
        self.bloc_mdp.layout().setContentsMargins(0, 0, 0, 0)

        # Verrouillage
        from ..fenetre import Inactivite
        self.delai = ChampChoix([(str(m), libelle) for m, libelle in Inactivite.CHOIX])
        self.delai.currentIndexChanged.connect(self._changer_delai)
        self.zone = Interrupteur(tr("Verrouiller quand je ferme la fenêtre et que l'appli reste dans la zone de notification"))
        self.zone.setParent(self)
        self.zone.toggled.connect(self._changer_zone)
        self.zone.hide()                # simplification 2026-12 : plus d'icône près de l'horloge
        self.b_verrouiller = bouton(tr("Verrouiller maintenant"), self._verrouiller_maintenant)

        # Clé de secours
        self.cle_secours = CleSecours()
        self.cle_secours.setVisible(False)
        self.cle_secours.notee.connect(lambda oui: self.cle_secours.setVisible(not oui))
        self.b_secours = bouton(tr("Créer une nouvelle clé de secours…"), self._nouvelle_cle)

        self.groupe = Groupe(tr("Sécurité"))
        self.groupe.addRow(tr("Verrouiller automatiquement après"), self.delai, aide=tr("Sans clavier ni souris"))
        self.groupe.addRow(tr("Verrouillage"), self.b_verrouiller,
                           aide=tr("Verrouillée, l'appli n'affiche plus rien jusqu'au mot de passe"))
        self.groupe.addRow(tr("Clé de secours"), self.b_secours,
                           aide=tr("Perdue, ou peut-être vue par quelqu'un ? L'ancienne ne marchera plus"))
        self.groupe.addRow("", self.cle_secours)
        self.groupe.addRow("", self.bloc_mdp)

        # Anciennes copies non chiffrées. Simplification 2026-12 : ce bloc (qui supprime des fichiers du dossier des
        # données) n'est plus affiché. Les copies restent sur le disque, rien n'est supprimé.
        self.copies = etiquette("", retour_ligne=True)
        self.b_supprimer = bouton(tr("Supprimer ces copies non chiffrées…"), self._supprimer_copies, danger=True)
        self.bloc_copies = QWidget(self)
        self.bloc_copies.setLayout(colonne(etiquette(tr("Anciennes copies non chiffrées"), "sousTitre"), self.copies,
                                           rangee(None, self.b_supprimer), espace=8))
        self.bloc_copies.hide()
        avertissement = etiquette(AVERTISSEMENT, "aide", retour_ligne=True)
        for note in (self.etat_general, avertissement):
            note.setContentsMargins(16, 0, 16, 0)
        self.setLayout(colonne(self.groupe, self.etat_general, avertissement, espace=8))

    # --- affichage ------------------------------------------------------------------------

    def rafraichir(self) -> None:
        actif = securite.coffre() is not None
        self._chargement = True
        if actif:
            self.etat_general.setText(tr("Mot de passe activé : la base, les factures, les photos, les documents, "
                                      "les pièces jointes, les caches et les sauvegardes sont chiffrés sur le disque "
                                      "(AES-256)."))
            definir_niveau(self.etat_general, "ok")
        else:
            self.etat_general.setText(tr("Le mot de passe n'est pas activé."))
            definir_niveau(self.etat_general, "orange")
        self.groupe.setVisible(actif)
        self.delai.definir(str(int(self.db.param_nombre("verrou_minutes", 15))))
        self.zone.setChecked(self.db.param_oui("verrou_zone_notification", False))
        self._chargement = False

    def _afficher_copies(self) -> None:
        trouvees = migration_securite.anciennes_copies(chemins.dossier_donnees())
        self._copies = [p for p, _, _ in trouvees]
        if not trouvees:
            self.copies.setText(tr("Aucune copie non chiffrée de vos données dans le dossier de l'appli."))
            definir_niveau(self.copies, "ok")
        else:
            lignes = [f"• {p.name} : {description} ({taille_lisible(taille)})" for p, description, taille in trouvees]
            self.copies.setText(tr("{0} élément{1} encore lisible{2} sans mot de passe :\n", len(trouvees),
                                   's' if len(trouvees) > 1 else '', 's' if len(trouvees) > 1 else '') + "\n".join(lignes))
            definir_niveau(self.copies, "orange")
        self.b_supprimer.setVisible(bool(trouvees))

    # --- actions --------------------------------------------------------------------------

    def _changer_mot_de_passe(self) -> None:
        dossier = chemins.dossier_donnees()

        def dire(texte: str, niveau: str) -> None:
            self.etat_mdp.setText(texte)
            definir_niveau(self.etat_mdp, niveau)

        probleme = self.nouveau.erreur()
        if probleme:
            dire(probleme, "rouge")
            return
        try:
            verifie = securite.deverrouiller(dossier, self.ancien.text())
        except securite.TropDEssais as exc:
            dire(tr("Trop d'essais : réessayez dans {0} s.", exc.attente), "rouge")
            return
        except securite.MotDePasseIncorrect:
            dire(tr("Le mot de passe actuel est incorrect."), "rouge")
            return
        verifie.oublier()
        securite.changer_mot_de_passe(dossier, securite.coffre(), self.nouveau.mdp.text())
        self.ancien.clear()
        self.nouveau.vider()
        dire(tr("Mot de passe changé. Il sera demandé au prochain déverrouillage."), "ok")

    def _changer_delai(self) -> None:
        if not self._chargement:
            self.db.definir_param("verrou_minutes", self.delai.valeur())

    def _changer_zone(self, actif: bool) -> None:
        if not self._chargement:
            self.db.definir_param("verrou_zone_notification", actif)

    def _verrouiller_maintenant(self) -> None:
        if self.ctx.fenetre is not None:
            self.ctx.fenetre.verrouiller()

    def _nouvelle_cle(self) -> None:
        if not confirmer(self, tr("Nouvelle clé de secours"), tr("L'ancienne clé de secours ne marchera plus. Continuer ?"),
                         tr("Créer la nouvelle clé")):
            return
        cle = securite.changer_cle_secours(chemins.dossier_donnees(), securite.coffre())
        self.cle_secours.definir(cle)
        self.cle_secours.setVisible(True)

    def _supprimer_copies(self) -> None:
        if not self._copies:
            return
        liste = "\n".join(f"• {p.name}" for p in self._copies)
        if not confirmer(self, tr("Supprimer les copies non chiffrées"),
                         tr("Ces éléments seront supprimés définitivement :\n{0}\n\nVos données chiffrées ne "
                            "sont pas touchées. Faites-le seulement après avoir vérifié que l'appli "
                            "s'ouvre bien avec votre mot de passe.", liste), tr("Supprimer définitivement")):
            return
        nombre = migration_securite.supprimer(self._copies)
        self._afficher_copies()
        from ..hote import message
        message(tr("{0} copie{1} non chiffrée{2} supprimée{3}.", nombre, 's' if nombre > 1 else '',
                   's' if nombre > 1 else '', 's' if nombre > 1 else ''), "ok")
