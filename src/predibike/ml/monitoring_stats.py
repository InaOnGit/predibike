"""C11 - Statistiques de référence et détection de dérive (PSI, Population Stability Index).

PSI < 0.1 : stable ; 0.1-0.2 : dérive modérée ; > 0.2 : dérive forte -> alerte Prometheus/Grafana.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DRIFT_FEATURES = ["heure", "vma", "temperature_moy", "precipitations_mm", "densite_hab_km2"]
N_BINS = 10


def _edges(values: np.ndarray) -> list[float]:
    qs = np.unique(np.nanquantile(values, np.linspace(0, 1, N_BINS + 1)))
    if len(qs) < 3:
        qs = np.array([np.nanmin(values) - 1, np.nanmedian(values), np.nanmax(values) + 1])
    qs[0], qs[-1] = -np.inf, np.inf
    return qs.tolist()


def _proportions(values, edges) -> list[float]:
    values = np.asarray(values, dtype=float)
    values = values[~np.isnan(values)]
    counts, _ = np.histogram(values, bins=edges)
    return (counts / max(counts.sum(), 1)).tolist()


def build_reference_stats(X_train: pd.DataFrame, proba_ref) -> dict:
    ref = {"features": {}, "proba_quantiles": np.quantile(proba_ref, np.linspace(0, 1, 101)).tolist()}
    for col in DRIFT_FEATURES:
        values = X_train[col].to_numpy(dtype=float)
        edges = _edges(values)
        ref["features"][col] = {"edges": edges, "proportions": _proportions(values, edges)}
    edges = _edges(np.asarray(proba_ref))
    ref["proba"] = {"edges": edges, "proportions": _proportions(proba_ref, edges)}
    return ref


def psi(expected: list[float], actual: list[float], eps: float = 1e-4) -> float:
    e = np.clip(np.asarray(expected), eps, None)
    a = np.clip(np.asarray(actual), eps, None)
    return float(np.sum((a - e) * np.log(a / e)))


def compute_drift(ref: dict, recent: pd.DataFrame, recent_proba) -> dict[str, float]:
    out = {}
    for col, spec in ref["features"].items():
        if col in recent:
            out[col] = psi(spec["proportions"], _proportions(recent[col].to_numpy(dtype=float), spec["edges"]))
    out["proba"] = psi(ref["proba"]["proportions"], _proportions(recent_proba, ref["proba"]["edges"]))
    return out


def risk_score(proba: float, ref: dict | None) -> int:
    """Score 0-100 = rang percentile de la probabilité parmi les accidents historiques."""
    if not ref:
        return int(round(100 * proba))
    return int(np.searchsorted(ref["proba_quantiles"], proba, side="right").clip(0, 100))
