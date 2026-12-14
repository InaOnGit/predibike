# Monitoring du modèle et de l'application (C11, C20)

## Chaîne de supervision

`api-ia` / `api-data` → endpoint `/metrics` (prometheus_client) → **Prometheus** (collecte toutes
les 10 s, règles d'alerte) → **Grafana** (dashboard provisionné « PrediBike - Monitoring ») ;
Grafana lit aussi **PostgreSQL** (prédictions, feedback). Journaux JSON dans `logs/` (volume `logs`)
et `docker compose logs`.

## Métriques

| Métrique | Type | Usage |
|---|---|---|
| `predibike_http_requests_total{service,endpoint,status}` | compteur | trafic, taux d'erreurs |
| `predibike_http_request_duration_seconds` | histogramme | latence p95 |
| `predibike_predictions_total{niveau,model_version}` | compteur | volume et répartition des risques |
| `predibike_proba_grave` | histogramme | distribution des sorties du modèle |
| `predibike_inference_seconds` | histogramme | temps d'inférence |
| `predibike_drift_psi{feature}` | jauge | dérive des données (PSI sur les 200 dernières prédictions vs entraînement) |
| `predibike_model_info{version,source}` | jauge | version servie |
| `predibike_feedback_total{utile}` | compteur | satisfaction (feedback loop) |
| MLflow : roc_auc, pr_auc, f1, precision, recall, brier, cv_roc_auc | runs | performance à chaque entraînement |

## Alertes (monitoring/prometheus/alert_rules.yml)

| Alerte | Condition | Action |
|---|---|---|
| ApiIndisponible | `up == 0` pendant 30 s | redémarrer le service, analyser les logs |
| TauxErreurs5xxEleve | > 5 % sur 5 min | analyser les logs, ouvrir un incident |
| LatenceElevee | p95 > 1 s | profiler, vérifier la base |
| DeriveDonneesForte | PSI > 0.2 | relancer `etl` + `train` (ré-entraînement) |
| ErreursInference | erreur d'inférence | vérifier le modèle servi |
| ModeleNonCharge | métrique absente | `POST /model/reload` ou entraîner |
| InferenceLente | p95 > 250 ms | vérifier les ressources |

Visualisation : http://localhost:9090/alerts et panneau « Alertes actives » de Grafana.

## Journalisation (C20)

Format JSON (horodatage UTC, niveau, route, statut, durée, version du modèle, score), rotation
5 Mo × 3. **RGPD** : e-mails masqués automatiquement, aucune variable personnelle journalisée.
Testé par `tests/test_api.py::test_logs_pseudonymises`.

## Boucle d'amélioration

1. Alerte de dérive ou baisse du taux de feedback « utile » (Grafana).
2. `docker compose run --rm etl` (nouvelles données) puis `docker compose run --rm train`.
3. Le nouveau modèle n'est promu `champion` que s'il passe les seuils (ROC-AUC ≥ 0,60, F1 ≥ 0,30).
4. `POST /model/reload` : mise en service sans interruption.
