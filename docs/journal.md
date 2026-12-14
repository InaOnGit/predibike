# Journal d'avancement

| Semaine | Réalisé | Difficultés / décisions |
|---|---|---|
| S1 | Cadrage, personas, user stories, veille (AI Act, CNIL) | Positionnement « aide à la décision » et non décision automatique |
| S2 | Architecture, MCD / MLD / MPD, script PostGIS | Géométrie générée depuis lat/long pour garder un ORM compatible SQLite en test |
| S3 | ETL : BAAC (fichiers), Open-Meteo (API), scraping, INSEE (SQL), data lake Parquet + DuckDB | INC-001 (Accident_Id 2022) |
| S4 | Nettoyage / agrégation, import en base, API données | Minimisation RGPD : tranche d'âge, pas d'adresse |
| S5 | Benchmark services IA, MLflow, entraînement XGBoost vs LightGBM | XGBoost retenu (ROC-AUC 0,756 vs 0,736) ; INC-003 |
| S6 | API IA, recommandations, application Streamlit, accessibilité | INC-004 |
| S7 | Docker Compose, CI/CD GitHub Actions, semantic-release | INC-002 |
| S8 | Prometheus, Grafana, alertes, dérive PSI, feedback loop ; version v1.0.0 | — |
| S9 (déc. 2026) | Audit des sources et du périmètre avant soutenance : données réelles uniquement, vélos à assistance électrique, aménagements BNAC, 51 tests | INC-006, INC-007, INC-008, INC-009 |
