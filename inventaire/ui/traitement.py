"""Traitement des factures déposées : lecture (en fond), puis création automatique ou file « À vérifier ».

Les fichiers sont lus l'un après l'autre (barre de progression en haut de l'appli). Pour chacun :
- mode automatique et tous les contrôles verts : l'achat est créé, avec un message « Achat créé :
  magasin, total » et les boutons « Voir », « Corriger », « Annuler » (10 secondes ; ensuite depuis la
  fiche de l'achat ou l'historique de la page Factures) ;
- sinon : rien n'est enregistré, la facture rejoint la file « À vérifier » et sa page de vérification
  s'ouvre (champs douteux en évidence).
Plusieurs fichiers : à la fin, un résumé « X créées automatiquement, Y à vérifier » avec la liste.
"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QProgressBar

from .. import achats, projets
from ..factures import automatique, commandes, decoupage, lecture, resume_commande
from ..ia import enrichissement
from ..ia.client import ollama_installe
from ..outils import pluriel
from .controles import Surface
from .composants import Tableau, bouton, colonne, etiquette, executer, rangee
from .hote import Panneau, hote, message
from ..langues import defaire, donnee, majuscule, tr


def _raison(exc: Exception) -> str:
    return str(exc) if isinstance(exc, achats.CopieImpossible) else f"{type(exc).__name__} : {exc}"


class BarreTraitement(Surface):
    def __init__(self):
        super().__init__()
        self.barre = QProgressBar()
        self.barre.setTextVisible(False)
        self.barre.setFixedWidth(160)
        self.texte = etiquette("", "petit", retour_ligne=True)
        self.setLayout(rangee(self.barre, self.texte, espace=14))
        self.layout().setStretch(1, 1)
        self.layout().setContentsMargins(16, 12, 16, 12)


class TraitementFactures(QObject):
    """Service partagé (ctx.traitement) : n'importe quelle page peut lui confier des fichiers."""

    progression = Signal(int, int, str)
    termine = Signal(list)                 # résultats : dicts {fichier, statut, resume, creation, attente_id, raisons}
    file_changee = Signal(int)             # nombre de factures « À vérifier »

    def __init__(self, ctx):
        super().__init__()
        self.ctx, self.db = ctx, ctx.db
        self._a_traiter: list[Path] = []
        self._resultats: list[dict] = []
        self._total = 0
        self._en_cours = False
        self.barre: BarreTraitement | None = None
        self.memoire: dict[int, tuple] = {}      # création -> (chemin, lecture, extraction, empreinte) pour « Corriger »
        self._a_enrichir: list[int] = []           # achats à compléter par l'IA, un à la fois
        self._enrichissement_en_cours = False
        self._absence_signalee = False
        self._captures: list[tuple] = []           # résumés de commande lus : traités ensemble à la fin du lot
        self._groupes: list[list[tuple]] = []
        self._en_pause = None                      # suite à reprendre au déverrouillage
        ctx.verrouillage.connect(self._verrouillee)
        ctx.deverrouillage.connect(self._reprendre)

    def en_cours(self) -> bool:
        return self._en_cours

    # --- verrouillage pendant une lecture ----------------------------------------------------

    def _attendre(self, suite) -> bool:
        """Appli verrouillée pendant une lecture : la suite attend le mot de passe, aucune facture n'est perdue."""
        if self.db.ouverte:
            return False
        self._en_pause = suite
        return True

    def _verrouillee(self) -> None:
        self.barre = None                          # effacée de l'écran avec tout le reste

    def _reprendre(self) -> None:
        suite, self._en_pause = self._en_pause, None
        if self._en_cours:
            self._montrer_barre()
        if suite is not None:
            suite()

    # --- dépôt ----------------------------------------------------------------------------

    def deposer(self, fichiers) -> int:
        """Ajoute des fichiers à traiter. Renvoie le nombre de fichiers acceptés (PDF, JPG, PNG)."""
        acceptes = [Path(f) for f in fichiers if Path(f).suffix.lower() in lecture.EXTENSIONS and Path(f).is_file()]
        if not acceptes:
            message(tr("Seuls les PDF, JPG et PNG sont acceptés comme factures."), "orange")
            return 0
        self._a_traiter.extend(acceptes)
        self._total += len(acceptes)
        if not self._en_cours:
            self._en_cours = True
            self._resultats = []
            self._montrer_barre()
            self._suivant()
        return len(acceptes)

    def _montrer_barre(self) -> None:
        h = hote()
        if h is not None and self.barre is None:
            self.barre = BarreTraitement()
            h.bandeau(self.barre)

    def _avancer(self, texte: str) -> None:
        fait = self._total - len(self._a_traiter) - 1
        self.progression.emit(max(0, fait), self._total, texte)
        if self.barre is not None:
            self.barre.barre.setRange(0, self._total)
            self.barre.barre.setValue(max(0, fait))
            self.barre.texte.setText(texte)

    def _suivant(self) -> None:
        if not self._a_traiter:
            if self._captures:                         # captures de commande : regroupées puis traitées ensemble
                self._traiter_captures()
                return
            self._fin()
            return
        chemin = self._a_traiter[0]
        rang = self._total - len(self._a_traiter) + 1
        self._avancer(tr("Lecture de « {0} » ({1} sur {2})… quelques secondes par page d'image", chemin.name, rang,
                         self._total))
        from .pages.factures import analyser
        self.ctx.en_fond(lambda c=chemin: analyser(c), self._lu, self._echec_lecture)

    def _echec_lecture(self, erreur: str) -> None:
        if self._attendre(lambda: self._echec_lecture(erreur)):
            return
        chemin = self._a_traiter.pop(0)
        self._resultats.append({"fichier": chemin.name, "statut": "erreur", "resume": tr("lecture impossible : {0}",
                                                                                         erreur)})
        self._suivant()

    def _lu(self, analyse: tuple) -> None:
        if self._attendre(lambda: self._lu(analyse)):
            return
        chemin, lu, extraction, empreinte = analyse
        self._a_traiter.pop(0)
        if resume_commande.est_resume(lu.texte):
            self._captures.append((chemin, lu, empreinte))  # attend les autres captures du même lot
            self._suivant()
            return
        try:
            decoupe = decoupage.decouper(lu.texte)
            if self._corriger_par_ia(chemin, lu, extraction, empreinte, decoupe):
                return                                      # l'IA relit les totaux ; la suite vient après elle
            self._resultats.append(self.decider(chemin, lu, extraction, empreinte, decoupe))
        except Exception as exc:  # noqa: BLE001 - une facture qui pose problème n'arrête pas les suivantes
            self._resultats.append({"fichier": chemin.name, "statut": "erreur", "resume": _raison(exc)})
        self._suivant()

    # --- résumés de commande (AliExpress…) : plusieurs captures pour une même commande -----------

    def _traiter_captures(self) -> None:
        captures, self._captures = self._captures, []
        resumes = [resume_commande.lire(lu.texte) for _, lu, _ in captures]
        self._groupes = [[captures[i] for i in groupe] for groupe in resume_commande.regrouper(resumes)]
        self._groupe_suivant()

    def _groupe_suivant(self) -> None:
        if not self._groupes:
            self._suivant()                            # d'autres fichiers ont pu arriver pendant ces lectures
            return
        groupe = self._groupes.pop(0)
        # La capture qui porte le numéro de commande devient le justificatif principal ; les autres sont jointes.
        groupe.sort(key=lambda c: not resume_commande.lire(c[1].texte).numero)
        regles = resume_commande.fusionner([resume_commande.lire(lu.texte) for _, lu, _ in groupe])
        # Comme pour une facture, mais une image se relit (hors du fil principal) : noms des articles et vendeur sans
        # la photo ni le logo ; et, si le compte ne tombe pas juste ou qu'un chiffre est introuvable, la zone des
        # montants agrandie.
        essai = resume_commande.vers_document(regles)
        montants = not essai.coherent or bool(automatique.chiffres_absents(essai))
        self._avancer(tr("Relecture de « {0} »", groupe[0][0].name) + (tr(" (montants agrandis)…") if montants else "…"))
        fichiers = [c[0] for c in groupe]
        self.ctx.en_fond(lambda: [lecture.relire_capture(f, montants=montants) for f in fichiers],
                         lambda relues: self._lire_par_ia(groupe, regles, relues),
                         lambda _erreur: self._lire_par_ia(groupe, regles, []))

    def _lire_par_ia(self, groupe: list[tuple], regles, relues: list) -> None:
        if self._attendre(lambda: self._lire_par_ia(groupe, regles, relues)):
            return
        noms = ", ".join(tr("« {0} »", c[0].name) for c in groupe)
        ia = self.ctx.ia
        if ia is None or ia.en_cours() or not ia.fonction_active("factures")[0]:
            self._decider_groupe(groupe, regles, None, relues)
            return
        from ..ia import resume_commande as ia_resume
        # Le code contrôle l'IA sur le texte lu, relectures agrandies comprises.
        zooms = [t for r in relues for t in r.montants]
        texte = lecture.SEPARATEUR_PAGES.join([lu.texte for _, lu, _ in groupe] + zooms)
        images = [image for chemin, _, _ in groupe for image in lecture.images_pour_ia(chemin, pages=1)]
        self._avancer(tr("L'IA locale lit {0} (résumé de commande)…", noms))

        def travail(client, progression):
            return ia_resume.lire(client, images, texte, client.reglages.corrections)

        if not ia.lancer("factures", travail, lambda resultat: self._decider_groupe(groupe, regles, resultat, relues),
                         lambda _texte, _indisponible: self._decider_groupe(groupe, regles, None, relues),
                         tr("L'IA locale lit un résumé de commande…")):
            self._decider_groupe(groupe, regles, None, relues)

    def _decider_groupe(self, groupe: list[tuple], regles, resultat_ia, relues: list | None = None) -> None:
        if self._attendre(lambda: self._decider_groupe(groupe, regles, resultat_ia, relues)):
            return
        try:
            self._resultats.append(self.decider_justificatif(groupe, regles, resultat_ia, relues))
        except Exception as exc:  # noqa: BLE001 - un groupe qui pose problème n'arrête pas les suivants
            self._resultats.append({"fichier": groupe[0][0].name, "statut": "erreur",
                                    "resume": _raison(exc)})
        self._groupe_suivant()

    def decider_justificatif(self, groupe: list[tuple], regles, resultat_ia=None, relues: list | None = None) -> dict:
        """Une commande vue sur une ou plusieurs captures, traitée EXACTEMENT comme une facture : créée toute seule
        si tout est vert (un montant corrigé avec une solution unique n'empêche pas la création : l'achat garde le
        marqueur orange « à confirmer », annulable en un clic), complétée si elle existe déjà (capture en plus),
        signalée si c'est un doublon, sinon « À vérifier »."""
        from ..ia import resume_commande as ia_resume
        resume_ia, erreurs_ia = resultat_ia if resultat_ia else (None, [])
        final = ia_resume.completer(regles, resume_ia)
        doc = resume_commande.vers_document(final)
        relues = relues or []
        for relue in relues:
            resume_commande.appliquer_relecture(doc, relue.articles)
        doc.relectures = [t for r in relues for t in r.montants]
        relectures = [(resume_commande.montants(resume_commande.lire(t)), "zoom") for t in doc.relectures]
        resume_commande.reconcilier(doc, relectures + [(resume_commande.montants(resume_ia), "ia")])
        chemin, autres = groupe[0][0], [c[0] for c in groupe[1:]]
        nom = chemin.name + (tr(" (+ {0} capture{1})", len(autres), 's' if len(autres) > 1 else '') if autres else "")
        texte = lecture.SEPARATEUR_PAGES.join(lu.texte for _, lu, _ in groupe)
        lu = lecture.Lecture(texte, groupe[0][1].methode, len(groupe))
        empreintes = [e for _, _, e in groupe]
        evaluation = automatique.evaluer_document(self.db, lu, doc, empreintes[0])
        deja = [e for e in empreintes if self.db.valeur("SELECT id FROM factures WHERE empreinte = ?", (e,))]
        if "doublon" in evaluation.douteux:
            if not deja:                                # nouvelles captures d'une commande déjà là : on complète
                with self.db.ensemble():
                    faits = [commandes.completer_commande(self.db, doc, c[0]) for c in groupe]
                if faits and faits[0]:
                    self.ctx.modifie.emit()
                    return {"fichier": nom, "statut": "complété", "resume": faits[0]}
            raison = next(t for c, t in evaluation.raisons if c == "doublon")
            return {"fichier": nom, "statut": "doublon", "resume": tr("déjà importé, rien n'a été créé en double : {0}",
                                                                      raison)}
        raisons = list(evaluation.raisons)
        if erreurs_ia and raisons:
            raisons.append(("ia", tr("lecture par l'IA écartée en partie après 2 corrections : ") + erreurs_ia[0]))
        auto = automatique.mode_automatique(self.db)
        if not auto:
            raisons = raisons or [("manuel", tr("mode automatique désactivé dans les Paramètres"))]
        if not raisons and auto:
            creation = automatique.creer_documents(self.db, chemin, [doc], chemin.name, pieces_jointes=autres)
            creation["livraison_a_completer"] = doc.date_livraison is None
            creation["a_confirmer"] = doc.note_corrections()
            self.memoire[creation["id"]] = (chemin, lu, doc.extraction, empreintes[0])
            creation["achat_ids"] = self.apres_creation(creation["achat_ids"], doc.extraction, creation["id"])
            self.ctx.modifie.emit()
            return {"fichier": nom, "statut": "créé", "resume": creation["resume"], "creation": creation}
        resultat = self._en_attente(chemin, lu, empreintes[0], raisons, autres)
        resultat["fichier"] = nom
        return resultat

    # --- décision -------------------------------------------------------------------------

    def _evaluer(self, lu, decoupe, empreinte: str) -> list:
        return [automatique.evaluer_document(self.db, lu, d, empreinte) for d in decoupe.documents]

    def decider(self, chemin: Path, lu, extraction, empreinte: str, decoupe=None, notes_ia: list[str] | None = None) -> dict:
        """Création automatique si tous les documents du fichier sont verts (et le mode automatique activé),
        sinon file « À vérifier ». Un document déjà importé n'est jamais recréé : il est signalé."""
        decoupe = decoupe or decoupage.decouper(lu.texte)
        if not decoupe.documents:
            evaluation = automatique.evaluer(self.db, lu, extraction, empreinte)
            return self._en_attente(chemin, lu, empreinte, evaluation.raisons or [("lecture", tr("rien de lisible"))])
        evaluations = self._evaluer(lu, decoupe, empreinte)
        doublons = [(d, ev) for d, ev in zip(decoupe.documents, evaluations) if "doublon" in ev.douteux]
        nouveaux = [(d, ev) for d, ev in zip(decoupe.documents, evaluations) if "doublon" not in ev.douteux]
        explications = [next(t for c, t in ev.raisons if c == "doublon") for _, ev in doublons]
        if not nouveaux:
            texte = tr("déjà importé, rien n'a été créé en double : ") + " ; ".join(dict.fromkeys(explications))
            return {"fichier": chemin.name, "statut": "doublon", "resume": texte}
        raisons = []
        for d, ev in nouveaux:
            for cle, texte in ev.raisons:
                raisons.append((cle, f"{d.libelle()} : {texte}" if decoupe.multiple else texte))
        raisons += [("ia", n) for n in notes_ia or []]
        auto = automatique.mode_automatique(self.db)
        if not auto:
            raisons = raisons or [("manuel", tr("mode automatique désactivé dans les Paramètres"))]
        if not raisons and auto:
            documents = [d for d, _ in nouveaux]
            creation = automatique.creer_documents(self.db, chemin, documents, chemin.name, explications)
            self.memoire[creation["id"]] = (chemin, lu, extraction, empreinte)
            creation["achat_ids"] = self.apres_creation(creation["achat_ids"], documents[0].extraction, creation["id"])
            self.ctx.modifie.emit()
            if creation["colis_id"]:
                self.ctx.colis_ajoute.emit()
            return {"fichier": chemin.name, "statut": "créé", "resume": creation["resume"], "creation": creation,
                    "doublons": explications}
        return self._en_attente(chemin, lu, empreinte, raisons)

    def _en_attente(self, chemin: Path, lu, empreinte: str, raisons: list[tuple[str, str]],
                    joints: list[Path] | None = None) -> dict:
        attente_id = automatique.mettre_en_attente(self.db, chemin, lu, empreinte, raisons, joints=joints)
        self.file_changee.emit(automatique.nombre_en_attente(self.db))
        self.ctx.modifie.emit()
        return {"fichier": chemin.name, "statut": "à vérifier", "resume": " ; ".join(t for _, t in raisons),
                "attente_id": attente_id, "raisons": raisons}

    def _corriger_par_ia(self, chemin: Path, lu, extraction, empreinte: str, decoupe) -> bool:
        """Un document dont SEUL le total ne tombe pas juste : l'IA locale le relit (double vérification, 2
        corrections au plus). Sa version n'est gardée que si tout devient vert ; sinon « À VÉRIFIER ». Renvoie
        vrai si l'IA a été lancée (la décision est alors prise à son retour)."""
        ia = self.ctx.ia
        if ia is None or not automatique.mode_automatique(self.db) or ia.en_cours() \
                or not ia.fonction_active("factures")[0]:
            return False
        evaluations = self._evaluer(lu, decoupe, empreinte)
        cibles = [i for i, ev in enumerate(evaluations) if ev.douteux == {"total"}]
        if not cibles:
            return False
        from ..ia import decoupage as ia_decoupage
        documents = [decoupe.documents[i] for i in cibles]
        self._avancer(tr("« {0} » : le total ne tombe pas juste, l'IA locale relit la facture…", chemin.name))

        def travail(client, progression):
            return [ia_decoupage.corriger(client, d, client.reglages.corrections) for d in documents]

        def continuer(resultats) -> None:
            if self._attendre(lambda: continuer(resultats)):
                return
            notes = []
            for i, (corrige, explication) in zip(cibles, resultats or []):
                if corrige is not None:
                    decoupe.documents[i] = corrige
                else:
                    notes.append(tr("{0} : À VÉRIFIER — {1}", decoupe.documents[i].libelle(), explication))
            try:
                self._resultats.append(self.decider(chemin, lu, extraction, empreinte, decoupe, notes))
            except Exception as exc:  # noqa: BLE001
                self._resultats.append({"fichier": chemin.name, "statut": "erreur",
                                        "resume": _raison(exc)})
            self._suivant()

        return ia.lancer("factures", travail, continuer, lambda texte, _: continuer(None),
                         tr("L'IA locale relit une facture dont le total ne tombe pas juste…"))

    # --- fiches complétées (sans IA tout de suite, avec l'IA en fond) -----------------------

    def apres_creation(self, achat_ids: list[int], extraction, creation_id: int | None = None) -> list[int]:
        """Après une création (automatique ou validée à la main) : quantité, occasion, paiement par défaut sans IA,
        puis nom court, marque, modèle et catégorie par l'IA locale, en fond. Ne bloque jamais la création.
        Renvoie les identifiants des achats (plus nombreux si le lot a été séparé en plusieurs fiches)."""
        ids = list(achat_ids)
        for achat_id in list(achat_ids):
            try:
                enrichissement.completer_sans_ia(self.db, achat_id, getattr(extraction, "carte", ""), creation_id)
            except Exception as exc:  # noqa: BLE001 - un complément raté ne défait jamais la création
                message(tr("Fiche non complétée ({0}).", type(exc).__name__), "orange")
        if creation_id:
            creation = self.db.lire("creations_auto", creation_id)
            ids = json.loads(creation["achats"] or "[]") if creation else ids
        try:
            self._projets_apres_creation(ids, creation_id)
        except Exception as exc:  # noqa: BLE001 - un projet non proposé ne défait jamais la création
            message(tr("Projet non proposé ({0}).", type(exc).__name__), "orange")
        self._a_enrichir.extend(ids)
        self._enrichir_suivant()
        return ids

    def _projets_apres_creation(self, ids: list[int], creation_id: int | None) -> None:
        """Projet ÉVIDENT (un mot propre à un seul projet écrit dans la désignation) : rattaché tout seul en mode
        automatique, avec « Annuler » ; sinon (ou en mode manuel) seulement proposé, à valider."""
        if not projets.tous(self.db):
            return
        automatique_ = creation_id is not None and automatique.mode_automatique(self.db)
        rattaches: list[tuple[int, int, str]] = []
        for achat_id in ids:
            achat = self.db.lire("achats", achat_id)
            if achat is None or projets.liens(self.db, achat_id):
                continue
            evident = projets.projet_evident(self.db, achat["titre_facture"] or achat["nom"])
            if evident is None:
                continue
            projet_id, raison = evident
            if automatique_:
                projets.rattacher(self.db, [achat_id], projet_id, automatique=True)
                rattaches.append((achat_id, projet_id, raison))
            else:
                projets.proposer(self.db, achat_id, projet_id, raison, tr("règles"))
        if rattaches:
            noms = sorted({projets.lire(self.db, j)["nom"] for _, j, _ in rattaches})

            def annuler() -> None:
                for achat_id, projet_id, _ in rattaches:
                    projets.detacher(self.db, achat_id, projet_id)
                self.ctx.modifie.emit()
                message(tr("Rattachement au projet annulé."), "ok")

            message(tr("{0} au projet « {1} » ({2}).",
                       pluriel(len(rattaches), 'achat rattaché', 'achats rattachés'), ', '.join(noms),
                       rattaches[0][2]), "info", [(defaire(), annuler)], duree=12000)

    def _enrichir_suivant(self) -> None:
        ia = self.ctx.ia
        if self._enrichissement_en_cours or not self._a_enrichir or ia is None or not self.db.ouverte:
            return
        if ia.en_cours():
            QTimer.singleShot(2000, self._enrichir_suivant)        # une autre tâche d'IA tourne : on attend
            return
        achat_id = self._a_enrichir.pop(0)
        achat = self.db.lire("achats", achat_id)
        if achat is None:
            self._enrichir_suivant()
            return
        titre = achat["titre_facture"] or achat["nom"]
        categories = [(c["id"], c["nom"]) for c in self.db.categories()]
        # Projet (1.8) : l'IA propose seulement si l'achat n'a ni projet ni proposition ; rien n'est rattaché sans
        # validation.
        en_cours = [(p["id"], p["nom"], p["description"] or "") for p in projets.tous(self.db)]
        demander_projet = False         # simplification 2026-12 : la page Projets est retirée, plus de proposition
        del en_cours

        def travail(client, progression):
            progression(0, 0, tr("L'IA complète la fiche « {0} »…", titre[:50]))
            suggestions = enrichissement.proposer(client, achat_id, titre, categories, client.reglages.corrections)
            projet = None
            if demander_projet:
                from ..ia import projets as ia_projets
                projet = ia_projets.proposer(client, titre, en_cours, client.reglages.corrections)
            return suggestions, projet

        def fini(resultat) -> None:
            self._enrichissement_en_cours = False
            if not self.db.ouverte:
                return
            suggestions, projet = resultat
            modifie = bool(enrichissement.appliquer(self.db, suggestions))
            if projet and self.db.lire("achats", achat_id) is not None:
                projets.proposer(self.db, achat_id, projet[0], projet[1], "IA")
                nom = projets.lire(self.db, projet[0])["nom"]
                message(tr("L'IA propose de ranger « {0} » dans le projet « {1} » : à valider dans la "
                           "fiche de l'achat ou la page Projets.", titre[:40], nom), "info", duree=9000)
                modifie = True
            if modifie:
                self.ctx.modifie.emit()
            self._enrichir_suivant()

        def echec(texte: str, indisponible: bool) -> None:
            self._enrichissement_en_cours = False
            restants = len(self._a_enrichir) + 1
            self._a_enrichir.clear()                               # l'IA n'est pas là : inutile d'insister
            # Une seule fois par session, et seulement si Ollama est installé : sans lui, rien ne manque.
            if not self._absence_signalee and tr("désactivée") not in texte and ollama_installe():
                self._absence_signalee = True
                message(tr("L'achat est bien créé. {0} non complétée{1} par l'IA, qui n'est pas disponible "
                           "sur ce PC.", pluriel(restants, 'fiche'), 's' if restants > 1 else ''), "info")

        self._enrichissement_en_cours = True
        if not ia.lancer("fiches", travail, fini, echec, tr("L'IA complète la fiche…")):
            self._enrichissement_en_cours = False

    def _fin(self) -> None:
        resultats, self._resultats = self._resultats, []
        self._total = 0
        self._en_cours = False
        if self.barre is not None:
            self.barre.hide()
            self.barre.deleteLater()
            self.barre = None
            if hote() is not None:
                hote().bandeau_retire()
        self.termine.emit(resultats)
        self.annoncer(resultats)

    # --- après le traitement --------------------------------------------------------------

    def annoncer(self, resultats: list[dict]) -> None:
        crees = [r for r in resultats if r["statut"] == "créé"]
        a_verifier = [r for r in resultats if r["statut"] == "à vérifier"]
        erreurs = [r for r in resultats if r["statut"] == "erreur"]
        doublons = [r for r in resultats if r["statut"] == "doublon"]
        if len(resultats) == 1 and crees:
            self.annoncer_creation(crees[0]["creation"])
            if crees[0].get("doublons"):
                message(tr("Déjà importé, non recréé : {0}.", ' ; '.join(crees[0]['doublons'])), "info", duree=10000)
            return
        if len(resultats) == 1 and doublons:
            message(tr("« {0} » : {1}.", doublons[0]['fichier'], doublons[0]['resume']), "orange", duree=10000)
            return
        if len(resultats) == 1 and resultats[0]["statut"] == "complété":
            message(tr("« {0} » : {1}.", resultats[0]['fichier'], resultats[0]['resume']), "ok", duree=10000)
            return
        if len(resultats) == 1 and a_verifier:
            message(tr("« {0} » est à vérifier : {1}.", a_verifier[0]['fichier'], a_verifier[0]['resume']), "orange")
            self.verifier(a_verifier[0]["attente_id"])
            return
        if len(resultats) == 1 and erreurs:
            message(tr("« {0} » : {1}", erreurs[0]['fichier'], erreurs[0]['resume']), "rouge")
            return
        texte = (tr("{0} automatiquement, {1} à vérifier", pluriel(len(crees), 'facture créée', 'factures créées'),
                    len(a_verifier)) + (tr(", {0} illisible{1}", len(erreurs),
                                                       's' if len(erreurs) > 1 else '')
                                                    if erreurs else "")
                 + (tr(", {0} déjà importée{1}", len(doublons), 's' if len(doublons) > 1 else '') if doublons else "") + ".")
        message(texte, "ok" if not a_verifier and not erreurs else "orange", duree=10000)
        PanneauResume(self, resultats, texte).ouvrir()

    def annoncer_creation(self, creation: dict) -> None:
        """« Achat créé : magasin, total » avec « Voir », « Corriger », « Annuler » (10 secondes)."""
        actions = [(tr("Voir"), lambda: self.voir(creation)), (tr("Corriger"), lambda: self.corriger(creation)),
                   (defaire(), lambda: self.annuler(creation))]
        texte = tr("Achat créé : {0}", creation['resume'])
        if creation.get("livraison_a_completer"):
            # Résumé de commande sans date de livraison : la fiche s'ouvre sur le champ à compléter (pas de pop-up).
            actions[0] = (tr("Date de livraison"), lambda: self.voir(creation))
            texte += tr(", livraison à compléter")
        if creation.get("a_confirmer"):
            # Montant corrigé automatiquement (solution unique) : créé quand même, en orange sur la fiche.
            texte += f", {creation['a_confirmer']}"
        message(texte, "orange" if creation.get("a_confirmer") else "ok", actions, duree=15000)

    def voir(self, creation: dict) -> None:
        if creation["achat_ids"]:
            self.ctx.ouvrir_achat.emit(creation["achat_ids"][0])

    def annuler(self, creation: dict) -> bool:
        fait = automatique.annuler(self.db, creation["id"])
        self.ctx.modifie.emit()
        message(tr("Création annulée : achat, facture et colis supprimés.") if fait else tr("Cette création a déjà été annulée."),
                "ok" if fait else "orange")
        return fait

    def corriger(self, creation: dict) -> None:
        """Défait la création puis ouvre la page de vérification avec la même facture, pour la corriger."""
        donnees = self.memoire.get(creation["id"])
        if donnees is None or not Path(donnees[0]).is_file():
            message(tr("Le fichier d'origine n'est plus disponible : ouvrez l'achat pour le corriger."), "orange")
            self.voir(creation)
            return
        automatique.annuler(self.db, creation["id"])
        self.ctx.modifie.emit()
        chemin, lu, extraction, empreinte = donnees
        self.ctx.aller.emit("factures")
        executer(self.page_de_verification(chemin, lu, extraction, empreinte, []))

    def page_de_verification(self, chemin: Path, lu, extraction, empreinte: str, raisons: list,
                             joints: list[Path] | None = None):
        """Une seule facture : l'écran de vérification habituel. Plusieurs factures (ou un avoir) dans le
        fichier : l'écran de découpage, avec le tableau de tous les articles."""
        analyse = decoupage.decouper(lu.texte)
        if analyse.multiple:
            from .decoupage import PageDecoupage
            return PageDecoupage(None, self.ctx, chemin, lu, analyse, empreinte, raisons=raisons,
                                 pieces_jointes=joints)
        from .pages.factures import DialogueVerification
        return DialogueVerification(None, self.ctx, chemin, lu, extraction, empreinte, raisons=raisons)

    def verifier(self, attente_id: int) -> bool:
        """Ouvre la page de vérification d'une facture en attente. Faux si « ← Retour » (on arrête la file)."""
        attente = self.db.lire("factures_attente", attente_id)
        if attente is None:
            return True
        chemin, lu, extraction, empreinte, raisons = automatique.relire_attente(attente)
        self.ctx.aller.emit("factures")
        page = self.page_de_verification(chemin, lu, extraction, empreinte, raisons,
                                         automatique.joints_attente(attente))
        from .decoupage import PageDecoupage
        nom = attente['nom_original'] or chemin.name
        page.setWindowTitle(tr("Découper la facture : {0}", nom) if isinstance(page, PageDecoupage)
                            else tr("Vérifier la facture : {0}", nom))
        finie = []

        def fermee(code: int) -> None:
            """Dès que la page est fermée par un bouton, même si une fiche reste ouverte ailleurs. Quitter l'appli ne
            passe pas ici : la facture reste alors dans la file."""
            valide = code == Panneau.Accepted
            finie.append(valide or not page.retour_demande)
            if finie[0]:                               # validée ou « Ignorer cette facture » : elle quitte la file
                automatique.retirer_attente(self.db, attente_id)
                if not valide:
                    message(tr("« {0} » ignorée (rien n'a été enregistré).", attente['nom_original']), "info")
            self.file_changee.emit(automatique.nombre_en_attente(self.db))
            self.ctx.modifie.emit()
        page.finished.connect(fermee)
        executer(page)
        return bool(finie and finie[0])

    def verifier_tout(self) -> None:
        for attente in automatique.en_attente(self.db):
            if not self.verifier(attente["id"]):
                break


