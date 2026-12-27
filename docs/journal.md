# Journal d'avancement

Projet mené seule, à temps partiel (le soir et les jours de cours), de septembre à décembre 2026.
Le suivi se fait par phases, et non par semaines.

| Phase | Réalisé | Difficultés / décisions |
|---|---|---|
| Cadrage | personas, user stories, architecture, MCD / MLD / MPD, script PostGIS | positionnement « aide à la décision » et non décision automatique ; géométrie générée depuis lat/long pour garder un ORM compatible SQLite en test |
| Données | ETL : BAAC (fichiers), Open-Meteo (API), scraping, INSEE (SQL), lac Parquet + DuckDB ; nettoyage, import, API de données | INC-001 (`Accident_Id` en 2022) ; minimisation RGPD : tranche d'âge, pas d'adresse |
| Modèle | benchmark des services IA, MLflow, entraînement XGBoost contre LightGBM ; API IA, recommandations, application Streamlit, accessibilité | INC-003 (seuil de décision sur-ajusté) ; INC-004 |
| Industrialisation | Docker Compose, CI/CD GitHub Actions, semantic-release ; Prometheus, Grafana, alertes, dérive PSI, retour des utilisateurs ; version 1.0.0 | INC-002 |
| Audit avant soutenance (décembre 2026) | données réelles uniquement, vélos à assistance électrique, aménagements BNAC, 51 tests ; versions 1.0.1 à 1.0.3 | INC-006 à INC-013 |

Résultat du modèle retenu (XGBoost, run MLflow du 22 décembre 2026) : ROC-AUC 0,71 en test et 0,77 en validation croisée.
