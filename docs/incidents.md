# Journal des incidents techniques (C21)

Chaque incident suit le modèle `.github/ISSUE_TEMPLATE/incident.md` :
détection → analyse → correctif → test de non-régression → documentation.

---

## INC-001 — Colonne `Num_Acc` introuvable pour l'année 2022

- **Détection** : échec du conteneur `etl` (`KeyError: 'Num_Acc'`).
- **Cause** : dans le fichier `carcteristiques-2022.csv`, la clé est nommée `Accident_Id` (et le
  fichier lui-même comporte une faute de frappe).
- **Correctif** : `extract_baac.read_baac_csv` renomme `Accident_Id` → `Num_Acc` ; l'expression régulière
  de détection accepte `caract*` et `carct*`.
- **Non-régression** : extraction réelle 2020-2024 validée (2 483 accidents vélo à l'époque ; 2 718 après les corrections ultérieures, voir INC-007).

## INC-002 — Constructions Docker simultanées en échec sous Windows

- **Détection** : `docker compose up --build` → « Le processus ne peut pas accéder au fichier car il est utilisé par un autre processus ».
- **Cause** : plusieurs services déclaraient `build: .` pour la même image → constructions concurrentes (buildx/bake).
- **Correctif** : seul `api-ia` construit l'image (`build: .`, `pull_policy: build`), les autres services
  la réutilisent (`pull_policy: never`).

## INC-003 — Seuil de décision sur-ajusté, F1 trop faible en CI

- **Détection** : test `test_performances_minimales` en échec (F1 = 0,20 < 0,30).
- **Cause** : le seuil maximisant le F1 était calculé sur les prédictions du jeu d'entraînement (sur-apprentissage).
- **Correctif** : seuil choisi sur les prédictions *out-of-fold* (`cross_val_predict`, 5 plis).
- **Non-régression** : tests au vert (37 à l'époque, 51 aujourd'hui) ; F1 de test 0,61 sur le dernier entraînement réel (run MLflow du 22 décembre 2026).

## INC-004 — Champ `int` de l'API en conflit avec le type Python

- **Détection** : schémas Pydantic incohérents lors de la conception de `/predict`.
- **Cause** : la variable BAAC `int` (intersection) masque le type `int` dans la classe Pydantic.
- **Correctif** : champ exposé sous le nom `intersection`, converti en `int` avant l'inférence (`_to_model_vars`).

## INC-005 — Codes BAAC hors nomenclature

- **Détection** : `DataValidationError` sur des valeurs `-1` et codes inconnus.
- **Correctif** : conversion `-1` → valeur manquante et contrôle des bornes dans `clean_aggregate.py`.
- **Non-régression** : `test_valeurs_baac_non_renseignees_deviennent_nan`.

## INC-006 — Repli silencieux sur des données fictives

- **Détection** : revue du code avant la soutenance : en `DATA_MODE=auto`, une API injoignable (BAAC, INSEE, météo)
  remplaçait les données par un jeu synthétique avec un simple avertissement.
- **Cause** : repli conçu pour la robustesse de la démonstration, mais il pouvait présenter des résultats fictifs comme réels.
- **Correctif** : variable `ALLOW_SYNTHETIC_FALLBACK` (faux par défaut) ; `extract_baac`, `extract_insee` et `extract_meteo`
  lèvent une erreur explicite. Le mode fictif reste réservé aux tests (`DATA_MODE=synthetic`).
- **Non-régression** : `tests/test_sources_reelles.py` (panne simulée des API météo et INSEE).

## INC-007 — Vélos à assistance électrique exclus du périmètre

- **Détection** : revue du filtre `catv == "1"` : seule la bicyclette classique était retenue.
- **Cause** : la nomenclature ONISR distingue les VAE (code 80), en forte hausse (326 véhicules en 2020, 781 en 2024 à l'échelle nationale).
- **Correctif** : constante `config.CATV_VELO = ("1", "80")` utilisée par l'extraction, le nettoyage et les requêtes DuckDB :
  2 737 accidents retenus au lieu de 2 483 (+ 10 %).
- **Non-régression** : `tests/test_velos_vae.py`.

## INC-008 — Source d'aménagements cyclables fictive

- **Détection** : audit des sources : les pages « sites municipaux » étaient générées par un script et ne couvraient que 10 communes ;
  les 2 700 autres communes recevaient 0 km d'aménagement.
- **Correctif** : remplacement par la BNAC (data.gouv.fr, 2 738 communes, 2022-2026), jointure par année d'accident ;
  nouvelles variables `nb_types_amenagements` et `part_securise` ; migration de la base (`data/database/migration_bnac.sql`) ;
  service nginx retiré de la stack ; scraper conservé mais non branché.
- **Non-régression** : `tests/test_amenagements_bnac.py` (nettoyage, jointure par année, panne réseau sans donnée fictive).

## INC-009 — Connexion DBeaver refusée : port 5432 déjà occupé

- **Détection** : DBeaver affichait « authentification par mot de passe échouée pour l'utilisateur predibike »,
  alors que `docker compose exec db psql` fonctionnait avec les mêmes identifiants.
- **Cause** : un PostgreSQL installé sous Windows écoutait déjà sur le port 5432 ; DBeaver se connectait à lui et non au conteneur
  (diagnostic : `Get-NetTCPConnection -LocalPort 5432` puis `Get-Process`).
- **Correctif** : `POSTGRES_PORT=5433` dans `.env` ; DBeaver sur le port 5433.
- **Non-régression** : paramètre documenté dans `.env.example` et le README.

## INC-010 — Pipeline MLOps : image Docker introuvable sur GitHub

- **Détection** : premier push sur GitHub ; le job « Entraînement » du pipeline MLOps échoue en 14 s
  (`No such image: predibike-app:1.0.0`).
- **Cause** : sur un serveur neuf, l'image n'existe pas. Seul le service `api-ia` porte une section `build` : démarrer `db` et `mlflow`
  avec `--build` ne la construisait donc pas, alors que tous les services partagent cette image.
- **Correctif** : `docker compose build api-ia` avant le démarrage (`ml-pipeline.yml`).
- **Non-régression** : le pipeline MLOps passe désormais ses quatre jobs, exécution manuelle #4.

## INC-011 — Stack impossible à démarrer sur GitHub (smoke test et recette)

- **Détection** : « Démarrage de la stack » en échec ; journal du conteneur `init` :
  `sqlite3.OperationalError: unable to open database file`.
- **Cause** : le dossier `data/raw` est monté dans le conteneur, qui tourne sous un utilisateur non administrateur (uid 1000).
  Sur Windows, Docker Desktop laisse tout écrire ; sur le serveur GitHub, le dossier appartient à un autre utilisateur et le conteneur
  ne peut pas y créer de fichier. De plus, le mode `auto` exige le fichier BNAC, volontairement absent du dépôt (taille, licence ODbL).
- **Correctif** : `chmod -R a+rwX data/raw` avant le démarrage et `DATA_MODE=synthetic` pour la CI, le pipeline MLOps et la recette
  (`ci.yml`, `ml-pipeline.yml`, `cd.yml`). L'entraînement sur données réelles reste exécuté en local (MLflow local).
- **Non-régression** : CI verte (6 contrôles sur la pull request) et CD de recette vert (exécution #4 sur `main`).

## INC-012 — Publication de l'image refusée par le registre GitHub

- **Détection** : job « Packaging » en échec à l'étape de publication, après la construction de l'image.
- **Cause** : le nom de l'image reprend l'identifiant du compte GitHub, qui contient des majuscules ; le registre `ghcr.io` n'accepte que des
  minuscules. Cause identifiée par le format du nom, confirmée par la réussite du correctif (journal d'erreur non relu).
- **Correctif** : nom converti en minuscules (`${IMAGE,,}`) et connexion au registre ajoutée au job de déploiement,
  l'image publiée étant privée par défaut.
- **Non-régression** : pipeline MLOps vert sur ses quatre jobs ; image `predibike-api-ia` visible dans les Packages du dépôt.

## INC-013 — Le CD ne démarrait pas après une release

- **Détection** : la release `v1.0.1` était créée mais aucune exécution du workflow CD n'apparaissait.
- **Cause** : deux mécanismes cumulés. (1) Un tag créé avec le `GITHUB_TOKEN` automatique ne déclenche aucun autre workflow
  (protection de GitHub contre les boucles). (2) Le commit de release de semantic-release portait `[skip ci]` dans son message ; le tag
  pointant sur ce commit, GitHub ignorait aussi les workflows qu'il aurait déclenchés.
- **Correctif** : jeton personnel limité au dépôt (secret `RELEASE_TOKEN`, droits Contents / Issues / Pull requests) utilisé par
  `release.yml`, et retrait de `[skip ci]` dans `.releaserc.json`.
- **Non-régression** : la release `v1.0.2` a déclenché le CD toute seule.

## Procédure de diagnostic

```bash
docker compose ps                         # état des services
docker compose logs --tail=100 api-ia     # journaux d'un service
docker compose exec api-ia cat logs/api_ia.log
curl http://localhost:8000/health
```
