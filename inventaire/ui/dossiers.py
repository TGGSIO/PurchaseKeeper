"""Les deux dossiers PDF : le panneau « Dossier pour l'assurance », et la création du PDF (assurance ou panne).

Le PDF se fabrique en tâche de fond : l'appli reste utilisable, puis il s'ouvre dans la visionneuse.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLineEdit, QWidget

from .. import achats, dossiers_pdf
from ..langues import tr
from ..outils import date_fr, euro, nom_fichier_sur, pluriel, sans_accents
from . import theme
from .composants import (Liste, Rendu, bouton, carte_liste, colonne, definir_niveau, etiquette, informer, rangee,
                         zone_defilante)
from .controles import ChampRecherche, Groupe, Interrupteur, Segments, icone_categorie
from .hote import Panneau, message

RECHERCHE_DES = 10                         # nombre d'objets à partir duquel la recherche sert


def demander_emplacement(titre: str, nom: str) -> Path | None:
    from .choix_fichier import choisir_enregistrement, documents
    return choisir_enregistrement(titre, documents() / nom_fichier_sur(nom), (".pdf",))


def creer(ctx, titre: str, fabriquer, chemin: Path, protege: bool = False, quand_fini=None) -> None:
    """`fabriquer()` renvoie le PDF, sans toucher à la base. `quand_fini(reussi)` est appelé avant l'ouverture."""
    theme.charger_police_pdf()                 # dans le fil principal ; sans elle, le PDF serait écrit en Segoe UI

    def travail():
        resultat = fabriquer()
        dossiers_pdf.ecrire(resultat, chemin)
        return resultat

    def fini(resultat):
        if not ctx.db.ouverte:             # verrouillée entre-temps : rien ne doit s'afficher
            return
        if quand_fini:
            quand_fini(True)
        from .fichiers import afficher_dans_le_dossier, voir_fichier
        if not protege:
            voir_fichier(chemin, titre)
        else:                              # il ne s'ouvre qu'avec son mot de passe : on dit seulement où il est
            message(tr("Dossier créé : {0}", pluriel(resultat.pages, "page")), "ok",
                    (tr("Afficher dans le dossier"), lambda: afficher_dans_le_dossier(chemin)))
        if resultat.illisibles:
            message(tr("Illisible et non ajouté : {0}", pluriel(resultat.illisibles, "facture")), "orange")

    def echec(erreur):
        if not ctx.db.ouverte:
            return
        if quand_fini:
            quand_fini(False)
        informer(ctx.fenetre, tr("Création impossible"), erreur, erreur=True)
    ctx.en_fond(travail, fini, echec)


class PanneauManques(Panneau):
    """Objets auxquels il manque quelque chose. Un clic ouvre la fiche pour le compléter."""

    def __init__(self, parent: QWidget, ctx, titre: str, cle: str):
        super().__init__(parent)
        self.ctx, self.db, self.cle = ctx, ctx.db, cle
        self.setWindowTitle(titre)
        self.setMinimumWidth(560)
        self.liste = Liste([tr("Nom")])
        self.liste.active.connect(self._ouvrir)
        self.fini = etiquette(tr("Tout est complété."), "discret")
        self.carte = carte_liste(self.liste)
        contenu = QWidget()
        contenu.setLayout(colonne(self.carte, self.fini, None, espace=12))
        contenu.layout().setContentsMargins(22, 0, 22, 22)
        self.setLayout(colonne(zone_defilante(contenu), espace=0))
        self.rafraichir()
        ctx.modifie.connect(self.rafraichir)

    def rafraichir(self) -> None:
        if not self.db.ouverte:
            return
        restants = dossiers_pdf.manques(self.db, achats.possedes(self.db))[self.cle]
        self.liste.remplir([(a["id"], [a["nom"]]) for a in restants],
                           {a["id"]: Rendu(icone_categorie(a["categorie"]), a["nom"], _provenance(a), euro(a["prix_ttc"]))
                            for a in restants})
        self.carte.setVisible(bool(restants))
        self.fini.setVisible(not restants)
        QTimer.singleShot(0, self.ajuster)

    def _ouvrir(self, achat_id: int) -> None:
        from .dialogues import modifier_achat
        modifier_achat(self, self.ctx, achat_id)


def _provenance(achat) -> str:
    return ", ".join(x for x in (achat["magasin"], date_fr(achat["date_achat"]) if achat["date_achat"] else "") if x)


