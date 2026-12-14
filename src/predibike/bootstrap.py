"""Initialisation automatique au `docker compose up` (service "init").

- base vide            -> ETL complet (données réelles livrées dans data/raw, sans téléchargement)
- aucun modèle champion -> entraînement XGBoost / LightGBM + enregistrement MLflow
Idempotent : aux démarrages suivants, rien n'est refait.
"""
from __future__ import annotations

import time

from sqlalchemy import text

from predibike import config
from predibike.database.session import get_engine
from predibike.logging_config import get_logger

log = get_logger("predibike.init")


def database_is_empty() -> bool:
    for _ in range(30):  # attend que PostgreSQL accepte les connexions
        try:
            with get_engine().connect() as cnx:
                return cnx.execute(text("SELECT COUNT(*) FROM accident")).scalar() == 0
        except Exception:
            time.sleep(2)
    raise RuntimeError("Base de données injoignable")


def champion_exists() -> bool:
    import mlflow
    from mlflow.tracking import MlflowClient

    mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    try:
        MlflowClient().get_model_version_by_alias(config.MODEL_NAME, config.MODEL_ALIAS)
        return config.LOCAL_MODEL_PATH.exists()
    except Exception:
        return False


def main() -> None:
    if database_is_empty():
        log.info("Base vide : lancement de l'ETL")
        from predibike.etl.run_pipeline import run

        run(load_database=True)
    else:
        log.info("Base déjà remplie : ETL ignoré")
        from predibike.database.session import get_session_factory
        from predibike.security import ensure_admin

        with get_session_factory()() as db:
            ensure_admin(db)

    if not (config.PROCESSED_DIR / "dataset_ml.csv").exists() and not champion_exists():
        from predibike.etl.run_pipeline import run

        run(load_database=False)
    if champion_exists():
        log.info("Modèle champion déjà enregistré : entraînement ignoré")
    else:
        log.info("Aucun modèle : entraînement XGBoost / LightGBM")
        from predibike.ml.train import train

        train()
    log.info("Initialisation terminée : PrediBike est prêt")


if __name__ == "__main__":
    main()
