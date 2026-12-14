-- =====================================================================
--  C2 - Requêtes SQL d'extraction (PostgreSQL / PostGIS)
--  À exécuter dans DBeaver (connexion localhost:5432, base predibike)
-- =====================================================================

-- 1. Accidents vélo par commune et par année, avec taux de gravité
SELECT c.nom,
       EXTRACT(YEAR FROM a.date_accident)::int        AS annee,
       COUNT(*)                                       AS nb_accidents,
       SUM(a.grave)                                   AS nb_graves,
       ROUND(100.0 * AVG(a.grave), 1)                 AS taux_grave_pct
FROM accident a
JOIN commune c ON c.code_insee = a.code_insee
GROUP BY c.nom, annee
HAVING COUNT(*) >= 5
ORDER BY c.nom, annee;

-- 2. Communes de plus de 20 000 habitants les plus accidentogènes (pour 10 000 hab.)
SELECT nom, population, nb_accidents_velo, accidents_pour_10k_hab
FROM v_stats_commune
WHERE population > 20000
ORDER BY accidents_pour_10k_hab DESC
LIMIT 15;

-- 3. Jointure multi-sources : accident x météo du jour x aménagements de la commune
SELECT a.num_acc, a.date_accident, c.nom, a.vma, a.grave,
       m.temperature_moy, m.precipitations_mm,
       COALESCE(am.km, 0) AS km_amenagements
FROM accident a
JOIN commune c            ON c.code_insee = a.code_insee
LEFT JOIN meteo_journaliere m ON m.code_dep = a.code_dep AND m.date = a.date_accident
LEFT JOIN (
    SELECT code_insee, annee_mesure, SUM(longueur_km) AS km
    FROM amenagement_cyclable
    GROUP BY code_insee, annee_mesure
) am ON am.code_insee = a.code_insee
   -- mesure de l'année de l'accident, bornée à la série disponible (2022-2024 pour l'entraînement)
   AND am.annee_mesure = LEAST(GREATEST(EXTRACT(YEAR FROM a.date_accident)::int, 2022), 2024)
WHERE a.date_accident >= DATE '2023-01-01';

-- 4. Gravité selon la pluie (fonction fenêtre : part de chaque catégorie)
SELECT CASE WHEN m.precipitations_mm >= 5 THEN 'pluie forte'
            WHEN m.precipitations_mm > 0  THEN 'pluie faible'
            ELSE 'sec' END                               AS meteo,
       COUNT(*)                                          AS nb_accidents,
       ROUND(100.0 * AVG(a.grave), 1)                    AS taux_grave_pct,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS part_pct
FROM accident a
JOIN meteo_journaliere m ON m.code_dep = a.code_dep AND m.date = a.date_accident
GROUP BY 1
ORDER BY 2 DESC;

-- 5. Requête spatiale PostGIS : accidents à moins de 500 m du centre de Lyon
SELECT a.num_acc, a.date_accident, a.grave,
       ROUND(ST_Distance(a.geom::geography, c.geom::geography)) AS distance_m
FROM accident a
JOIN commune c ON c.code_insee = '69123'
WHERE a.geom IS NOT NULL
  AND ST_DWithin(a.geom::geography, c.geom::geography, 500)
ORDER BY distance_m;

-- 6. Usagers cyclistes par tranche d'âge (données pseudonymisées)
SELECT u.tranche_age,
       COUNT(*)                                                   AS nb_cyclistes,
       ROUND(100.0 * AVG(CASE WHEN u.grav IN (2, 3) THEN 1 ELSE 0 END), 1) AS taux_tues_hospitalises_pct
FROM usager_velo u
GROUP BY u.tranche_age
ORDER BY u.tranche_age;

-- 7. Suivi de la feedback loop : prédictions et avis utilisateurs par version de modèle
SELECT version_modele,
       COUNT(*)                                   AS nb_predictions,
       ROUND(AVG(score_risque), 1)                AS score_moyen,
       COUNT(feedback_utile)                      AS nb_avis,
       ROUND(100.0 * AVG(feedback_utile::int), 1) AS pct_avis_utiles
FROM prediction
GROUP BY version_modele
ORDER BY version_modele;
