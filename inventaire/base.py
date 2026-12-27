"""Base de données SQLite : schéma, accès simple, sauvegarde automatique."""

from __future__ import annotations

import functools
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from . import chemins, corbeille, outils, regles
from .langues import tr

VERSION_SCHEMA = 10

# (nom, perte de valeur par an en %). Informatique et téléphonie perdent vite, outils et mobilier lentement.
CATEGORIES_DEFAUT = [
    ("Informatique", 25), ("Composants PC", 25), ("Réseau", 20), ("Caméras et domotique", 20),
    ("Audio / voiture", 15), ("Électroménager", 12), ("Outils", 8), ("Sport", 15),
    ("Jeux vidéo", 20), ("Téléphonie", 30), ("Câbles et accessoires", 25), ("Vêtements", 35),
    ("Vélo et transport", 12), ("Mobilier", 8), ("Cuisine", 12), ("Abonnements", 100), ("Autre", 15),
]

ETATS = ["en service", "stocké", "prêté", "en panne", "en réparation", "vendu", "donné"]
ETATS_POSSEDES = ("en service", "stocké", "prêté", "en panne", "en réparation")
ETATS_PHYSIQUES = ["", "comme neuf", "très bon", "correct"]   # état de l'objet, pour l'estimation de sa valeur

