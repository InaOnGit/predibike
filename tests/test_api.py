"""Tests d'intégration des API REST (C5, C9, C11, C20)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from conftest import get_token
from predibike.logging_config import mask_personal_data


@pytest.fixture(scope="module")
def data_client(loaded_db):
    from predibike.api_data.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def ia_client(loaded_db, trained_bundle):
    from predibike.api_ia.main import app

    with TestClient(app) as c:
        yield c


# ------------------------------------------------------------------ API données (C5)
def test_api_data_health(data_client):
    assert data_client.get("/health").json()["status"] == "ok"


def test_api_data_refuse_sans_jeton(data_client):
    assert data_client.get("/communes").status_code == 401


def test_api_data_mauvais_mot_de_passe(data_client):
    assert data_client.post("/auth/token", data={"username": "admin@predibike.fr", "password": "x"}).status_code == 401


def test_api_data_communes_et_stats(data_client):
    h = {"Authorization": f"Bearer {get_token(data_client)}"}
    communes = data_client.get("/communes", headers=h, params={"nom": "lyon"}).json()
    assert communes[0]["code_insee"] == "69123"
    stats = data_client.get("/communes/69123/stats", headers=h).json()
    assert stats["nb_accidents_velo"] > 0 and stats["km_amenagements"] > 0
    assert data_client.get("/communes/99999", headers=h).status_code == 404


def test_api_data_accidents_pagination(data_client):
    h = {"Authorization": f"Bearer {get_token(data_client)}"}
    page = data_client.get("/accidents", headers=h, params={"limit": 10, "offset": 5, "grave": True}).json()
    assert len(page["items"]) == 10 and page["total"] > 10
    assert all(a["grave"] == 1 for a in page["items"])
    assert data_client.get("/accidents", headers=h, params={"limit": 5000}).status_code == 422


# ------------------------------------------------------------------ API IA (C9)
def test_api_ia_health_et_modele(ia_client):
    assert ia_client.get("/health").json()["status"] == "ok"
    h = {"Authorization": f"Bearer {get_token(ia_client)}"}
    info = ia_client.get("/model/info", headers=h).json()
    assert info["source"] == "local" and info["famille"] in {"xgboost", "lightgbm"}


def test_api_ia_predict(ia_client):
    h = {"Authorization": f"Bearer {get_token(ia_client)}"}
    body = [{"heure": 18, "mois": 6, "jour_semaine": 4, "vma": 50}, {"heure": 2, "mois": 1, "jour_semaine": 6, "vma": 90, "agg": 1}]
    res = ia_client.post("/predict", headers=h, json=body).json()
    assert len(res) == 2 and all(0 <= r["proba_grave"] <= 1 and 0 <= r["score_risque"] <= 100 for r in res)


def test_api_ia_validation_des_entrees(ia_client):
    h = {"Authorization": f"Bearer {get_token(ia_client)}"}
    assert ia_client.post("/predict", headers=h, json=[{"heure": 30, "mois": 6, "jour_semaine": 1}]).status_code == 422


def test_api_ia_predict_lieu_et_feedback(ia_client):
    h = {"Authorization": f"Bearer {get_token(ia_client)}"}
    res = ia_client.post("/predict/lieu", headers=h, json={"code_insee": "69123", "date": "2024-06-14", "heure": 18, "vma": 50}).json()
    assert res["commune"] == "Lyon" and res["recommandations"]
    assert res["variables"]["temperature_moy"] is not None  # météo complétée depuis la base
    fb = ia_client.post(f"/feedback/{res['id_prediction']}", headers=h, json={"utile": True})
    assert fb.status_code == 200


# ------------------------------------------------------------------ monitoring (C11 / C20)
def test_metriques_prometheus_exposees(ia_client):
    h = {"Authorization": f"Bearer {get_token(ia_client)}"}
    ia_client.post("/predict", headers=h, json=[{"heure": 8, "mois": 3, "jour_semaine": 0}])
    text = ia_client.get("/metrics").text
    for metric in ("predibike_predictions_total", "predibike_inference_seconds", "predibike_http_requests_total", "predibike_model_info"):
        assert metric in text


def test_logs_pseudonymises():
    assert mask_personal_data("connexion de jean.dupont@lyon.fr") == "connexion de j***@lyon.fr"
