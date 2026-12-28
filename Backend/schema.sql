-- Base de données : lieux accessibles (suit le schéma du compte rendu)
-- Les bases déjà existantes sont mises à niveau automatiquement par database.migrer() AVANT ce script.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS categorie (
    id_categorie  INTEGER PRIMARY KEY AUTOINCREMENT,
    nom           TEXT NOT NULL UNIQUE          -- restaurant, musée, transport...
);

-- Les familles de handicap : Moteur, Visuel, Auditif, Cognitif
CREATE TABLE IF NOT EXISTS handicap (
    id_handicap   INTEGER PRIMARY KEY AUTOINCREMENT,
    nom           TEXT NOT NULL UNIQUE
);

-- Référentiel des critères (33 critères, voir referentiel.py)
CREATE TABLE IF NOT EXISTS critere (
    id_critere    INTEGER PRIMARY KEY AUTOINCREMENT,
    libelle       TEXT NOT NULL,                -- rampe d'accès, boucle magnétique...
    id_handicap   INTEGER NOT NULL REFERENCES handicap(id_handicap),   -- sa famille de handicap
    code          TEXT,                         -- identifiant stable du référentiel : M01, V06... (NULL = hors référentiel)
    type_reponse  TEXT NOT NULL DEFAULT 'booleen' CHECK (type_reponse IN ('booleen', 'descriptif'))
                                                -- 'descriptif' : mesure / nombre / type à conserver (M04, M07, M08, M09, M10, A07, V06)
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_critere_code ON critere(code) WHERE code IS NOT NULL;

CREATE TABLE IF NOT EXISTS lieu (
    id_lieu       INTEGER PRIMARY KEY AUTOINCREMENT,
    nom           TEXT NOT NULL,
    adresse       TEXT NOT NULL,
    ville         TEXT NOT NULL,
    code_postal   TEXT NOT NULL,
    latitude      REAL,
    longitude     REAL,
    description   TEXT,
    id_categorie  INTEGER NOT NULL REFERENCES categorie(id_categorie),
    -- D'où vient l'information (pour citer nos sources) :
    source        TEXT NOT NULL DEFAULT 'Saisie manuelle',   -- 'Acceslibre', 'Données de test'...
    id_source     TEXT,                                      -- identifiant chez la source (uuid Acceslibre)
    url_source    TEXT                                       -- lien vers la fiche d'origine
);

-- Un même lieu Acceslibre ne doit être importé qu'une fois
CREATE UNIQUE INDEX IF NOT EXISTS idx_lieu_source ON lieu(source, id_source);

-- Les informations publiques : une ligne par (lieu, critère).
--   valeur       : 'oui', 'non' ou 'inconnu' (NULL = « non calculée » : une mesure existe mais aucun seuil ne permet
--                  de la convertir en oui/non, ex. largeur de porte 90 cm)
--   valeur_source: valeur exacte de la source, jamais modifiée (NULL = champ absent de l'export, '' = cellule vide)
--   "precision"  : mesure, nombre, type ou description courte liée au critère (90 cm, 1 marche, battante...)
--   description  : description liée au critère (issue d'une contribution validée)
--   information_complementaire : détail supplémentaire sur le critère (ne répond pas forcément au critère)
--   source / date_maj : origine de l'information (Acceslibre, Contribution...) et date de mise à jour
--   id_contribution : contribution validée à l'origine de la ligne (traçabilité)
CREATE TABLE IF NOT EXISTS lieu_critere (
    id_lieu     INTEGER NOT NULL REFERENCES lieu(id_lieu) ON DELETE CASCADE,
    id_critere  INTEGER NOT NULL REFERENCES critere(id_critere),
    "precision" TEXT,
    valeur      TEXT DEFAULT 'oui' CHECK (valeur IN ('oui', 'non', 'inconnu') OR valeur IS NULL),
    valeur_source TEXT,
    description TEXT,
    information_complementaire TEXT,
    source      TEXT NOT NULL DEFAULT 'Acceslibre',
    date_maj    TEXT DEFAULT (datetime('now')),
    id_contribution INTEGER,
    PRIMARY KEY (id_lieu, id_critere)
);

-- Informations complémentaires sur l'établissement dans son ensemble (issues de contributions validées)
CREATE TABLE IF NOT EXISTS lieu_information (
    id_information  INTEGER PRIMARY KEY AUTOINCREMENT,
    id_lieu         INTEGER NOT NULL REFERENCES lieu(id_lieu) ON DELETE CASCADE,
    texte           TEXT NOT NULL,
    source          TEXT NOT NULL DEFAULT 'Contribution',
    date_maj        TEXT NOT NULL DEFAULT (datetime('now')),
    id_contribution INTEGER
);

-- Utilisateurs (compte obligatoire pour contribuer) ; role : 'utilisateur' ou 'moderateur'
CREATE TABLE IF NOT EXISTS utilisateur (
    id_utilisateur  INTEGER PRIMARY KEY AUTOINCREMENT,
    pseudo          TEXT NOT NULL UNIQUE,
    email           TEXT NOT NULL UNIQUE,
    mot_de_passe    TEXT NOT NULL,               -- toujours hashé, jamais en clair
    role            TEXT NOT NULL DEFAULT 'utilisateur'
);

-- Une contribution = une proposition d'un utilisateur, modérée dans son ensemble.
--   type_contribution : 'modification' (lieu existant) ou 'ajout_lieu' (id_lieu NULL tant que non validée)
--   motif             : 'erreur' ou 'complement' (pour une modification)
--   statut            : en_attente | a_preciser | validee | refusee
CREATE TABLE IF NOT EXISTS contribution (
    id_contribution    INTEGER PRIMARY KEY AUTOINCREMENT,
    type_contribution  TEXT NOT NULL DEFAULT 'modification'
                       CHECK (type_contribution IN ('modification', 'ajout_lieu')),
    id_lieu            INTEGER REFERENCES lieu(id_lieu) ON DELETE CASCADE,
    motif              TEXT CHECK (motif IN ('erreur', 'complement') OR motif IS NULL),
    utilisateur_id     INTEGER NOT NULL REFERENCES utilisateur(id_utilisateur),
    source_declaree    TEXT,
    statut             TEXT NOT NULL DEFAULT 'en_attente'
                       CHECK (statut IN ('en_attente', 'a_preciser', 'validee', 'refusee')),
    message_precision  TEXT,                     -- dernière demande de précisions (historique : contribution_echanges)
    date_contribution  TEXT NOT NULL DEFAULT (datetime('now')),
    information_generale TEXT,                   -- information sur l'établissement entier (sans critère)
    nom_propose        TEXT,                     -- proposition d'un nouvel établissement (ajout_lieu)
    adresse_proposee   TEXT,
    ville_proposee     TEXT,
    categorie_proposee TEXT,
    date_decision      TEXT,
    moderateur_id      INTEGER REFERENCES utilisateur(id_utilisateur)
);
CREATE INDEX IF NOT EXISTS idx_contribution_statut ON contribution(statut);
CREATE INDEX IF NOT EXISTS idx_contribution_lieu ON contribution(id_lieu);

-- Une ligne par critère concerné par la contribution (modification comme ajout)
CREATE TABLE IF NOT EXISTS contribution_criteres (
    id_contribution  INTEGER NOT NULL REFERENCES contribution(id_contribution) ON DELETE CASCADE,
    id_critere       INTEGER NOT NULL REFERENCES critere(id_critere),
    valeur_actuelle  TEXT,                       -- valeur publique au moment de la contribution (remplie par le serveur)
    valeur_proposee  TEXT CHECK (valeur_proposee IN ('oui', 'non', 'inconnu') OR valeur_proposee IS NULL),
    description_proposee TEXT,                   -- description / mesure liée au critère
    information_complementaire TEXT,             -- précision supplémentaire sur ce critère
    PRIMARY KEY (id_contribution, id_critere)
);

-- Historique des demandes de précisions, des réponses et des décisions
CREATE TABLE IF NOT EXISTS contribution_echanges (
    id_echange       INTEGER PRIMARY KEY AUTOINCREMENT,
    id_contribution  INTEGER NOT NULL REFERENCES contribution(id_contribution) ON DELETE CASCADE,
    auteur           TEXT NOT NULL,              -- 'utilisateur' ou 'moderateur'
    utilisateur_id   INTEGER REFERENCES utilisateur(id_utilisateur),
    type_echange     TEXT NOT NULL DEFAULT 'message',   -- precision | reponse | validation | refus
    message          TEXT,
    date             TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_echanges_contribution ON contribution_echanges(id_contribution);