# Schéma de la version 1.0 (jamais modifié). Les évolutions sont dans MIGRATIONS, appliquées dans l'ordre :
# une base neuve et une base ancienne passent ainsi par exactement le même chemin.
SCHEMA = """
CREATE TABLE parametres (
    cle TEXT PRIMARY KEY,
    valeur TEXT
);

CREATE TABLE categories (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL UNIQUE COLLATE NOCASE,
    depreciation REAL NOT NULL DEFAULT 15,  -- perte de valeur par an, en %
    budget REAL,                            -- budget mensuel, NULL = aucun
    ordre INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE magasins (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL UNIQUE COLLATE NOCASE,
    adresse TEXT, telephone TEXT, email TEXT, site TEXT, sav TEXT, notes TEXT
);

CREATE TABLE achats (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL,
    categorie_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    marque TEXT, modele TEXT, numero_serie TEXT,
    date_achat TEXT, date_reception TEXT,
    prix_ttc REAL, tva REAL,
    magasin_id INTEGER REFERENCES magasins(id) ON DELETE SET NULL,
    numero_commande TEXT, moyen_paiement TEXT,
    en_ligne INTEGER NOT NULL DEFAULT 0,
    occasion INTEGER NOT NULL DEFAULT 0,
    garantie_commerciale_mois INTEGER,
    lieu_stockage TEXT,
    etat TEXT NOT NULL DEFAULT 'en service',
    notes TEXT, lien TEXT,
    -- revente
    valeur_manuelle REAL,
    vente_prix REAL, vente_date TEXT, vente_plateforme TEXT, vente_frais REAL,
    -- retour : '', a_renvoyer, renvoye, remboursement_attendu, rembourse, garde
    retour_statut TEXT NOT NULL DEFAULT '',
    retour_date_envoi TEXT, retour_transporteur TEXT, retour_suivi TEXT,
    retour_montant REAL, retour_date_remboursement TEXT,
    cree_le TEXT, modifie_le TEXT
);
CREATE INDEX idx_achats_date ON achats(date_achat);

CREATE TABLE photos (
    id INTEGER PRIMARY KEY,
    achat_id INTEGER NOT NULL REFERENCES achats(id) ON DELETE CASCADE,
    fichier TEXT NOT NULL
);

CREATE TABLE factures (
    id INTEGER PRIMARY KEY,
    fichier TEXT, nom_original TEXT, empreinte TEXT,
    magasin_id INTEGER REFERENCES magasins(id) ON DELETE SET NULL,
    date_facture TEXT, numero_facture TEXT, numero_commande TEXT,
    total_ttc REAL, tva REAL, moyen_paiement TEXT, numero_suivi TEXT,
    texte TEXT, cree_le TEXT
);

CREATE TABLE achat_factures (
    achat_id INTEGER NOT NULL REFERENCES achats(id) ON DELETE CASCADE,
    facture_id INTEGER NOT NULL REFERENCES factures(id) ON DELETE CASCADE,
    PRIMARY KEY (achat_id, facture_id)
);

CREATE TABLE colis (
    id INTEGER PRIMARY KEY,
    numero_suivi TEXT NOT NULL UNIQUE,
    nom TEXT,
    transporteur TEXT,
    tracker_id TEXT,
    statut TEXT NOT NULL DEFAULT 'nouveau',
    statut_texte TEXT, statut_date TEXT,
    livraison_prevue TEXT,
    achat_id INTEGER REFERENCES achats(id) ON DELETE SET NULL,
    termine INTEGER NOT NULL DEFAULT 0,
    erreur TEXT,
    cree_le TEXT, verifie_le TEXT
);

-- Journal des changements de statut : une ligne = un message Discord, jamais deux.
CREATE TABLE colis_changements (
    id INTEGER PRIMARY KEY,
    colis_id INTEGER NOT NULL REFERENCES colis(id) ON DELETE CASCADE,
    statut TEXT NOT NULL, texte TEXT, lieu TEXT, date TEXT,
    discord INTEGER NOT NULL DEFAULT 0,  -- 0 à envoyer, 1 envoyé, 2 abandonné / sans webhook
    essais INTEGER NOT NULL DEFAULT 0,
    cree_le TEXT
);

-- Colis déclarés à Ship24 par mois (le quota se compte à l'ajout, même si le colis est supprimé ensuite).
CREATE TABLE colis_quota (
    mois TEXT PRIMARY KEY,
    nombre INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE sav_dossiers (
    id INTEGER PRIMARY KEY,
    achat_id INTEGER NOT NULL REFERENCES achats(id) ON DELETE CASCADE,
    date_panne TEXT, description TEXT, date_envoi TEXT, numero_dossier TEXT,
    statut TEXT NOT NULL DEFAULT 'ouvert',
    cree_le TEXT
);

CREATE TABLE sav_historique (
    id INTEGER PRIMARY KEY,
    dossier_id INTEGER NOT NULL REFERENCES sav_dossiers(id) ON DELETE CASCADE,
    date TEXT, texte TEXT
);

CREATE TABLE sav_pieces (
    id INTEGER PRIMARY KEY,
    dossier_id INTEGER NOT NULL REFERENCES sav_dossiers(id) ON DELETE CASCADE,
    fichier TEXT NOT NULL, nom_original TEXT
);

CREATE TABLE souhaits (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL, lien TEXT,
    prix_actuel REAL, prix_cible REAL,
    priorite INTEGER NOT NULL DEFAULT 2,  -- 1 haute, 2 moyenne, 3 basse
    categorie_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    photo TEXT, notes TEXT, cree_le TEXT
);

CREATE TABLE abonnements (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL, montant REAL NOT NULL DEFAULT 0,
    frequence TEXT NOT NULL DEFAULT 'mensuel',  -- hebdomadaire, mensuel, trimestriel, annuel
    prochaine_date TEXT, date_resiliation TEXT, notes TEXT
);

CREATE TABLE rappels (
    id INTEGER PRIMARY KEY,
    titre TEXT NOT NULL,
    date TEXT NOT NULL, heure TEXT NOT NULL DEFAULT '09:00',
    repetition TEXT NOT NULL DEFAULT 'aucune',  -- aucune, semaine, mois, an
    lie_type TEXT NOT NULL DEFAULT '',          -- '', achat, garantie, document
    lie_id INTEGER,
    fait INTEGER NOT NULL DEFAULT 0,
    reporte_a TEXT,                             -- date et heure du prochain rappel après « Reporter »
    notes TEXT
);

-- Alertes déjà envoyées (retour J-7, garantie J-30, budget 80 %...) pour ne jamais les répéter.
CREATE TABLE alertes_envoyees (
    cle TEXT PRIMARY KEY,
    date TEXT
);
"""


