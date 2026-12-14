"""Évaluation et validation du modèle (règles d'acceptation utilisées par les tests et la CI)."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from predibike import config


class ModelValidationError(Exception):
    pass


def find_best_threshold(y_true, proba) -> float:
    """Seuil de décision maximisant le F1 (classes déséquilibrées)."""
    thresholds = np.linspace(0.05, 0.95, 91)
    scores = [f1_score(y_true, proba >= t, zero_division=0) for t in thresholds]
    return float(thresholds[int(np.argmax(scores))])


def compute_metrics(y_true, proba, threshold: float = 0.5) -> dict:
    pred = (np.asarray(proba) >= threshold).astype(int)
    return {
        "roc_auc": float(roc_auc_score(y_true, proba)),
        "pr_auc": float(average_precision_score(y_true, proba)),
        "f1": float(f1_score(y_true, pred, zero_division=0)),
        "precision": float(precision_score(y_true, pred, zero_division=0)),
        "recall": float(recall_score(y_true, pred, zero_division=0)),
        "accuracy": float(accuracy_score(y_true, pred)),
        "brier": float(brier_score_loss(y_true, proba)),
    }


def validate_metrics(metrics: dict, min_auc: float | None = None, min_f1: float | None = None) -> None:
    min_auc = config.MIN_ROC_AUC if min_auc is None else min_auc
    min_f1 = config.MIN_F1 if min_f1 is None else min_f1
    problems = []
    if metrics["roc_auc"] < min_auc:
        problems.append(f"ROC-AUC {metrics['roc_auc']:.3f} < {min_auc}")
    if metrics["f1"] < min_f1:
        problems.append(f"F1 {metrics['f1']:.3f} < {min_f1}")
    if problems:
        raise ModelValidationError(" ; ".join(problems))