class PanneauAssurance(Panneau):
    """« Dossier pour l'assurance » : tous les objets, ou seulement ceux qui ont été volés ou abîmés."""

    def __init__(self, parent: QWidget, ctx):
        super().__init__(parent)
        self.ctx, self.db = ctx, ctx.db
        self.setWindowTitle(tr("Dossier pour l'assurance"))
        self.setMinimumWidth(620)
        self._tous: list = []
        self._choisis: set[int] = set()
        self._lignes: dict[int, tuple[QWidget, str]] = {}
        self._en_cours = False

        self.bascule = Segments(tr("Tout ce que j'ai"), tr("Choisir"))
        self.b_tout, self.b_choisir = self.bascule.boutons
        self.b_tout.setChecked(True)
        for b in (self.b_tout, self.b_choisir):
            b.clicked.connect(self._changer_choix)
        self.recherche = ChampRecherche(tr("Rechercher un objet"))
        self.recherche.champ.textChanged.connect(self._filtrer)
        self.zone_objets = QWidget()
        self.zone_objets.setLayout(colonne(self.recherche, espace=12))
        self.objets: Groupe | None = None
        self.zone_objets.hide()

        self.photos, self.factures = Interrupteur(), Interrupteur()
        self.aide_photos, self.aide_factures = etiquette("", "aide"), etiquette("", "aide")
        self.photos.setAccessibleName(tr("Photos"))
        self.factures.setAccessibleName(tr("Factures entières, à la fin"))
        self.photos.setChecked(True)
        self.factures.setChecked(True)
        self.identite = QLineEdit(self.db.param("assurance_identite") or self.db.param("mon_nom"))
        self.identite.setPlaceholderText(tr("facultatif"))
        dedans = Groupe(tr("Dans le dossier"))
        dedans.addRow(tr("Photos"), self.photos, aide=self.aide_photos)
        dedans.addRow(tr("Factures entières, à la fin"), self.factures, aide=self.aide_factures)
        dedans.addRow(tr("Nom et contrat"), self.identite)

        self.manques = Groupe(tr("À compléter si vous pouvez"))
        self.lignes_manques = {}
        for cle in ("facture", "photo", "serie"):
            texte = etiquette("")
            ligne = self.manques.addRow(rangee(texte, None, bouton(tr("Voir"), lambda c=cle: self._voir(c), court=True)))
            self.lignes_manques[cle] = (ligne, texte)

        from .verrou import NouveauMotDePasse
        self.proteger = Interrupteur()
        self.proteger.setAccessibleName(tr("Protéger par un mot de passe"))
        self.nouveau = NouveauMotDePasse(tr("Mot de passe du dossier (10 caractères au moins)"))
        self.nouveau.hide()
        self.proteger.toggled.connect(self._montrer_mot_de_passe)
        for champ in (self.nouveau.mdp, self.nouveau.confirmation):
            champ.textChanged.connect(lambda _: self._compter())       # efface une erreur précédente
        protection = Groupe()
        protection.addRow(tr("Protéger par un mot de passe"), self.proteger,
                          aide=tr("Sans mot de passe, toute personne qui a le fichier peut le lire"))

        contenu = QWidget()
        contenu.setLayout(colonne(
            etiquette(tr("Un seul PDF avec vos objets, leurs prix, photos, numéros de série et factures. À garder aussi "
                         "ailleurs que chez vous."), "discret", retour_ligne=True),
            rangee(None, self.bascule, None), self.zone_objets, dedans, self.manques, protection, self.nouveau, None,
            espace=16))
        contenu.layout().setContentsMargins(22, 0, 22, 14)
        self.resume = etiquette("", niveau="gris", retour_ligne=True)
        self.b_annuler = bouton(tr("Annuler"), self.reject)
        self.b_creer = bouton(tr("Créer le PDF…"), self._creer, principal=True)
        boutons = rangee(self.resume, self.b_annuler, self.b_creer)
        boutons.setStretch(0, 1)
        boutons.setContentsMargins(22, 0, 22, 18)
        self.zone = zone_defilante(contenu)
        self.setLayout(colonne(self.zone, boutons, espace=10))
        self.layout().setStretch(0, 1)
        self.rafraichir()
        ctx.modifie.connect(self.rafraichir)

    # --- contenu --------------------------------------------------------------------------

    def rafraichir(self) -> None:
        """Les données ont changé (une fiche complétée depuis « Voir ») : le choix en cours est gardé."""
        if not self.db.ouverte:
            return
        self._tous = achats.possedes(self.db)
        self._manques = {cle: {a["id"] for a in liste}
                         for cle, liste in dossiers_pdf.manques(self.db, self._tous).items()}
        self._choisis &= {a["id"] for a in self._tous}
        if self.objets is not None:
            self._construire_liste()
        self._compter()

    def _pris(self) -> list:
        return [a for a in self._tous if a["id"] in self._choisis] if self.b_choisir.isChecked() else list(self._tous)

    def _changer_choix(self) -> None:
        choisir = self.b_choisir.isChecked()
        if choisir and self.objets is None:
            self._construire_liste()
        self.zone_objets.setVisible(choisir)
        self._compter()

    def _construire_liste(self) -> None:
        if self.objets is not None:
            self.zone_objets.layout().removeWidget(self.objets)
            self.objets.hide()
            self.objets.deleteLater()
        self.objets, self._lignes = Groupe(), {}
        for a in self._tous:
            case = Interrupteur()
            case.setAccessibleName(a["nom"])
            case.setChecked(a["id"] in self._choisis)
            case.toggled.connect(lambda oui, i=a["id"]: self._choisir(i, oui))
            ligne = self.objets.addRow(a["nom"], rangee(etiquette(euro(a["prix_ttc"])), case, espace=16), aide=_provenance(a))
            texte = " ".join(str(a[c] or "") for c in ("nom", "marque", "modele", "numero_serie", "magasin"))
            self._lignes[a["id"]] = (ligne, sans_accents(texte).lower())
        self.zone_objets.layout().addWidget(self.objets)
        self.recherche.setVisible(len(self._tous) >= RECHERCHE_DES)
        self._filtrer()

    def _filtrer(self) -> None:
        mots = sans_accents(self.recherche.champ.text()).lower().split()
        for ligne, texte in self._lignes.values():
            ligne.setVisible(all(m in texte for m in mots))
        if self.objets is not None:
            self.objets.setVisible(any(all(m in t for m in mots) for _, t in self._lignes.values()))

    def _choisir(self, achat_id: int, oui: bool) -> None:
        (self._choisis.add if oui else self._choisis.discard)(achat_id)
        self._compter()

    def _compter(self) -> None:
        pris = self._pris()
        idents, total = {a["id"] for a in pris}, len(pris)
        for cle, aide in (("photo", self.aide_photos), ("facture", self.aide_factures)):
            aide.setText(tr("{0} sur {1}", pluriel(total - len(self._manques[cle] & idents), "objet"), total))
        textes = {"facture": tr("{0} sans facture", pluriel(len(self._manques["facture"]), "objet")),
                  "photo": tr("{0} sans photo", pluriel(len(self._manques["photo"]), "objet")),
                  "serie": tr("{0} sans numéro de série", pluriel(len(self._manques["serie"]), "objet"))}
        for cle, (ligne, texte) in self.lignes_manques.items():
            texte.setText(textes[cle])
            ligne.setVisible(bool(self._manques[cle]))
        self.manques.setVisible(any(self._manques.values()) and not self.b_choisir.isChecked())
        if not self._en_cours:
            self._dire(f'{pluriel(total, "objet")}, {euro(sum(a["prix_ttc"] or 0 for a in pris))}')
        self.b_creer.setEnabled(bool(pris) and not self._en_cours)
        QTimer.singleShot(0, self.ajuster)              # une fois les blocs montrés ou cachés pris en compte par Qt

    def _dire(self, texte: str, niveau: str = "gris") -> None:
        self.resume.setText(texte)
        definir_niveau(self.resume, niveau)

    def _montrer_mot_de_passe(self, oui: bool) -> None:
        self.nouveau.setVisible(oui)
        self._compter()

        def montrer() -> None:
            if self.ouvert() and self.db.ouverte:
                self.ajuster()
                if oui:                                 # petite fenêtre : les champs peuvent être plus bas
                    self.zone.verticalScrollBar().setValue(self.zone.verticalScrollBar().maximum())
                    self.nouveau.mdp.setFocus()
        QTimer.singleShot(0, montrer)

    def _voir(self, cle: str) -> None:
        titres = {"facture": tr("Objets sans facture"), "photo": tr("Objets sans photo"),
                  "serie": tr("Objets sans numéro de série")}
        PanneauManques(self, self.ctx, titres[cle], cle).ouvrir()

    # --- création -------------------------------------------------------------------------

    def _probleme(self) -> str:
        if not self.proteger.isChecked():
            return ""
        if len(dossiers_pdf.mot_de_passe_du_pdf(self.nouveau.mdp.text()).encode()) > dossiers_pdf.MOT_DE_PASSE_MAXI:
            return tr("Ce mot de passe est trop long pour un PDF ({0} caractères au plus).", dossiers_pdf.MOT_DE_PASSE_MAXI)
        return self.nouveau.erreur()

    def _creer(self) -> None:
        pris, probleme = self._pris(), self._probleme()
        if self._en_cours or not pris:
            return
        if probleme:
            self._dire(probleme, "rouge")
            return
        chemin = demander_emplacement(tr("Dossier pour l'assurance"), f"{tr('assurance')}_{date.today().isoformat()}.pdf")
        if chemin is None or not self.db.ouverte:
            return
        identite, mot_de_passe = self.identite.text().strip(), None
        if self.proteger.isChecked():
            mot_de_passe = self.nouveau.mdp.text()
        if identite != self.db.param("assurance_identite"):
            self.db.definir_param("assurance_identite", identite)
        contenu = dossiers_pdf.preparer(self.db, pris, self.photos.isChecked(), self.factures.isChecked())
        self._en_cours = True
        self.b_creer.setEnabled(False)
        self._dire(tr("Création du PDF…"))
        creer(self.ctx, tr("Dossier pour l'assurance"), lambda: dossiers_pdf.assurance(contenu, identite, mot_de_passe),
              chemin, bool(mot_de_passe), self._cree)

    def _cree(self, reussi: bool) -> None:
        self._en_cours = False
        if reussi and self.ouvert():
            self.accept()
        else:
            self._compter()