MIGRATIONS = {
    # Version 1.1 : prêts, état physique, colis de simulation, estimations en ligne, calendrier Apple.
    2: """
ALTER TABLE achats ADD COLUMN etat_physique TEXT NOT NULL DEFAULT '';
ALTER TABLE achats ADD COLUMN pret_a TEXT;
ALTER TABLE achats ADD COLUMN pret_retour TEXT;
ALTER TABLE colis ADD COLUMN simulation INTEGER NOT NULL DEFAULT 0;

-- Estimations de valeur faites par recherche en ligne (une ligne par estimation réussie).
CREATE TABLE estimations (
    id INTEGER PRIMARY KEY,
    achat_id INTEGER NOT NULL REFERENCES achats(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    valeur REAL NOT NULL, bas REAL, haut REAL,
    nb_annonces INTEGER NOT NULL DEFAULT 0, nb_sources INTEGER NOT NULL DEFAULT 0,
    confiance TEXT NOT NULL DEFAULT 'faible',
    requete TEXT,
    details TEXT            -- JSON : sources interrogées, annonces trouvées, liens
);
CREATE INDEX idx_estimations_achat ON estimations(achat_id, id);

-- Historique de la valeur de chaque objet : estimation en ligne, correction à la main ou calcul de repli.
CREATE TABLE valeurs_historique (
    id INTEGER PRIMARY KEY,
    achat_id INTEGER NOT NULL REFERENCES achats(id) ON DELETE CASCADE,
    date TEXT NOT NULL, valeur REAL NOT NULL,
    origine TEXT NOT NULL   -- en ligne, manuelle, calcul
);
CREATE INDEX idx_valeurs_achat ON valeurs_historique(achat_id, date);

-- Ce qui a déjà été envoyé au calendrier Apple : un identifiant stable par événement, jamais de doublon.
CREATE TABLE calendrier_sync (
    uid TEXT PRIMARY KEY,
    empreinte TEXT NOT NULL,
    adresse TEXT,
    synchronise_le TEXT
);

CREATE TABLE calendrier_journal (
    id INTEGER PRIMARY KEY,
    date TEXT NOT NULL,
    niveau TEXT NOT NULL,   -- info, erreur
    message TEXT NOT NULL
);
""",
    # Version 1.2 : documents rattachés à un objet (garantie, manuel), lus par l'IA locale à la demande.
    3: """
CREATE TABLE documents (
    id INTEGER PRIMARY KEY,
    achat_id INTEGER NOT NULL REFERENCES achats(id) ON DELETE CASCADE,
    fichier TEXT NOT NULL,
    nom_original TEXT,
    texte TEXT,             -- texte lu (PDF ou OCR), gardé pour ne pas relire le fichier
    ajoute_le TEXT
);
CREATE INDEX idx_documents_achat ON documents(achat_id);
""",
    # Version 1.4 : factures traitées toutes seules, file « À vérifier », date de réception à confirmer.
    4: """
ALTER TABLE achats ADD COLUMN reception_a_confirmer INTEGER NOT NULL DEFAULT 0;

-- Ce que l'appli a créé toute seule à partir d'une facture : de quoi tout annuler.
CREATE TABLE creations_auto (
    id INTEGER PRIMARY KEY,
    date TEXT NOT NULL,
    fichier TEXT,                -- nom du fichier déposé
    facture_id INTEGER,
    achats TEXT,                 -- JSON : identifiants des achats créés
    colis_id INTEGER,
    magasin_id INTEGER,
    magasin_cree INTEGER NOT NULL DEFAULT 0,
    resume TEXT,                 -- « Boulanger, 424,00 € »
    statut TEXT NOT NULL DEFAULT 'créé',     -- créé, annulé
    annule_le TEXT
);

-- Factures lues mais pas sûres : elles attendent une vérification (rien n'est enregistré avant).
CREATE TABLE factures_attente (
    id INTEGER PRIMARY KEY,
    fichier TEXT NOT NULL,       -- copie gardée dans le dossier de l'appli (sous-dossier « attente »)
    nom_original TEXT,
    empreinte TEXT,
    texte TEXT, methode TEXT, pages INTEGER, avertissement TEXT,
    raisons TEXT,                -- JSON : [[clé, explication], ...] des contrôles qui ont échoué
    ajoute_le TEXT
);
""",
    # Version 1.5 : fiches complétées automatiquement (quantité, valeurs « supposées », titre de la facture).
    5: """
ALTER TABLE achats ADD COLUMN quantite INTEGER NOT NULL DEFAULT 1;
ALTER TABLE achats ADD COLUMN champs_supposes TEXT NOT NULL DEFAULT '';   -- « nom,categorie_id,marque... »
ALTER TABLE achats ADD COLUMN titre_facture TEXT;                         -- désignation telle qu'écrite sur la facture
""",
    # Version 1.7 : plusieurs articles et plusieurs factures par fichier, regroupés en commandes ; avoirs ;
    # ré-analyse d'une ancienne facture (annulable). Les achats existants ne sont pas modifiés.
    6: """
CREATE TABLE commandes (
    id INTEGER PRIMARY KEY,
    magasin_id INTEGER REFERENCES magasins(id) ON DELETE SET NULL,
    numero TEXT NOT NULL DEFAULT '',         -- numéro de commande ('' : commande sans numéro connu)
    date_commande TEXT,
    cree_le TEXT
);
CREATE INDEX idx_commandes_numero ON commandes(numero);

ALTER TABLE achats ADD COLUMN commande_id INTEGER REFERENCES commandes(id) ON DELETE SET NULL;
ALTER TABLE achats ADD COLUMN prix_unitaire REAL;      -- prix unitaire écrit sur la facture
ALTER TABLE achats ADD COLUMN part_frais REAL;         -- part du port (+) et de la remise (−) comprise dans prix_ttc

ALTER TABLE factures ADD COLUMN commande_id INTEGER REFERENCES commandes(id) ON DELETE SET NULL;
ALTER TABLE factures ADD COLUMN nature TEXT NOT NULL DEFAULT 'facture';   -- facture, avoir
ALTER TABLE factures ADD COLUMN frais_port REAL;
ALTER TABLE factures ADD COLUMN remise REAL;
ALTER TABLE factures ADD COLUMN pages TEXT;            -- pages du fichier occupées par ce document (« 1-2 »)
ALTER TABLE factures ADD COLUMN signature TEXT;        -- empreinte du contenu (articles et total) : doublons

ALTER TABLE creations_auto ADD COLUMN factures TEXT;   -- JSON : toutes les factures créées
ALTER TABLE creations_auto ADD COLUMN commandes TEXT;  -- JSON : commandes créées pour l'occasion
ALTER TABLE creations_auto ADD COLUMN retours TEXT;    -- JSON : achats marqués remboursés par un avoir (valeurs d'avant)

-- Ré-analyse d'une ancienne facture : ce qu'il y avait avant, ce qui a été créé, pour pouvoir annuler.
CREATE TABLE reanalyses (
    id INTEGER PRIMARY KEY,
    date TEXT NOT NULL,
    facture_id INTEGER,
    achat_id INTEGER,                        -- achat depuis lequel elle a été lancée
    avant TEXT,                              -- JSON
    apres TEXT,                              -- JSON
    statut TEXT NOT NULL DEFAULT 'fait',     -- fait, annulé
    annule_le TEXT
);
""",
    # Version 1.7 (fin) : quantité achetée et pièces par lot séparées (« Coffret de 30 » = 1 objet de 30 pièces).
    7: """
ALTER TABLE achats ADD COLUMN lot INTEGER;              -- pièces par lot écrites dans la désignation (« lot de 30 »)
ALTER TABLE factures_attente ADD COLUMN fichiers_joints TEXT;   -- JSON : autres captures d'une même commande
""",
    # Version 1.8 : projets (« Mon PC », « Ma Clio »…). Les achats existants restent « Sans projet ».
    8: """
CREATE TABLE projets (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL,
    couleur TEXT NOT NULL DEFAULT '#4F8EF7',
    icone TEXT NOT NULL DEFAULT '📁',
    description TEXT,
    budget REAL,                             -- budget prévu (facultatif)
    debut TEXT, fin TEXT,                    -- dates facultatives
    archive INTEGER NOT NULL DEFAULT 0,
    cree_le TEXT
);
CREATE UNIQUE INDEX idx_projets_nom ON projets(nom COLLATE NOCASE);

-- Un achat (un article) peut être dans plusieurs projets ; sa part est en % OU en montant, sinon partagée.
CREATE TABLE achat_projets (
    achat_id INTEGER NOT NULL REFERENCES achats(id) ON DELETE CASCADE,
    projet_id INTEGER NOT NULL REFERENCES projets(id) ON DELETE CASCADE,
    part REAL,                               -- pourcentage du montant de l'achat compté dans ce projet
    montant REAL,                            -- ou montant fixe (prioritaire sur le pourcentage)
    automatique INTEGER NOT NULL DEFAULT 0,  -- rattaché tout seul à l'import (annulable)
    PRIMARY KEY (achat_id, projet_id)
);
CREATE INDEX idx_achat_projets_projet ON achat_projets(projet_id);

-- Projet proposé (règles ou IA locale) mais pas encore validé : rien n'est compté avant « Rattacher ».
CREATE TABLE propositions_projet (
    achat_id INTEGER NOT NULL REFERENCES achats(id) ON DELETE CASCADE,
    projet_id INTEGER NOT NULL REFERENCES projets(id) ON DELETE CASCADE,
    raison TEXT,
    origine TEXT,                            -- règles, IA
    PRIMARY KEY (achat_id, projet_id)
);

-- « Reste à acheter » : souhaits rattachés à un projet.
CREATE TABLE souhait_projets (
    souhait_id INTEGER NOT NULL REFERENCES souhaits(id) ON DELETE CASCADE,
    projet_id INTEGER NOT NULL REFERENCES projets(id) ON DELETE CASCADE,
    PRIMARY KEY (souhait_id, projet_id)
);
""",
    # Version 1.9 : estimation fiable, vérifiable, honnête. Chaque recherche est gardée avec son niveau de
    # fiabilité ; une estimation en ligne ne devient la valeur de l'objet que sur « Utiliser cette estimation ».
    # Les estimations d'avant (ancienne méthode, fiabilite NULL) restent la valeur tant qu'on ne les recalcule pas.
    9: """
ALTER TABLE estimations ADD COLUMN fiabilite TEXT;          -- fiable, incertain, impossible, rejetee ; NULL : avant 1.9
ALTER TABLE estimations ADD COLUMN raison TEXT;             -- pourquoi ce niveau
ALTER TABLE estimations ADD COLUMN prix_neuf REAL;          -- borne haute trouvée en ligne
ALTER TABLE estimations ADD COLUMN identification TEXT;     -- JSON : marque, modèle, capacité, couleur, état, année
-- (« valeur » vaut 0 quand l'estimation est impossible : elle n'est alors jamais lue.)

ALTER TABLE achats ADD COLUMN estimation_retenue INTEGER REFERENCES estimations(id) ON DELETE SET NULL;
ALTER TABLE achats ADD COLUMN valeur_manuelle_type TEXT;    -- prix réel : offre reçue, prix de vente constaté, fixée…
ALTER TABLE achats ADD COLUMN valeur_manuelle_date TEXT;
ALTER TABLE achats ADD COLUMN valeur_manuelle_note TEXT;
UPDATE achats SET estimation_retenue = (SELECT MAX(e.id) FROM estimations e WHERE e.achat_id = achats.id);

-- « Recalculer tout avec la nouvelle méthode » : l'état d'avant, pour pouvoir tout remettre comme avant.
CREATE TABLE recalculs (
    id INTEGER PRIMARY KEY,
    date TEXT NOT NULL,
    achats TEXT NOT NULL,                    -- JSON : objets concernés
    avant TEXT NOT NULL,                     -- JSON : estimation retenue de chaque objet avant le recalcul
    dernier_estimation INTEGER NOT NULL DEFAULT 0,   -- plus grand identifiant d'estimation avant le recalcul
    dernier_historique INTEGER NOT NULL DEFAULT 0,   -- idem pour l'historique de valeur
    statut TEXT NOT NULL DEFAULT 'en cours', -- en cours, fait, annulé
    annule_le TEXT
);
""",
    # Version 1.9.2 : un montant d'une capture corrigé automatiquement (chiffre mal lu, port de quelques centimes)
    # n'empêche plus la création automatique ; il reste marqué « à confirmer » sur la fiche jusqu'à « C'est bon ».
    10: """
ALTER TABLE achats ADD COLUMN montants_a_confirmer TEXT;    -- texte de la correction ; NULL : rien à confirmer
""",
}


