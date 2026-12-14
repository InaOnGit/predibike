"""Jeu de données de secours (mode hors-ligne / CI).

Reproduit le format des fichiers BAAC (caractéristiques, lieux, véhicules, usagers),
de l'API météo et de la base INSEE pour que la chaîne complète tourne sans réseau.
Les valeurs sont générées : elles ne doivent jamais être interprétées comme réelles.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Communes de repli (populations arrondies, ordre de grandeur INSEE)
FALLBACK_COMMUNES = [
    ("69123", "Lyon", "69", 520000, 47.87, 45.7640, 4.8357),
    ("69266", "Villeurbanne", "69", 156000, 14.52, 45.7719, 4.8902),
    ("69259", "Vénissieux", "69", 67000, 15.33, 45.6975, 4.8867),
    ("69029", "Bron", "69", 42000, 10.30, 45.7386, 4.9131),
    ("38185", "Grenoble", "38", 157000, 18.13, 45.1885, 5.7245),
    ("38421", "Saint-Martin-d'Hères", "38", 38000, 9.27, 45.1672, 5.7653),
    ("38151", "Échirolles", "38", 37000, 7.86, 45.1436, 5.7183),
    ("42218", "Saint-Étienne", "42", 173000, 79.97, 45.4397, 4.3872),
    ("42187", "Roanne", "42", 34000, 16.12, 46.0367, 4.0683),
    ("74010", "Annecy", "74", 131000, 66.94, 45.8992, 6.1294),
    ("74281", "Thonon-les-Bains", "74", 36000, 16.21, 46.3705, 6.4794),
    ("73065", "Chambéry", "73", 60000, 20.99, 45.5646, 5.9178),
    ("73011", "Aix-les-Bains", "73", 31000, 12.62, 45.6885, 5.9153),
    ("26362", "Valence", "26", 65000, 36.69, 44.9334, 4.8924),
    ("26198", "Montélimar", "26", 40000, 46.71, 44.5581, 4.7509),
    ("01053", "Bourg-en-Bresse", "01", 42000, 23.86, 46.2052, 5.2255),
    ("01004", "Ambérieu-en-Bugey", "01", 15000, 24.57, 45.9584, 5.3590),
    ("07010", "Annonay", "07", 16000, 21.25, 45.2397, 4.6708),
    ("07186", "Privas", "07", 8000, 12.06, 44.7353, 4.5986),
    ("07019", "Aubenas", "07", 12000, 14.80, 44.6197, 4.3903),
]


def communes_dataframe() -> pd.DataFrame:
    return pd.DataFrame(
        FALLBACK_COMMUNES,
        columns=["code_insee", "nom", "code_dep", "population", "superficie_km2", "latitude", "longitude"],
    )


TYPES_AMENAGEMENT = ["aménagements mixtes", "autre", "bandes cyclables", "double-sens cyclables",
                     "pistes cyclables", "voies bus partagées", "voies vertes"]


def amenagements_bnac(years: tuple[int, ...] = (2022, 2023, 2024, 2025, 2026), seed: int = 7) -> pd.DataFrame:
    """Aménagements cyclables fictifs au format du fichier BNAC (tests uniquement, jamais en production)."""
    rng = np.random.default_rng(seed)
    rows = []
    for code, _nom, _dep, pop, *_ in FALLBACK_COMMUNES:
        for typ in TYPES_AMENAGEMENT:
            base = pop / 1000 * rng.uniform(0.05, 0.5)
            for i, year in enumerate(years):
                rows.append((year, code, typ, round(base * (1 + 0.05 * i), 2)))
    return pd.DataFrame(rows, columns=["annee", "geocode_commune", "type_amenagement", "numerateur"])


def baac_tables(years: list[int], n_per_year: int = 900, seed: int = 42) -> dict[str, pd.DataFrame]:
    """Génère des tables au format BAAC (séparateur ;, noms de colonnes officiels)."""
    rng = np.random.default_rng(seed)
    com = communes_dataframe()
    weights = com["population"] / com["population"].sum()
    caract, lieux, vehic, usagers = [], [], [], []
    for year in years:
        for i in range(n_per_year):
            num_acc = f"{year}{i:08d}"
            c = com.iloc[rng.choice(len(com), p=weights)]
            hour = int(rng.choice(range(24), p=_hour_profile()))
            lum = 1 if 7 <= hour <= 19 else int(rng.choice([3, 4, 5], p=[0.4, 0.2, 0.4]))
            atm = int(rng.choice([1, 2, 3, 5, 8], p=[0.75, 0.12, 0.05, 0.03, 0.05]))
            agg = 2 if c["population"] > 30000 or rng.random() < 0.7 else 1
            vma = int(rng.choice([30, 50, 70, 80, 90], p=[0.25, 0.5, 0.1, 0.1, 0.05] if agg == 2 else [0.05, 0.25, 0.2, 0.4, 0.1]))
            catr = int(rng.choice([1, 2, 3, 4, 7], p=[0.02, 0.05, 0.25, 0.6, 0.08]))
            vosp = int(rng.choice([0, 1, 2, 3], p=[0.65, 0.15, 0.15, 0.05]))
            surf = 1 if atm == 1 else int(rng.choice([1, 2, 7], p=[0.3, 0.6, 0.1]))
            # probabilité de gravité : vitesse, nuit, hors agglomération, absence de piste
            logit = (
                -1.6 + 0.05 * (vma - 50) + 1.0 * (lum != 1) + 1.2 * (agg == 1)
                - 1.0 * (vosp in (1, 2)) + 0.6 * (surf != 1) + 0.4 * (catr in (2, 3))
                + rng.normal(0, 0.3)
            )
            grave = rng.random() < 1 / (1 + np.exp(-logit))
            month = int(rng.integers(1, 13))
            day = int(rng.integers(1, 29))
            lat = c["latitude"] + rng.normal(0, 0.01)
            lon = c["longitude"] + rng.normal(0, 0.01)
            caract.append({
                "Num_Acc": num_acc, "jour": day, "mois": month, "an": year,
                "hrmn": f"{hour:02d}:{int(rng.integers(0, 60)):02d}", "lum": lum,
                "dep": c["code_dep"], "com": c["code_insee"], "agg": agg,
                "int": int(rng.choice([1, 2, 3, 4, 6])), "atm": atm, "col": int(rng.choice([2, 3, 4, 6, 7])),
                "adr": "VOIE SYNTHETIQUE", "lat": f"{lat:.6f}".replace(".", ","), "long": f"{lon:.6f}".replace(".", ","),
            })
            lieux.append({
                "Num_Acc": num_acc, "catr": catr, "voie": "", "circ": int(rng.choice([1, 2, 3])),
                "nbv": int(rng.choice([1, 2, 3, 4])), "vosp": vosp, "prof": int(rng.choice([1, 2, 3])),
                "plan": int(rng.choice([1, 2, 3])), "surf": surf, "infra": int(rng.choice([0, 0, 0, 5, 9])),
                "situ": int(rng.choice([1, 3, 5])), "vma": vma,
            })
            vehic.append({"Num_Acc": num_acc, "id_vehicule": f"{num_acc}A", "num_veh": "A01", "catv": 1, "obsm": 2})
            vehic.append({"Num_Acc": num_acc, "id_vehicule": f"{num_acc}B", "num_veh": "B01", "catv": 7, "obsm": 0})
            grav = int(rng.choice([2, 3])) if grave else int(rng.choice([1, 4], p=[0.2, 0.8]))
            usagers.append({
                "Num_Acc": num_acc, "id_vehicule": f"{num_acc}A", "num_veh": "A01", "place": 1, "catu": 1,
                "grav": grav, "sexe": int(rng.choice([1, 2], p=[0.7, 0.3])),
                "an_nais": int(year - rng.integers(12, 80)), "trajet": int(rng.choice([1, 2, 5])),
                "secu1": int(rng.choice([0, 2, 8])),
            })
            usagers.append({
                "Num_Acc": num_acc, "id_vehicule": f"{num_acc}B", "num_veh": "B01", "place": 1, "catu": 1,
                "grav": 1, "sexe": 1, "an_nais": int(year - rng.integers(18, 80)), "trajet": 5, "secu1": 1,
            })
    return {
        "caracteristiques": pd.DataFrame(caract),
        "lieux": pd.DataFrame(lieux),
        "vehicules": pd.DataFrame(vehic),
        "usagers": pd.DataFrame(usagers),
    }


def meteo_daily(lat: float, lon: float, start: str, end: str, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed + int(lat * 1000))
    dates = pd.date_range(start, end, freq="D")
    doy = dates.dayofyear.to_numpy()
    temp = 12 - 10 * np.cos(2 * np.pi * (doy - 15) / 365) + rng.normal(0, 3, len(dates))
    precip = np.where(rng.random(len(dates)) < 0.3, rng.gamma(2, 3, len(dates)), 0.0)
    wind = np.abs(rng.normal(18, 8, len(dates)))
    return pd.DataFrame({
        "date": dates.date, "temperature_moy": temp.round(1),
        "precipitations_mm": precip.round(1), "vent_max_kmh": wind.round(1),
    })


def _hour_profile() -> list[float]:
    w = np.array([1, 1, 1, 1, 1, 2, 4, 8, 10, 6, 5, 6, 7, 6, 6, 7, 9, 11, 10, 7, 4, 3, 2, 1], dtype=float)
    return list(w / w.sum())
