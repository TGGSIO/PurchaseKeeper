//! Schéma de la base, copié de l'appli habituelle par `outils/schema.py` : ne pas modifier à la main.

pub const VERSION_SCHEMA: i64 = 10;
pub const CATEGORIES_DEFAUT: [(&str, i64); 17] = [("Informatique", 25), ("Composants PC", 25), ("Réseau", 20), ("Caméras et domotique", 20), ("Audio / voiture", 15), ("Électroménager", 12), ("Outils", 8), ("Sport", 15), ("Jeux vidéo", 20), ("Téléphonie", 30), ("Câbles et accessoires", 25), ("Vêtements", 35), ("Vélo et transport", 12), ("Mobilier", 8), ("Cuisine", 12), ("Abonnements", 100), ("Autre", 15)];
pub const ETATS: [&str; 7] = ["en service", "stocké", "prêté", "en panne", "en réparation", "vendu", "donné"];
pub const SCHEMA: &str = r##"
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
"##;
pub const MIGRATIONS: [(i64, &str); 9] = [
(2, r##"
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
"##),
(3, r##"
CREATE TABLE documents (
    id INTEGER PRIMARY KEY,
    achat_id INTEGER NOT NULL REFERENCES achats(id) ON DELETE CASCADE,
    fichier TEXT NOT NULL,
    nom_original TEXT,
    texte TEXT,             -- texte lu (PDF ou OCR), gardé pour ne pas relire le fichier
    ajoute_le TEXT
);
CREATE INDEX idx_documents_achat ON documents(achat_id);
"##),
(4, r##"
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
"##),
(5, r##"
ALTER TABLE achats ADD COLUMN quantite INTEGER NOT NULL DEFAULT 1;
ALTER TABLE achats ADD COLUMN champs_supposes TEXT NOT NULL DEFAULT '';   -- « nom,categorie_id,marque... »
ALTER TABLE achats ADD COLUMN titre_facture TEXT;                         -- désignation telle qu'écrite sur la facture
"##),
(6, r##"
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
"##),
(7, r##"
ALTER TABLE achats ADD COLUMN lot INTEGER;              -- pièces par lot écrites dans la désignation (« lot de 30 »)
ALTER TABLE factures_attente ADD COLUMN fichiers_joints TEXT;   -- JSON : autres captures d'une même commande
"##),
(8, r##"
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
"##),
(9, r##"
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
"##),
(10, r##"
ALTER TABLE achats ADD COLUMN montants_a_confirmer TEXT;    -- texte de la correction ; NULL : rien à confirmer
"##),
];