class Base:
    """Connexion SQLite avec quelques raccourcis. Chaque écriture est validée tout de suite.

    Sans coffre (sécurité non activée, tests) : base SQLite ordinaire dans un fichier.
    Avec coffre (version 1.6) : le fichier ne contient que la base CHIFFRÉE (AES-256-GCM) ; elle est
    déchiffrée en mémoire à l'ouverture, et réécrite chiffrée après les modifications. Verrouillée,
    la base est fermée : plus rien n'est lisible, même en mémoire.
    """

    def __init__(self, chemin: Path | str, coffre=None, ouvrir: bool = True):
        self.chemin = Path(chemin)
        self._cx: sqlite3.Connection | None = None
        self.coffre = None
        self.ecriture_differee = None          # rappel fourni par l'appli : regroupe les écritures sur disque
        self._changements_sauves = 0
        self._ensemble = False                 # une opération « tout ou rien » est en cours
        if ouvrir:
            self.ouvrir(coffre)

    @property
    def cx(self) -> sqlite3.Connection:
        if self._cx is None:
            from .securite import Verrouille
            raise Verrouille(tr("base fermée (appli verrouillée)"))
        return self._cx

    @cx.setter
    def cx(self, connexion: sqlite3.Connection | None) -> None:
        self._cx = connexion

    @property
    def chiffree(self) -> bool:
        return self.coffre is not None

    @property
    def ouverte(self) -> bool:
        return self._cx is not None

    def ouvrir(self, coffre=None) -> None:
        """Ouvre la base (déchiffrée en mémoire si un coffre est donné)."""
        from . import securite
        if coffre is None:
            cx = sqlite3.connect(str(self.chemin))
        else:
            cx = sqlite3.connect(":memory:")
            if self.chemin.is_file() and self.chemin.stat().st_size:
                donnees = self.chemin.read_bytes()
                if donnees.startswith(securite.MAGIC):
                    donnees = securite.dechiffrer_base(donnees, coffre)
                cx.deserialize(donnees)
            elif any(f.stat().st_size for f in (self.chemin.parent / "sauvegardes").glob("inventaire_*.db")):
                # Base vide ou disparue alors qu'il y a eu des données : ne pas repartir de zéro par-dessus.
                cx.close()
                raise RuntimeError("base vide alors que des sauvegardes existent")
        self.coffre, self._cx = coffre, cx
        self.cx.row_factory = sqlite3.Row
        self.cx.execute("PRAGMA foreign_keys = ON")
        self._installer()
        if coffre is not None:
            self.sauver(force=not securite.est_chiffre(self.chemin))
            self._changements_sauves = self.cx.total_changes

    def sauver(self, force: bool = False) -> None:
        """Réécrit la base chiffrée sur le disque si elle a changé (atomique : jamais un fichier à moitié écrit)."""
        if self.coffre is None or self._cx is None or self._ensemble:
            return                             # (jamais une opération à moitié faite sur le disque)
        if not force and self._cx.total_changes == self._changements_sauves:
            return
        from . import securite
        if self._cx.in_transaction:
            self._cx.commit()
        donnees = securite.chiffrer_base(self._cx, self.coffre)
        chemins.ecrire_fichier(self.chemin, donnees)
        self._changements_sauves = self._cx.total_changes

    def _apres_ecriture(self) -> None:
        if self.coffre is None:
            return
        if self.ecriture_differee is not None:
            self.ecriture_differee()          # l'appli regroupe les écritures (quelques centaines de ms)
        else:
            self.sauver()

    def verrouiller(self) -> None:
        """Écrit les derniers changements, puis ferme la base : plus aucune donnée en mémoire."""
        if self._cx is not None:
            self.sauver()
            self._cx.close()
        self._cx = None
        self.coffre = None
        outils.oublier()
        regles.oublier()

    def fermer(self) -> None:
        if self._cx is not None:
            self.sauver()
            self._cx.close()
            self._cx = None

    # --- schéma ---------------------------------------------------------------------------

    def _installer(self) -> None:
        version = self.cx.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            self.cx.executescript(SCHEMA)
            for ordre, (nom, taux) in enumerate(CATEGORIES_DEFAUT):
                self.cx.execute("INSERT INTO categories (nom, depreciation, ordre) VALUES (?, ?, ?)",
                                (nom, taux, ordre))
            self.cx.execute("PRAGMA user_version = 1")
            self.cx.commit()
            version = 1
        if version > VERSION_SCHEMA:
            raise RuntimeError(tr("Cette base a été créée par une version plus récente de l'appli."))
        for numero in range(version + 1, VERSION_SCHEMA + 1):
            # Chaque évolution est appliquée en entier ou pas du tout : en cas d'erreur, la base reste
            # dans sa version précédente (et une copie a de toute façon été faite au démarrage).
            try:
                self.cx.executescript("BEGIN;\n" + MIGRATIONS[numero] + f"\nPRAGMA user_version = {numero};\nCOMMIT;")
            except sqlite3.Error:
                if self.cx.in_transaction:
                    self.cx.execute("ROLLBACK")
                raise

    # --- lecture --------------------------------------------------------------------------

    def tous(self, sql: str, params=()) -> list[sqlite3.Row]:
        return self.cx.execute(sql, params).fetchall()

    def un(self, sql: str, params=()) -> sqlite3.Row | None:
        return self.cx.execute(sql, params).fetchone()

    def valeur(self, sql: str, params=(), defaut=None):
        ligne = self.cx.execute(sql, params).fetchone()
        if ligne is None or ligne[0] is None:
            return defaut
        return ligne[0]

    def lire(self, table: str, ident: int) -> sqlite3.Row | None:
        return self.un(f"SELECT * FROM {table} WHERE id = ?", (ident,))

    # --- écriture -------------------------------------------------------------------------

    @contextmanager
    def ensemble(self):
        """Tout ou rien : si une erreur survient pendant le bloc (disque plein, clé USB retirée...), la base et les
        fichiers reviennent comme avant. Un bloc dans un autre en fait simplement partie."""
        if self._ensemble:
            yield
            return
        cx = self.cx
        with corbeille.operation():
            if cx.in_transaction:
                cx.commit()
            cx.execute("BEGIN")
            self._ensemble = True
            try:
                yield
                cx.commit()
            except BaseException:
                cx.rollback()
                raise
            finally:
                self._ensemble = False
        self._apres_ecriture()

    def executer(self, sql: str, params=()) -> sqlite3.Cursor:
        if self._ensemble:
            return self.cx.execute(sql, params)
        with self.cx:
            curseur = self.cx.execute(sql, params)
        self._apres_ecriture()
        return curseur

    def inserer(self, table: str, donnees: dict) -> int:
        colonnes = ", ".join(donnees)
        marques = ", ".join("?" for _ in donnees)
        cur = self.executer(f"INSERT INTO {table} ({colonnes}) VALUES ({marques})", tuple(donnees.values()))
        return cur.lastrowid

    def modifier(self, table: str, ident: int, donnees: dict) -> None:
        if not donnees:
            return
        champs = ", ".join(f"{c} = ?" for c in donnees)
        self.executer(f"UPDATE {table} SET {champs} WHERE id = ?", (*donnees.values(), ident))

    def supprimer(self, table: str, ident: int) -> None:
        self.executer(f"DELETE FROM {table} WHERE id = ?", (ident,))

    # --- paramètres -----------------------------------------------------------------------

    def param(self, cle: str, defaut: str = "") -> str:
        return self.valeur("SELECT valeur FROM parametres WHERE cle = ?", (cle,), defaut)

    def param_nombre(self, cle: str, defaut: float) -> float:
        try:
            return float(str(self.param(cle, str(defaut))).replace(",", "."))
        except ValueError:
            return defaut

    def param_oui(self, cle: str, defaut: bool = False) -> bool:
        return self.param(cle, "1" if defaut else "0") == "1"

    def definir_param(self, cle: str, valeur) -> None:
        if isinstance(valeur, bool):
            valeur = "1" if valeur else "0"
        self.executer("INSERT INTO parametres (cle, valeur) VALUES (?, ?) "
                      "ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur", (cle, str(valeur)))

    # --- catégories et magasins -----------------------------------------------------------

    def categories(self) -> list[sqlite3.Row]:
        return self.tous("SELECT * FROM categories ORDER BY ordre, nom")

    def id_categorie(self, nom: str | None, creer: bool = True) -> int | None:
        nom = (nom or "").strip()
        if not nom:
            return None
        ident = self.valeur("SELECT id FROM categories WHERE nom = ?", (nom,))
        if ident is None and creer:
            ordre = self.valeur("SELECT MAX(ordre) FROM categories", defaut=0) + 1
            ident = self.inserer("categories", {"nom": nom, "depreciation": 15, "ordre": ordre})
        return ident

    def id_magasin(self, nom: str | None, creer: bool = True) -> int | None:
        nom = (nom or "").strip()
        if not nom:
            return None
        ident = self.valeur("SELECT id FROM magasins WHERE nom = ?", (nom,))
        if ident is None and creer:
            ident = self.inserer("magasins", {"nom": nom})
        return ident

    def completer_magasin(self, nom: str, **infos) -> int | None:
        """Crée le magasin s'il manque et remplit seulement les champs encore vides."""
        ident = self.id_magasin(nom)
        if ident is None:
            return None
        actuel = self.lire("magasins", ident)
        ajouts = {c: v.strip() for c, v in infos.items()
                  if isinstance(v, str) and v.strip() and not (actuel[c] or "").strip()}
        self.modifier("magasins", ident, ajouts)
        return ident


