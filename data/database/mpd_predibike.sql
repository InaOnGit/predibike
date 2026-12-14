-- =====================================================================
--  PrediBike - Modèle Physique des Données (PostgreSQL 16 + PostGIS)
--  C4 : création de la base, contraintes d'intégrité, index, RGPD
--  Exécuté automatiquement au 1er démarrage du conteneur "db"
--  (/docker-entrypoint-initdb.d).
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS postgis;

-- ---------------------------------------------------------------------
-- Référentiel géographique
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS departement (
    code_dep        VARCHAR(3)  PRIMARY KEY,
    nom             VARCHAR(80) NOT NULL,
    latitude_station  DOUBLE PRECISION,
    longitude_station DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS commune (
    code_insee      CHAR(5)      PRIMARY KEY,
    nom             VARCHAR(120) NOT NULL,
    code_dep        VARCHAR(3)   NOT NULL REFERENCES departement(code_dep),
    population      INTEGER      CHECK (population >= 0),
    superficie_km2  NUMERIC(10,2) CHECK (superficie_km2 > 0),
    densite_hab_km2 NUMERIC(10,1),
    latitude        DOUBLE PRECISION,
    longitude       DOUBLE PRECISION,
    geom            geometry(Point, 4326)
        GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)) STORED
);
CREATE INDEX IF NOT EXISTS idx_commune_dep  ON commune(code_dep);
CREATE INDEX IF NOT EXISTS idx_commune_geom ON commune USING GIST (geom);

-- ---------------------------------------------------------------------
-- Aménagements cyclables par commune (BNAC, data.gouv.fr), un relevé par année de mesure
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS amenagement_cyclable (
    id_amenagement    SERIAL       PRIMARY KEY,
    code_insee        CHAR(5)      NOT NULL REFERENCES commune(code_insee) ON DELETE CASCADE,
    type_amenagement  VARCHAR(60)  NOT NULL,
    annee_mesure      SMALLINT     NOT NULL,
    longueur_km       NUMERIC(8,3) CHECK (longueur_km > 0),
    source_url        TEXT,
    date_collecte     DATE         NOT NULL DEFAULT CURRENT_DATE,
    UNIQUE (code_insee, type_amenagement, annee_mesure)
);
CREATE INDEX IF NOT EXISTS idx_amenagement_commune ON amenagement_cyclable(code_insee, annee_mesure);

-- ---------------------------------------------------------------------
-- Données issues de l'API météo (1 station par département)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS meteo_journaliere (
    id_meteo          SERIAL      PRIMARY KEY,
    code_dep          VARCHAR(3)  NOT NULL REFERENCES departement(code_dep),
    date              DATE        NOT NULL,
    temperature_moy   NUMERIC(4,1),
    precipitations_mm NUMERIC(6,1) CHECK (precipitations_mm >= 0),
    vent_max_kmh      NUMERIC(5,1),
    CONSTRAINT uq_meteo UNIQUE (code_dep, date)
);

-- ---------------------------------------------------------------------
-- Accidents vélo (BAAC) - aucune adresse conservée (minimisation RGPD)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS accident (
    num_acc        VARCHAR(20) PRIMARY KEY,
    date_accident  DATE        NOT NULL,
    heure          SMALLINT    CHECK (heure BETWEEN 0 AND 23),
    code_insee     CHAR(5)     NOT NULL REFERENCES commune(code_insee),
    code_dep       VARCHAR(3)  NOT NULL REFERENCES departement(code_dep),
    lum   SMALLINT, agg  SMALLINT, "int" SMALLINT, atm  SMALLINT, col  SMALLINT,
    catr  SMALLINT, circ SMALLINT, nbv   SMALLINT, vosp SMALLINT, prof SMALLINT,
    plan  SMALLINT, surf SMALLINT, infra SMALLINT, situ SMALLINT,
    vma   SMALLINT CHECK (vma BETWEEN 5 AND 130),
    latitude  DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    grave     SMALLINT NOT NULL CHECK (grave IN (0, 1)),
    geom      geometry(Point, 4326)
        GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)) STORED
);
CREATE INDEX IF NOT EXISTS idx_accident_commune ON accident(code_insee);
CREATE INDEX IF NOT EXISTS idx_accident_date    ON accident(date_accident);
CREATE INDEX IF NOT EXISTS idx_accident_geom    ON accident USING GIST (geom);

