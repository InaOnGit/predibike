# Paramétrage du service d'IA : MLflow Tracking Server + Model Registry (C8)

Suite au benchmark, le service retenu est **MLflow** (open source), déployé en conteneur.

## Cahier des charges

| Exigence | Paramétrage |
|---|---|
| Accessible aux conteneurs `train` et `api-ia` | `--host 0.0.0.0 --port 5000`, réseau Docker `predibike_default`, URI `http://mlflow:5000` |
| Persistance des runs et du registre | `--backend-store-uri sqlite:////mlflow/mlflow.db` sur le volume `mlflow_data` |
| Artefacts (modèles) servis par le serveur | `--serve-artifacts --artifacts-destination /mlflow/artifacts` (pas d'accès disque partagé requis) |
| Sécurité des en-têtes Host (MLflow 3) | `--allowed-hosts "*"`. Limite connue : le port 5000 est publié sur la machine hôte (`5000:5000`) et le serveur n'a pas d'authentification ; adapté à un poste de développement, à restreindre en production (`127.0.0.1:5000:5000` ou proxy authentifié) |
| Supervision | healthcheck `curl http://localhost:5000/health` dans `docker-compose.yml` |
| Version alignée client/serveur | même image `predibike-app` (mlflow 3.18.0 figé dans `requirements.txt`) |

## Connecteurs côté projet

| Connecteur | Fichier | Rôle |
|---|---|---|
| Expérience `predibike-risque-velo` | `ml/train.py` (`setup_mlflow`) | paramètres, métriques, importance des variables, rapport de validation des données |
| Modèle enregistré `predibike-model` | `ml/train.py` (`register`) | nouvelle version + alias `champion` + tags `family`, `decision_threshold` |
| Chargement en production | `ml/predict.py` (`_load_from_mlflow`) | `models:/predibike-model@champion` (secours : `models/model.joblib`) |
| Variables d'environnement | `MLFLOW_TRACKING_URI`, `MLFLOW_EXPERIMENT`, `MODEL_NAME`, `MODEL_ALIAS` | paramétrage sans modifier le code |

## Vérification

1. `docker compose up -d mlflow` puis http://localhost:5000 : l'interface s'affiche.
2. `docker compose run --rm train` : deux runs (xgboost, lightgbm) apparaissent dans l'expérience.
3. Onglet *Models* : `predibike-model`, version N, alias `@champion`.
4. `curl http://localhost:8000/health` : `model_version` = `xgboost-vN`.
