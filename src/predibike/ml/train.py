"""Entraînement, comparaison et enregistrement des modèles XGBoost et LightGBM (MLflow).

Étapes : validation des données -> split -> entraînement des 2 modèles -> évaluation ->
validation (seuils qualité) -> enregistrement dans le Model Registry MLflow (alias "champion")
-> export local du meilleur modèle (models/model.joblib) + statistiques de référence (drift).

Usage (dans Docker) :  docker compose run --rm train
"""
from __future__ import annotations

import json
from datetime import datetime

import joblib
import lightgbm as lgb
import mlflow
import pandas as pd
import xgboost as xgb
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split

from predibike import config
from predibike.logging_config import get_logger
from predibike.ml.evaluate import ModelValidationError, compute_metrics, find_best_threshold, validate_metrics
from predibike.ml.features import FEATURES, prepare_xy, validate_dataset
from predibike.ml.monitoring_stats import build_reference_stats

log = get_logger("predibike.ml")
SEED = 42


def build_models(pos_weight: float) -> dict:
    return {
        "xgboost": xgb.XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
            min_child_weight=3, scale_pos_weight=pos_weight, eval_metric="auc", random_state=SEED, n_jobs=-1,
        ),
        "lightgbm": lgb.LGBMClassifier(
            n_estimators=300, num_leaves=15, learning_rate=0.05, subsample=0.8, subsample_freq=1,
            colsample_bytree=0.8, min_child_samples=20, scale_pos_weight=pos_weight,
            random_state=SEED, n_jobs=-1, verbose=-1,
        ),
    }


def setup_mlflow() -> bool:
    mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    try:
        mlflow.set_experiment(config.MLFLOW_EXPERIMENT)
        return True
    except Exception as exc:
        log.warning(f"Serveur MLflow injoignable ({exc}) : suivi local sqlite:///mlruns.db")
        mlflow.set_tracking_uri(f"sqlite:///{(config.ROOT_DIR / 'mlruns.db').as_posix()}")
        mlflow.set_experiment(config.MLFLOW_EXPERIMENT)
        return False


def log_model(family: str, model, X_example: pd.DataFrame):
    signature = infer_signature(X_example, model.predict_proba(X_example)[:, 1])
    flavor = mlflow.xgboost if family == "xgboost" else mlflow.lightgbm
    return flavor.log_model(model, name="model", signature=signature, input_example=X_example.head(3))


def train(dataset_path=None) -> dict:
    df = pd.read_csv(dataset_path or config.PROCESSED_DIR / "dataset_ml.csv")
    report = validate_dataset(df)
    log.info(f"Jeu validé : {report['rows']} lignes, {report['positive_rate']:.1%} d'accidents graves")
    X, y = prepare_xy(df)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)
    pos_weight = float((y_train == 0).sum() / max((y_train == 1).sum(), 1))

    setup_mlflow()
    results = {}
    for family, model in build_models(pos_weight).items():
        with mlflow.start_run(run_name=f"{family}-{datetime.now():%Y%m%d-%H%M}") as run:
            mlflow.set_tags({"model_family": family, "projet": "PrediBike", "data_mode": config.DATA_MODE})
            mlflow.log_params({k: v for k, v in model.get_params().items() if isinstance(v, (int, float, str)) and v is not None})
            mlflow.log_params({"n_train": len(X_train), "n_test": len(X_test), "features": len(FEATURES)})

            # validation croisée : prédictions "out-of-fold" -> AUC de CV et choix du seuil sans sur-apprentissage
            cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
            proba_oof = cross_val_predict(model, X_train, y_train, cv=cv, method="predict_proba")[:, 1]
            threshold = find_best_threshold(y_train, proba_oof)
            model.fit(X_train, y_train)
            proba = model.predict_proba(X_test)[:, 1]
            metrics = compute_metrics(y_test, proba, threshold)
            metrics["cv_roc_auc"] = float(roc_auc_score(y_train, proba_oof))
            mlflow.log_metrics(metrics)
            mlflow.log_param("decision_threshold", round(threshold, 4))

            importance = pd.DataFrame({"feature": FEATURES, "importance": model.feature_importances_})
            importance = importance.sort_values("importance", ascending=False)
            mlflow.log_text(importance.to_csv(index=False), "feature_importance.csv")
            mlflow.log_dict(report, "data_validation_report.json")
            info = log_model(family, model, X_test)
            results[family] = {"model": model, "metrics": metrics, "threshold": threshold,
                               "run_id": run.info.run_id, "model_uri": info.model_uri, "proba_test": proba}
            log.info(f"{family} : ROC-AUC={metrics['roc_auc']:.3f} F1={metrics['f1']:.3f} (CV AUC {metrics['cv_roc_auc']:.3f})")

    best_family = max(results, key=lambda k: results[k]["metrics"]["roc_auc"])
    best = results[best_family]
    log.info(f"Meilleur modèle : {best_family}")
    validate_metrics(best["metrics"])  # lève ModelValidationError si sous les seuils -> CI en échec

    version = register(best_family, best)
    bundle = {
        "model": best["model"], "family": best_family, "features": FEATURES, "threshold": best["threshold"],
        "metrics": best["metrics"], "version": f"{best_family}-v{version}", "trained_at": datetime.now().isoformat(),
    }
    joblib.dump(bundle, config.LOCAL_MODEL_PATH)
    ref = build_reference_stats(X_train, best["proba_test"])
    config.REFERENCE_STATS_PATH.write_text(json.dumps(ref, indent=2))
    (config.MODELS_DIR / "model_card.json").write_text(json.dumps(
        {k: v for k, v in bundle.items() if k != "model"} | {"comparaison": {k: v["metrics"] for k, v in results.items()}},
        indent=2, default=str))
    return bundle


def register(family: str, best: dict) -> str:
    """Enregistre le meilleur modèle dans le Model Registry et lui donne l'alias 'champion'."""
    try:
        mv = mlflow.register_model(best["model_uri"], config.MODEL_NAME)
        client = MlflowClient()
        client.set_registered_model_alias(config.MODEL_NAME, config.MODEL_ALIAS, mv.version)
        client.set_model_version_tag(config.MODEL_NAME, mv.version, "family", family)
        client.set_model_version_tag(config.MODEL_NAME, mv.version, "decision_threshold", f"{best['threshold']:.4f}")
        log.info(f"Modèle enregistré : {config.MODEL_NAME} v{mv.version} (alias {config.MODEL_ALIAS})")
        return str(mv.version)
    except Exception as exc:
        log.warning(f"Enregistrement dans le registry impossible : {exc}")
        return "local"


if __name__ == "__main__":
    try:
        out = train()
        print(json.dumps({"version": out["version"], **out["metrics"]}, indent=2))
    except ModelValidationError as err:
        log.error(f"Modèle refusé : {err}")
        raise SystemExit(1) from err