-- Usagers cyclistes : données pseudonymisées (tranche d'âge au lieu de l'année de naissance)
CREATE TABLE IF NOT EXISTS usager_velo (
    id_usager       SERIAL      PRIMARY KEY,
    num_acc         VARCHAR(20) NOT NULL REFERENCES accident(num_acc) ON DELETE CASCADE,
    grav            SMALLINT    NOT NULL CHECK (grav BETWEEN 1 AND 4),
    sexe            SMALLINT,
    tranche_age     VARCHAR(10),
    equipement_secu SMALLINT
);
CREATE INDEX IF NOT EXISTS idx_usager_acc ON usager_velo(num_acc);

-- ---------------------------------------------------------------------
-- Application : utilisateurs (agents des collectivités) et prédictions
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS utilisateur (
    id_utilisateur  SERIAL       PRIMARY KEY,
    email           VARCHAR(254) NOT NULL UNIQUE,
    mot_de_passe_hash VARCHAR(100) NOT NULL,         -- bcrypt, jamais de mot de passe en clair
    role            VARCHAR(20)  NOT NULL DEFAULT 'agent' CHECK (role IN ('agent', 'admin')),
    collectivite    VARCHAR(120),
    consentement_rgpd BOOLEAN    NOT NULL DEFAULT FALSE,
    date_creation   TIMESTAMP    NOT NULL DEFAULT NOW(),
    dernier_acces   TIMESTAMP
);

CREATE TABLE IF NOT EXISTS prediction (
    id_prediction   SERIAL       PRIMARY KEY,
    date_prediction TIMESTAMP    NOT NULL DEFAULT NOW(),
    code_insee      CHAR(5)      REFERENCES commune(code_insee),
    id_utilisateur  INTEGER      REFERENCES utilisateur(id_utilisateur) ON DELETE SET NULL,
    variables       TEXT         NOT NULL,           -- JSON des variables d'entrée
    proba_grave     NUMERIC(5,4) NOT NULL CHECK (proba_grave BETWEEN 0 AND 1),
    score_risque    SMALLINT     NOT NULL CHECK (score_risque BETWEEN 0 AND 100),
    version_modele  VARCHAR(60)  NOT NULL,
    feedback_utile  BOOLEAN,                         -- feedback loop MLOps
    feedback_commentaire VARCHAR(500)
);
CREATE INDEX IF NOT EXISTS idx_prediction_date ON prediction(date_prediction);

-- ---------------------------------------------------------------------
-- RGPD : purge automatique (durée de conservation)
--  - comptes inactifs depuis 3 ans supprimés
--  - prédictions détachées de l'utilisateur au-delà de 2 ans
-- ---------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE purge_rgpd()
LANGUAGE SQL AS $$
    UPDATE prediction SET id_utilisateur = NULL
     WHERE date_prediction < NOW() - INTERVAL '2 years';
    DELETE FROM utilisateur
     WHERE COALESCE(dernier_acces, date_creation) < NOW() - INTERVAL '3 years';
$$;

-- Vue d'analyse utilisée par l'API data et Grafana
CREATE OR REPLACE VIEW v_stats_commune AS
SELECT c.code_insee, c.nom, c.code_dep, c.population,
       COUNT(a.num_acc)                                         AS nb_accidents_velo,
       COALESCE(SUM(a.grave), 0)                                AS nb_accidents_graves,
       ROUND(1e4 * COUNT(a.num_acc) / NULLIF(c.population, 0), 2) AS accidents_pour_10k_hab
FROM commune c
LEFT JOIN accident a ON a.code_insee = c.code_insee
GROUP BY c.code_insee, c.nom, c.code_dep, c.population;
