# Modèle Physique des Données (C4)

Script complet : [`data/database/mpd_predibike.sql`](../data/database/mpd_predibike.sql),
exécuté automatiquement au premier démarrage du conteneur `db` (PostgreSQL 16 + PostGIS 3.4).

## Choix physiques

| Élément | Choix |
|---|---|
| Codes INSEE | `CHAR(5)` (zéros de tête conservés : `01053`) |
| Codes BAAC | `SMALLINT` (nomenclature 1-9) |
| Géométrie | colonne `geom geometry(Point, 4326)` **générée** depuis latitude/longitude + index `GIST` |
| Intégrité | clés étrangères, `CHECK` (heure 0-23, vma 5-130, grave 0/1, proba 0-1, score 0-100), `UNIQUE` |
| Performance | index sur `accident(code_insee)`, `accident(date_accident)`, `prediction(date_prediction)` |
| RGPD | procédure `purge_rgpd()` (comptes inactifs 3 ans, anonymisation des prédictions > 2 ans) |
| Analyse | vue `v_stats_commune` (accidents / 10 000 hab.) utilisée par Grafana |

## Import des données

`src/predibike/etl/load_db.py` : UPSERT des référentiels (`ON CONFLICT DO UPDATE`), rechargement
transactionnel des tables de faits, création du compte administrateur (mot de passe haché bcrypt).

## Ouvrir la base avec DBeaver

Nouvelle connexion PostgreSQL : hôte `localhost`, port `5432`, base `predibike`,
utilisateur `predibike`, mot de passe `predibike`. Le diagramme ER est visible via
*Base de données > Schemas > public > clic droit > View Diagram*.
