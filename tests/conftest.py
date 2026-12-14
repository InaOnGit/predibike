"""Fixtures communes : données synthétiques, base SQLite temporaire, modèle entraîné."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="predibike_tests_"))
os.environ["DATA_MODE"] = "synthetic"
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["MLFLOW_TRACKING_URI"] = f"sqlite:///{(_TMP / 'mlflow.db').as_posix()}"
os.environ["MODEL_SOURCE"] = "local"
os.environ["GIT_PYTHON_REFRESH"] = "quiet"
os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"

import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from predibike import config  # noqa: E402
from predibike.etl import clean_aggregate, extract_baac, synthetic  # noqa: E402

ADMIN = (config.ADMIN_EMAIL, config.ADMIN_PASSWORD)


@pytest.fixture(scope="session")
def tmp_dir() -> Path:
    return _TMP


@pytest.fixture(scope="session")
def datasets() -> dict[str, pd.DataFrame]:
    communes = clean_aggregate.clean_communes(
        synthetic.communes_dataframe().assign(densite_hab_km2=lambda d: d.population / d.superficie_km2)
    )
    baac = extract_baac.extract([2022, 2023])
    meteo = pd.concat([
        synthetic.meteo_daily(lat, lon, "2022-01-01", "2023-12-31").assign(code_dep=dep)
        for dep, (_n, lat, lon) in config.DEPARTEMENTS.items()
    ])
    meteo = clean_aggregate.clean_meteo(meteo)
    amenagements = clean_aggregate.clean_amenagements(synthetic.amenagements_bnac(), communes)
    accidents, usagers = clean_aggregate.clean_accidents(baac, communes)
    dataset = clean_aggregate.build_ml_dataset(
        accidents, communes, meteo, clean_aggregate.aggregate_amenagements(amenagements)
    )
    return {"communes": communes, "meteo": meteo, "amenagements": amenagements,
            "accidents": accidents, "usagers": usagers, "dataset_ml": dataset}


@pytest.fixture(scope="session")
def trained_bundle(datasets, tmp_dir):
    """Entraîne XGBoost + LightGBM sur le jeu synthétique, dans un dossier modèles temporaire."""
    from predibike.ml import train

    models_dir = tmp_dir / "models"
    models_dir.mkdir(exist_ok=True)
    config.MODELS_DIR = models_dir
    config.LOCAL_MODEL_PATH = models_dir / "model.joblib"
    config.REFERENCE_STATS_PATH = models_dir / "reference_stats.json"
    path = tmp_dir / "dataset_ml.csv"
    datasets["dataset_ml"].to_csv(path, index=False)
    return train.train(path)


@pytest.fixture(scope="session")
def loaded_db(datasets):
    from predibike.database.session import get_engine
    from predibike.etl.load_db import load

    load({k: v for k, v in datasets.items() if k != "dataset_ml"}, get_engine())
    return get_engine()


def get_token(client) -> str:
    resp = client.post("/auth/token", data={"username": ADMIN[0], "password": ADMIN[1]})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]
