# Architecture technique — PrediBike (C15)

## 1. Contexte

Les communes de Rhône-Alpes sollicitent la région pour financer des aménagements cyclables.
Les budgets étant limités, la région souhaite **objectiver** les demandes : PrediBike estime,
pour un lieu et un contexte (voirie, vitesse, éclairage, météo), la probabilité qu'un accident
vélo y soit grave, la traduit en **score de risque 0-100** et propose des **recommandations
d'aménagement** chiffrées (€ / €€ / €€€).

## 2. Architecture applicative

```mermaid
flowchart LR
    subgraph Sources
        BAAC[(CSV BAAC<br/>data.gouv.fr)]
        METEO[[API Open-Meteo]]
        BNAC[(Fichier BNAC<br/>data.gouv.fr)]
        INSEE[(Base SQL INSEE<br/>SQLite)]
    end
    subgraph ETL["Conteneur etl"]
        EX[Extraction] --> LAKE[(Data lake Parquet<br/>+ DuckDB)]
        EX --> CL[Nettoyage / agrégation] --> LD[Import]
    end
    BAAC & METEO & BNAC & INSEE --> EX
    LD --> DB[(PostgreSQL 16<br/>+ PostGIS)]
    CL --> TR["Conteneur train<br/>XGBoost vs LightGBM"]
    TR <--> MLF[MLflow<br/>tracking + registry]
    DB --> APID[API Données<br/>FastAPI :8001]
    MLF --> APIIA[API IA<br/>FastAPI :8000]
    DB <--> APIIA
    APID & APIIA --> APP[Application<br/>Streamlit :8501]
    APIIA & APID --> PROM[Prometheus] --> GRAF[Grafana]
    DB --> GRAF
```

| Composant | Technologie | Rôle |
|---|---|---|
| `db` | PostgreSQL 16 + PostGIS 3.4 | stockage relationnel et géographique |
| `etl` | Python, pandas, requests, DuckDB | collecte, nettoyage, import (job ponctuel) |
| `train` | XGBoost, LightGBM, scikit-learn, MLflow | entraînement, comparaison, enregistrement (job ponctuel) |
| `mlflow` | MLflow 3 (backend SQLite, artefacts servis) | suivi des expériences, registre des modèles |
| `api-data` | FastAPI | exposition REST du jeu de données |
| `api-ia` | FastAPI | inférence, recommandations, feedback, métriques |
| `app` | Streamlit | interface des agents des collectivités |
| `prometheus` / `grafana` | Prometheus 2.55, Grafana 11 | monitoring, alertes, tableaux de bord |

## 3. Architecture technique

- **Conteneurisation intégrale** : une image Python unique (`Dockerfile`) pour tous les composants
  maison, orchestrée par `docker-compose.yml` ; les tâches ponctuelles (`etl`, `train`, `tests`)
  sont dans le profil `jobs`. Aucune dépendance installée sur le poste de développement.
- **Volumes nommés** : `pg_data`, `mlflow_data`, `models`, `app_data`, `logs`, `prometheus_data`, `grafana_data`.
- **Sécurité** : utilisateur non-root dans l'image, OAuth2/JWT sur toutes les routes de données,
  mots de passe bcrypt, secrets passés par variables d'environnement (`.env`, jamais commité),
  validation stricte des entrées (Pydantic), requêtes paramétrées (SQLAlchemy), protection XSRF Streamlit.
- **Flux de modèle** : `train` enregistre le meilleur modèle dans le registry MLflow avec l'alias
  `champion` ; `api-ia` charge `models:/predibike-model@champion` (secours : export local `models/model.joblib`).
  Rechargement à chaud : `POST /model/reload` (rôle admin).

## 4. Choix justifiés

| Besoin | Choix | Alternatives écartées |
|---|---|---|
| Données géographiques | PostGIS (index GIST, `ST_DWithin`) | MongoDB (jointures pauvres), SQLite (pas de spatial natif) |
| Volume national BAAC (~270 000 accidents / 5 ans) | Parquet partitionné + DuckDB | Spark (surdimensionné pour un poste unique) |
| Modèle tabulaire, classes déséquilibrées | XGBoost et LightGBM comparés, `scale_pos_weight` | Réseau de neurones (peu de données, peu explicable) |
| Traçabilité MLOps | MLflow (open source, auto-hébergé) | Azure ML / Vertex AI (coût, hébergement hors UE, voir benchmark) |
| API | FastAPI (OpenAPI auto, Pydantic, async) | Flask (validation manuelle) |
| Interface | Streamlit (prototypage rapide, Python) | React (coût de développement) |
| Monitoring | Prometheus + Grafana | ELK (plus lourd) |

## 5. Modèle IA

- **Cible** : accident grave (au moins un cycliste tué ou hospitalisé) — 39 % des 2 718 accidents vélo
  (vélos classiques et à assistance électrique) de Rhône-Alpes, 2020-2024.
- **Variables (24)** : temporelles, conditions (luminosité, météo, chaussée), infrastructure
  (agglomération, intersection, catégorie de route, voie réservée, vitesse max), météo du jour
  (API), densité de population (INSEE), aménagements cyclables de la commune (BNAC : km par habitant, nombre de types, part de pistes et voies vertes, mesure de l'année de l'accident).
  Le type de collision est exclu (connu seulement après l'accident : fuite de cible).
- **Protocole** : split stratifié 80/20, validation croisée 5 plis (prédictions out-of-fold pour
  choisir le seuil F1), métriques ROC-AUC, PR-AUC, F1, précision, rappel, Brier.
- **Résultat (données réelles)** : XGBoost ROC-AUC ≈ 0,71 (test) et ≈ 0,77 (validation croisée), F1 ≈ 0,61 ;
  LightGBM très proche (ROC-AUC ≈ 0,71).
- **Score de risque** : rang percentile de la probabilité parmi les accidents historiques.
- **Recommandations** : règles métier (guide CEREMA) : zone 30, piste séparée au-delà de 50 km/h, éclairage, intersections…