def tout_ou_rien(fonction):
    """Décorateur : la fonction (premier paramètre : la base) est faite en entier, ou pas du tout."""
    @functools.wraps(fonction)
    def entiere(db, *args, **options):
        with db.ensemble():
            return fonction(db, *args, **options)
    return entiere


def maintenant() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def sauvegarde_auto(chemin_base: Path, dossier: Path, garder: int = 14) -> Path | None:
    """Copie la base dans le dossier des sauvegardes et ne garde que les plus récentes (et une par jour).

    Appelée à chaque démarrage, avant d'ouvrir la base.
    """
    chemin_base = Path(chemin_base)
    if not chemin_base.exists() or chemin_base.stat().st_size == 0:
        return None
    dossier.mkdir(parents=True, exist_ok=True)
    cible = dossier / f"inventaire_{datetime.now():%Y-%m-%d_%H%M%S}.db"
    from . import securite
    if securite.est_chiffre(chemin_base):
        shutil.copy2(chemin_base, cible)          # base chiffrée : la sauvegarde l'est aussi, telle quelle
    else:
        copier_base(chemin_base, cible)
    # Les plus récentes, et la dernière de chaque jour : ouvrir l'appli 14 fois le même jour n'efface pas les
    # sauvegardes des jours d'avant.
    copies = sorted(dossier.glob("inventaire_*.db"))
    par_jour = {f.name[11:21]: f for f in copies}
    gardees = {*copies[-garder:], *list(par_jour.values())[-garder:]}
    for fichier in copies:
        if fichier in gardees:
            continue
        try:
            fichier.unlink()
        except OSError:
            pass
    return cible


def verifier_sauvegarde(chemin: Path, coffre) -> bool:
    """Test d'intégrité d'une sauvegarde chiffrée : elle se déchiffre et la base qu'elle contient est saine."""
    from . import securite
    try:
        cx = sqlite3.connect(":memory:")
        cx.deserialize(securite.dechiffrer_base(Path(chemin).read_bytes(), coffre))
        ok = cx.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        cx.execute("SELECT COUNT(*) FROM achats").fetchone()
        cx.close()
        return ok
    except Exception:  # noqa: BLE001 - toute erreur veut dire « sauvegarde inutilisable »
        return False


def copier_base(source: Path, cible: Path) -> None:
    """Copie cohérente d'une base SQLite, même si elle est ouverte."""
    src = sqlite3.connect(str(source))
    dst = sqlite3.connect(str(cible))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
