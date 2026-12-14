"""Tests de la règle « pas de données inventées » (C1) : si une source réelle est
injoignable, l'extraction s'arrête avec une erreur au lieu de fabriquer des données."""
from __future__ import annotations

import pytest
import requests

from predibike import config
from predibike.etl import extract_insee, extract_meteo


def _api_en_panne(*_args, **_kwargs):
    raise requests.ConnectionError("réseau coupé (simulé)")


@pytest.fixture()
def mode_reel(monkeypatch, tmp_path):
    """Se place en mode « données réelles », sans repli autorisé, dans un dossier temporaire."""
    monkeypatch.setattr(config, "DATA_MODE", "auto")
    monkeypatch.setattr(config, "ALLOW_SYNTHETIC_FALLBACK", False)
    monkeypatch.setattr(config, "RAW_DIR", tmp_path)
    monkeypatch.setattr(config, "INSEE_SOURCE_DB", tmp_path / "insee_test.sqlite")
    monkeypatch.setattr(requests, "get", _api_en_panne)
    monkeypatch.setattr(extract_meteo.time, "sleep", lambda _s: None)  # pas d'attente entre essais


def test_meteo_api_en_panne_leve_une_erreur_sans_donnees_fictives(mode_reel):
    with pytest.raises(RuntimeError, match="API météo indisponible"):
        extract_meteo.extract([2022])


def test_insee_api_en_panne_leve_une_erreur_sans_donnees_fictives(mode_reel):
    with pytest.raises(requests.ConnectionError):
        extract_insee.provision_source_db()
    assert not config.INSEE_SOURCE_DB.exists()  # aucune base fictive n'a été créée