class PanneauResume(Panneau):
    """Résumé après plusieurs factures : ce qui a été créé, ce qui attend une vérification."""

    def __init__(self, service: TraitementFactures, resultats: list[dict], titre: str):
        super().__init__()
        self.service = service
        self.setWindowTitle(tr("Factures traitées"))
        self.setMinimumWidth(760)
        self.tableau = Tableau([tr("Fichier"), tr("Résultat"), tr("Détail")], etirer=2, largeurs={0: 220, 1: 120})
        self.resultats = resultats
        self.tableau.remplir([(n, [r["fichier"], majuscule(donnee(r["statut"])), r["resume"]])
                              for n, r in enumerate(resultats)])
        nombre = sum(1 for r in resultats if r["statut"] == "à vérifier")
        self.b_verifier = bouton(tr("Tout vérifier ({0})", nombre), self._verifier, principal=True)
        self.b_verifier.setEnabled(nombre > 0)
        self.setLayout(colonne(
            etiquette(titre, "sousTitre", retour_ligne=True), self.tableau,
            rangee(bouton(tr("Voir l'achat"), self._voir), bouton(tr("Annuler cette création"), self._annuler, danger=True),
                   None, bouton(tr("Fermer"), self.reject), self.b_verifier),
            espace=12))
        self.layout().setContentsMargins(22, 0, 22, 18)

    def _choisi(self) -> dict | None:
        n = self.tableau.ident()
        return self.resultats[n] if n is not None else None

    def _voir(self) -> None:
        r = self._choisi()
        if r and r["statut"] == "créé":
            self.service.voir(r["creation"])

    def _annuler(self) -> None:
        r = self._choisi()
        if r and r["statut"] == "créé" and self.service.annuler(r["creation"]):
            r["statut"], r["resume"] = "annulé", r["resume"] + tr(" (annulé)")
            self.tableau.remplir([(n, [x["fichier"], majuscule(donnee(x["statut"])), x["resume"]])
                                  for n, x in enumerate(self.resultats)])

    def _verifier(self) -> None:
        self.reject()
        self.service.verifier_tout()
