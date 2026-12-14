-- =====================================================================
--  Migration : aménagements cyclables issus de la BNAC (data.gouv.fr)
--  À exécuter UNE SEULE FOIS sur une base PostgreSQL déjà créée
--  (une base neuve est créée directement au bon format par mpd_predibike.sql).
-- =====================================================================
BEGIN;

-- Les anciennes lignes provenaient de pages web fictives : on les supprime.
DELETE FROM amenagement_cyclable;

ALTER TABLE amenagement_cyclable
    DROP COLUMN IF EXISTS voie,
    DROP COLUMN IF EXISTS zone_30,
    DROP COLUMN IF EXISTS date_mise_service;

ALTER TABLE amenagement_cyclable ADD COLUMN IF NOT EXISTS annee_mesure SMALLINT NOT NULL;
ALTER TABLE amenagement_cyclable
    ADD CONSTRAINT uq_amenagement UNIQUE (code_insee, type_amenagement, annee_mesure);

DROP INDEX IF EXISTS idx_amenagement_commune;
CREATE INDEX idx_amenagement_commune ON amenagement_cyclable(code_insee, annee_mesure);

COMMIT;
