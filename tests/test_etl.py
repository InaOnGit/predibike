"""Tests des étapes d'extraction et de préparation des données (C1, C3, C12)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from predibike import config
from predibike.etl import clean_aggregate as ca
from predibike.etl.scrape_amenagements import parse_page, scrape


@pytest.mark.parametrize("raw, expected", [("2,4 km", 2.4), ("850 m", 0.85), ("1.5 km", 1.5), ("n/a", None), (None, None)])
def test_longueur_km_homogeneise_les_unites(raw, expected):
    assert ca._longueur_km(raw) == expected


def test_normalisation_code_insee():
    codes = pd.Series(["1053", "69381", "69123", "38185.0"])
    assert ca.normalize_code_insee(codes).tolist() == ["01053", "69123", "69123", "38185"]


def test_valeurs_baac_non_renseignees_deviennent_nan():
    out = ca._num(pd.Series(["-1", " 3", "45,76", "abc"]))
    assert out.isna().tolist() == [True, False, False, True]
    assert out.iloc[2] == pytest.approx(45.76)


def test_scraping_suit_la_pagination():
    lyon = str(config.RAW_DIR / "web" / "lyon.html")
    rows, nxt = parse_page(open(lyon, encoding="utf-8").read(), lyon)
    assert rows and all(r["code_insee"] == "69123" for r in rows)
    assert nxt.endswith("lyon-2.html")
    df = scrape([lyon])
    assert {Path(u).name for u in df["source_url"]} == {"lyon.html", "lyon-2.html", "lyon-3.html"}



def test_nettoyage_meteo_borne_les_valeurs():
    raw = pd.DataFrame({"code_dep": ["69", "69", "38"], "date": ["2024-01-01", "2024-01-01", "2024-01-02"],
                        "temperature_moy": [5, 5, 80], "precipitations_mm": [None, None, 2], "vent_max_kmh": [10, 10, 10]})
    out = ca.clean_meteo(raw)
    assert len(out) == 1 and out.iloc[0]["precipitations_mm"] == 0


def test_accidents_et_usagers_rgpd(datasets):
    acc, usagers = datasets["accidents"], datasets["usagers"]
    assert acc["num_acc"].is_unique
    assert set(acc["grave"].unique()) <= {0, 1}
    assert "adr" not in acc.columns            # pas d'adresse conservée
    assert "an_nais" not in usagers.columns    # pas d'année de naissance exacte
    assert set(usagers["tranche_age"]) <= {"0-17", "18-29", "30-44", "45-64", "65+", "inconnu"}


def test_jeu_final_contient_toutes_les_sources(datasets):
    df = datasets["dataset_ml"]
    for col in ("temperature_moy", "densite_hab_km2", "km_amenagements_10k_hab", "vma", "grave"):
        assert col in df.columns
    assert df["temperature_moy"].notna().mean() > 0.95
