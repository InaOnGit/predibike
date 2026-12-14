# PrediBike

Application d'aide à la décision budgétaire pour les communes de la
région Rhône-Alpes, basée sur la prédiction du risque d'accident vélo.

Projet réalisé dans le cadre de la certification RNCP Développeur en
Intelligence Artificielle (Simplon).

## Objectif

PrediBike n'est pas une plateforme grand public, mais un outil destiné
aux collectivités : à partir d'un lieu donné, l'application estime un
score de risque d'accident vélo et propose des recommandations
d'aménagement cyclable. L'objectif est d'aider les communes à objectiver
leurs demandes de travaux et à prioriser les investissements auprès de la
région, dans un contexte de budgets limités.

L'application se positionne comme un **composant d'aide à la décision**,
en amont de la validation des projets et des budgets — elle ne remplace
pas l'arbitrage politique ou technique, elle fournit un élément
d'objectivation supplémentaire.

Pour le détail complet du contexte et des choix techniques, voir
[`docs/architecture.md`](docs/architecture.md).

## Démarrage rapide (100 % Docker)

Seul **Docker Desktop** est nécessaire : aucune installation Python sur le poste.
Le dossier est autonome (il contient aussi les vraies données dans `data/raw/`) : on le copie
sur n'importe quel ordinateur et une seule commande suffit.

```bash
docker compose up -d --build
```

Au premier lancement, le service `init` charge automatiquement les données (ETL) et entraîne
XGBoost / LightGBM (≈ 1 min), puis les API et l'application démarrent avec le modèle.
Aux lancements suivants, rien n'est refait.

Commandes facultatives : `docker compose run --rm etl` (recharger les données),
`docker compose run --rm train` (ré-entraîner), `docker compose run --rm tests` (tests),
`docker compose run --rm export-grafana` (panneaux Grafana en PNG dans `captures/grafana`).

| Service | URL | Identifiants par défaut |
|---|---|---|
| Application Streamlit | http://localhost:8501 | admin@predibike.fr / PrediBike2024! |
| API IA (Swagger) | http://localhost:8000/docs | idem |
| API Données (Swagger) | http://localhost:8001/docs | idem |
| MLflow | http://localhost:5000 | — |
| Grafana | http://localhost:3000 | admin / admin |
| Prometheus | http://localhost:9090 | — |
| PostgreSQL/PostGIS (DBeaver) | localhost:5432 (ou `POSTGRES_PORT` du `.env`), base `predibike` | predibike / predibike |

Les identifiants se changent dans un fichier `.env` (voir `.env.example`).

## Structure du dépôt

```
projet/
├── src/predibike/
│   ├── etl/              # C1-C4 : extraction (fichiers, API, SQL, big data), nettoyage, import ; scraper disponible, non branché
│   ├── database/         # modèles ORM de la base
│   ├── ml/               # entraînement XGBoost/LightGBM, évaluation, prédiction, dérive, recommandations
│   ├── api_data/         # C5 : API REST des données
│   ├── api_ia/           # C9 : API REST du modèle
│   ├── app/              # C10/C17 : application Streamlit
│   ├── security.py       # authentification JWT, mots de passe bcrypt
│   ├── monitoring.py     # métriques Prometheus
│   └── logging_config.py # journalisation JSON pseudonymisée
├── data/
│   ├── database/mpd_predibike.sql   # script de création PostgreSQL + PostGIS
│   ├── sql/requetes_extraction.sql  # requêtes SQL d'extraction (C2)
│   └── raw/                         # BAAC, INSEE, météo (cache), amenagements/ (BNAC, non versionné),
│                                    # web/ = pages HTML de test du scraper (aucune donnée réelle)
├── tests/                # pytest : données, modèle, API, monitoring
├── monitoring/           # Prometheus (règles d'alerte) + Grafana (dashboard provisionné)
├── docs/                 # architecture, Merise (MCD/MLD/MPD), RGPD, veille, benchmark, specs, agilité, incidents
├── .github/workflows/    # CI (tests), MLOps (modèle), CD (application), release (semantic-release)
├── Dockerfile, docker-compose.yml, requirements.txt
└── .releaserc.json
```

## Sources de données

| Source | Type | Contenu |
|---|---|---|
| CSV BAAC (data.gouv.fr) | Fichier | Accidents corporels impliquant un vélo ou un VAE (catv 1 et 80), 2020-2024 |
| API météo | API REST publique | Conditions météo au lieu/moment de l'accident |
| BNAC (data.gouv.fr, « linéaire cyclable ») | Fichier CSV | Km d'aménagements cyclables par commune, type et année (2022-2026), licence ODbL |
| Données communales INSEE | Base SQL (SQLite) | Population, superficie par commune (geo.api.gouv.fr) |

Le BAAC est téléchargé automatiquement via l'API data.gouv.fr (années paramétrables,
`BAAC_YEARS=2020-2024` par défaut : format homogène depuis 2019). Les fichiers nationaux
sont stockés dans un **data lake Parquet** interrogé en SQL avec **DuckDB** (volet big data).
La météo provient de l'API Open-Meteo (historique), le référentiel communal de
geo.api.gouv.fr (populations légales INSEE) chargé dans une base SQL source.
**Données réelles uniquement.** Si une source est injoignable, le pipeline s'arrête avec une erreur claire :
aucune donnée fictive n'est substituée (`ALLOW_SYNTHETIC_FALLBACK=false` par défaut). Le jeu fictif
(`DATA_MODE=synthetic`) ne sert qu'aux tests automatisés.

**Aménagements cyclables (BNAC).** Le fichier « commune » (~100 Mo) est cherché dans
`data/raw/amenagements/`, sinon téléchargé depuis data.gouv.fr ; en cas d'échec, le télécharger à la main
sur la page du jeu de données et le placer à cet endroit. Chaque accident est rapproché de la mesure de
sa année (2022-2024) ; 2020-2021 utilisent la mesure 2022. Limites : données déclaratives issues
d'OpenStreetMap, non exhaustives (10 % des accidents sont dans des communes sans aménagement déclaré).

## Stack technique

- **Langage** : Python
- **Données** : PostgreSQL + PostGIS, pandas, Parquet + DuckDB
- **IA** : XGBoost, LightGBM, scikit-learn, MLflow (tracking + model registry)
- **API** : FastAPI (OAuth2 / JWT)
- **Application** : Streamlit
- **CI/CD** : GitHub Actions, Docker, semantic-release
- **Monitoring** : Prometheus, Grafana

## État d'avancement

Voir [`docs/journal.md`](docs/journal.md) pour le suivi détaillé,
semaine par semaine, et [`CHANGELOG.md`](CHANGELOG.md) pour l'historique
des versions (généré automatiquement par semantic-release).

![Dernière version](https://img.shields.io/github/v/release/InaOnGit/predibike?label=version)
![CI](https://github.com/InaOnGit/predibike/actions/workflows/ci.yml/badge.svg)

État actuel : chaîne complète opérationnelle — collecte, base de données,
modèle (XGBoost retenu, ROC-AUC ≈ 0,71 sur le jeu de test et ≈ 0,77 en validation croisée,
2 718 accidents réels 2020-2024),
API, application, CI/CD et monitoring.

## Licence

Projet pédagogique réalisé dans le cadre d'une certification RNCP.
