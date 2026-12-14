"""Aménagements cyclables réels (BNAC, data.gouv.fr) : extraction, nettoyage, jointure par année (C1, C3)."""
from __future__ import annotations

import pandas as pd
import pytest

from predibike import config
from predibike.etl import clean_aggregate as ca
from predibike.etl import extract_amenagements

COMMUNES = pd.DataFrame({"code_insee": ["69123", "38185"]})


def _brut() -> pd.DataFrame:
    return pd.DataFrame({
        "annee": [2022, 2022, 2022, 2022, 2023, 2023],
        "geocode_commune": ["69123", "69123", "69123", "99999", "69123", "38185"],
        "type_amenagement": ["pistes cyclables", "Voies vertes ", "bandes cyclables", "pistes cyclables",
                             "pistes cyclables", "pistes cyclables"],
        "numerateur": [100.0, 20.0, 0.0, 5.0, 130.0, 50.0],
    })


def test_nettoyage_ecarte_zero_km_et_communes_hors_perimetre():
    out = ca.clean_amenagements(_brut(), COMMUNES)
    assert len(out) == 4                      # 0 km et commune 99999 écartés
    assert set(out["code_insee"]) == {"69123", "38185"}
    assert "voies vertes" in set(out["type_amenagement"])  # espaces et casse normalisés


def test_agregat_part_securisee_et_nb_types():
    agg = ca.aggregate_amenagements(ca.clean_amenagements(_brut(), COMMUNES))
    lyon = agg[(agg["code_insee"] == "69123") & (agg["annee_mesure"] == 2022)].iloc[0]
    assert lyon["km_amenagements"] == 120 and lyon["nb_types_amenagements"] == 2
    assert lyon["part_securise"] == 1.0       # pistes + voies vertes = 100 % des km déclarés


@pytest.mark.parametrize("annee_accident, attendue", [(2020, 2022), (2021, 2022), (2022, 2022), (2024, 2024)])
def test_annee_de_mesure_option_c(annee_accident, attendue):
    # série disponible 2022-2026, accidents jusqu'en 2024 : 2025-2026 ne servent jamais à l'entraînement
    annees = pd.Series([annee_accident, 2024])
    res = ca.annee_mesure_retenue(annees, [2022, 2023, 2024, 2025, 2026])
    assert res.iloc[0] == attendue


def test_jeu_ml_utilise_la_mesure_de_l_annee_de_l_accident():
    acc = pd.DataFrame({
        "code_insee": ["69123", "69123"], "code_dep": ["69", "69"],
        "date_accident": [pd.Timestamp("2020-06-01").date(), pd.Timestamp("2023-06-01").date()],
    })
    meteo = pd.DataFrame({"code_dep": ["69", "69"], "date": acc["date_accident"], "temperature_moy": [15.0, 16.0]})
    communes = pd.DataFrame({"code_insee": ["69123"], "population": [100_000], "densite_hab_km2": [1000.0]})
    agg = ca.aggregate_amenagements(ca.clean_amenagements(_brut(), COMMUNES))
    out = ca.build_ml_dataset(acc, communes, meteo, agg)
    # 2020 -> mesure 2022 (120 km) ; 2023 -> mesure 2023 (130 km)
    assert out["km_amenagements"].tolist() == [120.0, 130.0]
    assert out["km_amenagements_10k_hab"].tolist() == [12.0, 13.0]


def test_commune_sans_amenagement_vaut_zero():
    acc = pd.DataFrame({"code_insee": ["38185"], "code_dep": ["38"], "date_accident": [pd.Timestamp("2022-06-01").date()]})
    meteo = pd.DataFrame({"code_dep": ["38"], "date": acc["date_accident"], "temperature_moy": [15.0]})
    communes = pd.DataFrame({"code_insee": ["38185"], "population": [50_000], "densite_hab_km2": [500.0]})
    agg = ca.aggregate_amenagements(ca.clean_amenagements(_brut(), COMMUNES))  # Grenoble : 2023 seulement
    out = ca.build_ml_dataset(acc, communes, meteo, agg)
    assert out.loc[0, ["km_amenagements", "nb_types_amenagements", "part_securise"]].tolist() == [0, 0, 0]


def test_lecture_du_fichier_filtre_les_departements(tmp_path):
    csv = tmp_path / "bnac.csv"
    pd.DataFrame({
        "annee": [2022] * 3, "date_mesure": ["2022-01-01"] * 3, "geocode_commune": ["69123", "75056", "2A004"],
        "libelle_commune": ["Lyon", "Paris", "Ajaccio"], "type_amenagement": ["pistes cyclables"] * 3,
        "valeur": [1.0] * 3, "numerateur": [10.0] * 3, "denominateur": [1000.0] * 3,
    }).to_csv(csv, index=False)
    out = extract_amenagements.read_csv(csv)
    assert out["geocode_commune"].tolist() == ["69123"]


def test_fichier_absent_et_reseau_coupe_leve_une_erreur_sans_donnees_fictives(monkeypatch, tmp_path):
    import requests

    def reseau_coupe(*_a, **_k):
        raise requests.ConnectionError("réseau coupé (simulé)")

    monkeypatch.setattr(config, "DATA_MODE", "auto")
    monkeypatch.setattr(config, "AMENAGEMENTS_CSV", tmp_path / "absent.csv")
    monkeypatch.setattr(requests, "get", reseau_coupe)
    with pytest.raises(RuntimeError, match="data.gouv.fr"):
        extract_amenagements.extract()
