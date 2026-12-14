"""C12 - Tests automatisés du modèle : validation des données, entraînement, évaluation, validation."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from predibike.ml.evaluate import ModelValidationError, compute_metrics, find_best_threshold, validate_metrics
from predibike.ml.features import FEATURES, DataValidationError, prepare_xy, validate_dataset
from predibike.ml.monitoring_stats import build_reference_stats, compute_drift, psi, risk_score
from predibike.ml.recommendations import recommend


# ------------------------------------------------------------------ validation des données
def test_jeu_de_donnees_valide(datasets):
    report = validate_dataset(datasets["dataset_ml"])
    assert report["rows"] >= 200 and 0 < report["positive_rate"] < 1


def test_validation_detecte_colonne_manquante(datasets):
    with pytest.raises(DataValidationError, match="Colonnes manquantes"):
        validate_dataset(datasets["dataset_ml"].drop(columns=["vma"]))


def test_validation_detecte_valeurs_hors_bornes(datasets):
    df = datasets["dataset_ml"].copy()
    df.loc[df.index[:5], "heure"] = 42
    with pytest.raises(DataValidationError, match="heure"):
        validate_dataset(df)


def test_validation_detecte_cible_mono_classe(datasets):
    with pytest.raises(DataValidationError, match="une seule classe"):
        validate_dataset(datasets["dataset_ml"].assign(grave=0))


def test_preparation_xy(datasets):
    X, y = prepare_xy(datasets["dataset_ml"])
    assert list(X.columns) == FEATURES
    assert all(dt == "float64" for dt in X.dtypes) and y.isin([0, 1]).all()


# ------------------------------------------------------------------ entraînement / évaluation
def test_entrainement_compare_xgboost_lightgbm(trained_bundle):
    assert trained_bundle["family"] in {"xgboost", "lightgbm"}
    assert trained_bundle["features"] == FEATURES
    assert 0.05 <= trained_bundle["threshold"] <= 0.95


def test_performances_minimales(trained_bundle):
    m = trained_bundle["metrics"]
    assert m["roc_auc"] >= 0.65, "le modèle doit nettement battre le hasard"
    validate_metrics(m)


def test_predictions_sont_des_probabilites(trained_bundle, datasets):
    X, _ = prepare_xy(datasets["dataset_ml"].head(50))
    proba = trained_bundle["model"].predict_proba(X)[:, 1]
    assert ((proba >= 0) & (proba <= 1)).all()


def test_modele_sensible_a_la_vitesse(trained_bundle, datasets):
    """Test comportemental : à contexte égal, 90 km/h doit être plus risqué que 30 km/h."""
    X, _ = prepare_xy(datasets["dataset_ml"].head(200))
    low, high = X.assign(vma=30.0), X.assign(vma=90.0)
    model = trained_bundle["model"]
    assert model.predict_proba(high)[:, 1].mean() > model.predict_proba(low)[:, 1].mean()


def test_validation_refuse_un_modele_faible():
    with pytest.raises(ModelValidationError):
        validate_metrics({"roc_auc": 0.52, "f1": 0.1})


def test_metriques_et_seuil():
    y = np.array([0, 0, 1, 1])
    m = compute_metrics(y, np.array([0.1, 0.2, 0.8, 0.9]), 0.5)
    assert m["roc_auc"] == 1.0 and m["f1"] == 1.0
    assert 0.2 <= find_best_threshold(y, np.array([0.1, 0.2, 0.8, 0.9])) < 0.8


# ------------------------------------------------------------------ monitoring
def test_psi_detecte_la_derive():
    rng = np.random.default_rng(0)
    ref_df = pd.DataFrame({c: rng.normal(50, 10, 2000) for c in ["heure", "vma", "temperature_moy", "precipitations_mm", "densite_hab_km2"]})
    ref = build_reference_stats(ref_df, rng.uniform(0, 1, 2000))
    stable = compute_drift(ref, ref_df.sample(300, random_state=1), rng.uniform(0, 1, 300))
    shifted = compute_drift(ref, ref_df.assign(vma=ref_df["vma"] + 30).sample(300, random_state=1), rng.uniform(0, 1, 300))
    assert stable["vma"] < 0.1 < 0.2 < shifted["vma"]
    assert psi([0.5, 0.5], [0.5, 0.5]) == pytest.approx(0)


def test_score_de_risque_borne():
    ref = {"proba_quantiles": list(np.linspace(0, 1, 101))}
    assert risk_score(0.0, ref) <= 1 and risk_score(0.999, ref) >= 99 and risk_score(1.0, ref) == 100


# ------------------------------------------------------------------ recommandations
def test_recommandations_route_rapide_sans_piste():
    reco = recommend({"vma": 70, "vosp": 0, "agg": 2, "lum": 1, "heure": 12, "int": 2, "surf": 1,
                      "km_amenagements_10k_hab": 5}, score=80)
    titres = [r["titre"] for r in reco]
    assert "Créer une piste cyclable séparée" in titres and "Passer la voie en zone 30" in titres
    assert reco[0]["priorite"] == 1
