"""Définition des variables du modèle et règles de validation du jeu de données (C12)."""
from __future__ import annotations

import pandas as pd

TARGET = "grave"

# Variables connues AVANT un éventuel accident (pas de fuite de cible : on exclut le type de collision)
FEATURES = [
    "heure", "mois", "jour_semaine",                     # temporel
    "lum", "atm", "surf",                                # conditions
    "agg", "int", "catr", "circ", "nbv", "vosp",         # infrastructure routière
    "prof", "plan", "infra", "situ", "vma",
    "temperature_moy", "precipitations_mm", "vent_max_kmh",   # météo (API)
    "densite_hab_km2",                                         # INSEE
    "km_amenagements_10k_hab", "nb_types_amenagements", "part_securise",  # BNAC (data.gouv.fr)
]

# Règles de validation : (min, max) autorisés, NaN tolérés pour les codes BAAC non renseignés
RANGES = {
    "heure": (0, 23), "mois": (1, 12), "jour_semaine": (0, 6),
    "lum": (1, 5), "atm": (1, 9), "surf": (1, 9), "agg": (1, 2), "int": (1, 9),
    "catr": (1, 9), "circ": (1, 4), "nbv": (0, 12), "vosp": (0, 3), "prof": (1, 4),
    "plan": (1, 4), "infra": (0, 9), "situ": (0, 8), "vma": (5, 130),
    "temperature_moy": (-30, 45), "precipitations_mm": (0, 300), "vent_max_kmh": (0, 200),
    "densite_hab_km2": (0, 30000), "km_amenagements_10k_hab": (0, 1000),
    "nb_types_amenagements": (0, 7), "part_securise": (0, 1),
}
MAX_MISSING_RATE = 0.40
MIN_ROWS = 200


class DataValidationError(ValueError):
    pass


def validate_dataset(df: pd.DataFrame) -> dict:
    """Vérifie schéma, volumétrie, valeurs manquantes, bornes et cible. Lève DataValidationError."""
    errors = []
    missing_cols = [c for c in FEATURES + [TARGET] if c not in df.columns]
    if missing_cols:
        raise DataValidationError(f"Colonnes manquantes : {missing_cols}")
    if len(df) < MIN_ROWS:
        errors.append(f"Volume insuffisant : {len(df)} < {MIN_ROWS}")
    if not set(df[TARGET].dropna().unique()) <= {0, 1}:
        errors.append("La cible doit être binaire (0/1)")
    if df[TARGET].nunique() < 2:
        errors.append("La cible ne contient qu'une seule classe")
    missing = df[FEATURES].isna().mean()
    too_missing = missing[missing > MAX_MISSING_RATE]
    if not too_missing.empty:
        errors.append(f"Trop de valeurs manquantes : {too_missing.round(2).to_dict()}")
    for col, (lo, hi) in RANGES.items():
        values = pd.to_numeric(df[col], errors="coerce").dropna()
        out = ((values < lo) | (values > hi)).sum()
        if out:
            errors.append(f"{col} : {out} valeurs hors [{lo}, {hi}]")
    if errors:
        raise DataValidationError(" | ".join(errors))
    return {"rows": len(df), "positive_rate": float(df[TARGET].mean()), "missing_rate": missing.round(3).to_dict()}


def prepare_xy(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    X = df[FEATURES].apply(pd.to_numeric, errors="coerce").astype("float64")
    y = df[TARGET].astype(int)
    return X, y
