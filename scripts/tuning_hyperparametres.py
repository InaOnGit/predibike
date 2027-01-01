"""Recherche d'hyperparamètres (GridSearchCV) pour XGBoost et LightGBM, suivie dans MLflow.

Principe, sans fuite de données :
  1. même séparation 80 / 20 stratifiée que l'entraînement (graine 42) ;
  2. la recherche (validation croisée à 5 plis, score ROC-AUC) n'utilise QUE le jeu d'entraînement ;
  3. le jeu de test n'est utilisé qu'une fois, pour comparer la meilleure configuration à la
     configuration de départ ;
  4. le modèle champion n'est PAS modifié : ce script mesure, il ne remplace rien.

Usage (dans Docker) :
  docker compose build train
  docker compose run --rm train python scripts/tuning_hyperparametres.py
"""

from __future__ import annotations

import json
import time
from datetime import datetime

import mlflow
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, train_test_split

from predibike import config
from predibike.ml.evaluate import compute_metrics, find_best_threshold
from predibike.ml.features import prepare_xy, validate_dataset
from predibike.ml.train import SEED, build_models

EXPERIENCE = "predibike-tuning"

GRILLES = {
    "xgboost": {
        "max_depth": [3, 4, 6],
        "learning_rate": [0.03, 0.05, 0.1],
        "n_estimators": [200, 300, 500],
        "min_child_weight": [1, 3, 5],
    },
    "lightgbm": {
        "num_leaves": [7, 15, 31],
        "learning_rate": [0.03, 0.05, 0.1],
        "n_estimators": [200, 300, 500],
        "min_child_samples": [10, 20, 40],
    },
}


def evaluer(modele, X_train, y_train, X_test, y_test, cv) -> dict:
    """Mêmes métriques que l'entraînement : seuil choisi hors échantillon, puis test."""
    proba_oof = cross_val_predict(modele, X_train, y_train, cv=cv, method="predict_proba")[:, 1]
    seuil = find_best_threshold(y_train, proba_oof)
    modele.fit(X_train, y_train)
    metriques = compute_metrics(y_test, modele.predict_proba(X_test)[:, 1], seuil)
    metriques["cv_roc_auc"] = float(roc_auc_score(y_train, proba_oof))
    return metriques


def main() -> None:
    df = pd.read_csv(config.PROCESSED_DIR / "dataset_ml.csv")
    validate_dataset(df)
    X, y = prepare_xy(df)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)
    pos_weight = float((y_train == 0).sum() / max((y_train == 1).sum(), 1))
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)

    mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    mlflow.set_experiment(EXPERIENCE)

    resume = {}
    for famille, base in build_models(pos_weight).items():
        grille = GRILLES[famille]
        nb = 1
        for valeurs in grille.values():
            nb *= len(valeurs)
        print(f"[{famille}] {nb} combinaisons x 5 plis ...", flush=True)

        debut = time.time()
        recherche = GridSearchCV(base.set_params(n_jobs=1), grille, scoring="roc_auc", cv=cv, n_jobs=-1, refit=False)
        recherche.fit(X_train, y_train)
        duree = time.time() - debut
        meilleurs = recherche.best_params_

        # configuration de départ (celle de train.py) et meilleure configuration, mêmes métriques
        depart = evaluer(build_models(pos_weight)[famille], X_train, y_train, X_test, y_test, cv)
        optimise = build_models(pos_weight)[famille].set_params(**meilleurs)
        apres = evaluer(optimise, X_train, y_train, X_test, y_test, cv)

        with mlflow.start_run(run_name=f"{famille}-tuning-{datetime.now():%Y%m%d-%H%M}"):
            mlflow.set_tags({"model_family": famille, "projet": "PrediBike", "type": "gridsearch"})
            mlflow.log_params({f"best_{k}": v for k, v in meilleurs.items()})
            mlflow.log_params({"combinaisons": nb, "plis": 5, "scoring": "roc_auc"})
            mlflow.log_metrics({f"depart_{k}": v for k, v in depart.items()})
            mlflow.log_metrics({f"optimise_{k}": v for k, v in apres.items()})
            mlflow.log_metric("duree_recherche_s", duree)
            mlflow.log_text(
                pd.DataFrame(recherche.cv_results_)[["params", "mean_test_score", "std_test_score", "rank_test_score"]]
                .sort_values("rank_test_score")
                .to_csv(index=False),
                "resultats_grille.csv",
            )
        resume[famille] = {"meilleurs_parametres": meilleurs, "depart": depart, "optimise": apres, "duree_s": round(duree)}

    print("\n=== Résumé (jeu de test, 20 % des accidents) ===")
    for famille, r in resume.items():
        print(f"\n{famille} ({r['duree_s']} s) : {r['meilleurs_parametres']}")
        print(f"  {'métrique':<12}{'départ':>10}{'optimisé':>10}")
        for m in ("roc_auc", "cv_roc_auc", "f1", "recall", "precision"):
            print(f"  {m:<12}{r['depart'][m]:>10.3f}{r['optimise'][m]:>10.3f}")
    chemin = config.MODELS_DIR / "tuning_resume.json"
    chemin.write_text(json.dumps(resume, indent=2, default=str))
    print(f"\nRésumé écrit dans {chemin}. Le modèle champion n'a pas été modifié.")


if __name__ == "__main__":
    main()
