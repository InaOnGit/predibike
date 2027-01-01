# Modèle Physique des Données (C4)

Le MPD reprend le MLD (clés primaires et clés étrangères) et y ajoute le **typage** PostgreSQL.

![MPD PrediBike](img/mpd.png)

Script complet, avec toutes les colonnes, contraintes et index:
[`data/database/mpd_predibike.sql`](../data/database/mpd_predibike.sql), exécuté automatiquement au premier
démarrage du conteneur `db` (PostgreSQL 16 + PostGIS 3.4).

## Clés et types

| Table | Clé primaire | Clés étrangères |
|---|---|---|
| departement | code_dep VARCHAR(3) | |
| commune | code_insee CHAR(5) | code_dep VARCHAR(3) → departement |
| meteo_journaliere | id_meteo SERIAL | code_dep VARCHAR(3) → departement |
| amenagement_cyclable | id_amenagement SERIAL | code_insee CHAR(5) → commune |
| accident | num_acc VARCHAR(20) | code_insee CHAR(5) → commune; code_dep VARCHAR(3) → departement |
| usager_velo | id_usager SERIAL | num_acc VARCHAR(20) → accident |
| utilisateur | id_utilisateur SERIAL | |
| prediction | id_prediction SERIAL | code_insee CHAR(5) → commune; id_utilisateur INTEGER → utilisateur |

Une clé étrangère a toujours le même type que la clé qu'elle référence. Dans `prediction`, les deux clés étrangères
sont facultatives (cardinalité 0,1).

## Choix physiques

| Élément | Choix |
|---|---|
| Codes INSEE | `CHAR(5)` (zéros de tête conservés: `01053`) |
| Codes BAAC | `SMALLINT` (nomenclature 1-9) |
| Géométrie | colonne `geom geometry(Point, 4326)` **générée** depuis latitude/longitude + index `GIST` |
| Intégrité | clés étrangères, `CHECK` (heure 0-23, vma 5-130, grave 0/1, proba 0-1, score 0-100), `UNIQUE` |
| Performance | index sur `accident(code_insee)`, `accident(date_accident)`, `prediction(date_prediction)` |
| Aménagements | `UNIQUE (code_insee, type_amenagement, annee_mesure)`: un relevé par commune, type et année |
| RGPD | procédure `purge_rgpd()` (comptes inactifs 3 ans, prédictions détachées au-delà de 2 ans), à lancer: aucune planification n'est active par défaut |
| Analyse | vue `v_stats_commune` (accidents / 10 000 hab.) utilisée par Grafana |

## Import des données

`src/predibike/etl/load_db.py`: UPSERT des référentiels (`ON CONFLICT DO UPDATE`), rechargement
transactionnel des tables de faits, création du compte administrateur (mot de passe haché bcrypt).

## Ouvrir la base avec DBeaver

Nouvelle connexion PostgreSQL: hôte `localhost`, port `5433` (valeur de `POSTGRES_PORT` dans `.env`; `5432` par défaut),
base `predibike`, utilisateur `predibike`. Le diagramme ER est visible via
*Base de données > Schemas > public > clic droit > View Diagram*.
