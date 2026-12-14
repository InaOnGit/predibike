"""Les vélos à assistance électrique (BAAC catv = 80) font partie du périmètre cycliste."""
from __future__ import annotations

import pandas as pd

from predibike import config
from predibike.etl import clean_aggregate as ca
from predibike.etl.extract_baac import filter_velo_rhone_alpes


def _tables() -> dict[str, pd.DataFrame]:
    # A : vélo classique | B : VAE | C : voiture seule (exclue)
    return {
        "caracteristiques": pd.DataFrame({"Num_Acc": ["A", "B", "C"], "dep": ["69", "38", "69"]}),
        "lieux": pd.DataFrame({"Num_Acc": ["A", "B", "C"]}),
        "vehicules": pd.DataFrame({
            "Num_Acc": ["A", "B", "C"], "id_vehicule": ["A1", "B1", "C1"], "catv": ["1", "80", "7"],
        }),
        "usagers": pd.DataFrame({
            "Num_Acc": ["A", "B", "C"], "id_vehicule": ["A1", "B1", "C1"], "grav": ["3", "4", "1"],
            "sexe": ["1", "2", "1"], "an_nais": ["1990", "1960", "1985"],
        }),
    }


def test_codes_cyclistes_configures():
    assert set(config.CATV_VELO) == {"1", "80"}


def test_filtre_conserve_velo_et_vae_mais_pas_la_voiture():
    out = filter_velo_rhone_alpes(_tables())
    assert set(out["caracteristiques"]["Num_Acc"]) == {"A", "B"}


def test_usagers_vae_comptes_comme_cyclistes():
    tables = _tables()
    accidents = pd.DataFrame({
        "num_acc": ["A", "B", "C"],
        "date_accident": pd.to_datetime(["2023-05-01", "2023-06-01", "2023-07-01"]),
    })
    usagers = ca.clean_usagers_velo(tables, accidents)
    assert sorted(usagers["num_acc"]) == ["A", "B"]
