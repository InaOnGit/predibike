"""Chargement du modèle (Model Registry MLflow, ou export local en secours) et inférence."""
from __future__ import annotations

import json
import os

import joblib
import pandas as pd

from predibike import config
from predibike.logging_config import get_logger
from predibike.ml.features import FEATURES
from predibike.ml.monitoring_stats import risk_score

log = get_logger("predibike.ml")


class ModelService:
    def __init__(self) -> None:
        self.model = None
        self.version = "aucun"
        self.threshold = 0.5
        self.family = None
        self.source = None
        self.reference = None

    @property
    def ready(self) -> bool:
        return self.model is not None

    def load(self) -> ModelService:
        if os.getenv("MODEL_SOURCE", "mlflow") == "mlflow":
            try:
                self._load_from_mlflow()
            except Exception as exc:
                log.warning(f"Registry MLflow indisponible ({exc}) : chargement du modèle local")
        if not self.ready and config.LOCAL_MODEL_PATH.exists():
            bundle = joblib.load(config.LOCAL_MODEL_PATH)
            self.model, self.version = bundle["model"], bundle["version"]
            self.threshold, self.family, self.source = bundle["threshold"], bundle["family"], "local"
        if config.REFERENCE_STATS_PATH.exists():
            self.reference = json.loads(config.REFERENCE_STATS_PATH.read_text())
        log.info(f"Modèle chargé : {self.version} (source={self.source})", extra={"model_version": self.version})
        return self

    def _load_from_mlflow(self) -> None:
        import mlflow
        from mlflow.tracking import MlflowClient

        mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
        client = MlflowClient()
        mv = client.get_model_version_by_alias(config.MODEL_NAME, config.MODEL_ALIAS)
        family = mv.tags.get("family", "xgboost")
        uri = f"models:/{config.MODEL_NAME}@{config.MODEL_ALIAS}"
        loader = mlflow.xgboost if family == "xgboost" else mlflow.lightgbm
        self.model = loader.load_model(uri)
        self.family, self.version, self.source = family, f"{family}-v{mv.version}", "mlflow"
        self.threshold = float(mv.tags.get("decision_threshold", 0.5))

    def predict(self, records: list[dict]) -> list[dict]:
        if not self.ready:
            raise RuntimeError("Aucun modèle chargé")
        X = pd.DataFrame(records).reindex(columns=FEATURES).apply(pd.to_numeric, errors="coerce").astype("float64")
        proba = self.model.predict_proba(X)[:, 1]
        out = []
        for p in proba:
            score = risk_score(float(p), self.reference)
            out.append({
                "proba_grave": round(float(p), 4),
                "score_risque": score,
                "niveau": "élevé" if score >= 70 else "modéré" if score >= 40 else "faible",
                "alerte_gravite": bool(p >= self.threshold),
            })
        return out
