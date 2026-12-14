"""C1 - Extraction automatisée depuis un SERVICE WEB (API REST Open-Meteo, historique).

Une requête par département (station = chef-lieu) sur toute la période,
avec reprise sur erreur (retry exponentiel) et cache CSV.
"""
from __future__ import annotations

import time

import pandas as pd
import requests

from predibike import config
from predibike.etl import synthetic
from predibike.logging_config import get_logger

log = get_logger("predibike.etl")

API_URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY = "temperature_2m_mean,precipitation_sum,wind_speed_10m_max"


def fetch_station(lat: float, lon: float, start: str, end: str, retries: int = 3) -> pd.DataFrame:
    params = {
        "latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
        "daily": DAILY, "timezone": "Europe/Paris",
    }
    for attempt in range(retries):
        try:
            resp = requests.get(API_URL, params=params, timeout=60)
            resp.raise_for_status()
            daily = resp.json()["daily"]
            return pd.DataFrame({
                "date": pd.to_datetime(daily["time"]).date,
                "temperature_moy": daily["temperature_2m_mean"],
                "precipitations_mm": daily["precipitation_sum"],
                "vent_max_kmh": daily["wind_speed_10m_max"],
            })
        except (requests.RequestException, KeyError) as exc:
            wait = 2 ** attempt
            log.warning(f"API météo : tentative {attempt + 1} échouée ({exc}), nouvel essai dans {wait}s")
            time.sleep(wait)
    raise RuntimeError("API météo indisponible")


def extract(years: list[int] | None = None) -> pd.DataFrame:
    years = years or config.BAAC_YEARS
    start, end = f"{min(years)}-01-01", f"{max(years)}-12-31"
    cache = config.RAW_DIR / f"meteo_{config.DATA_MODE}_{start}_{end}.csv"
    if cache.exists():
        return pd.read_csv(cache, dtype={"code_dep": str})
    frames = []
    for code_dep, (_nom, lat, lon) in config.DEPARTEMENTS.items():
        try:
            if config.DATA_MODE == "synthetic":
                raise RuntimeError("mode synthétique")
            df = fetch_station(lat, lon, start, end)
        except RuntimeError as exc:
            if config.DATA_MODE != "synthetic" and not config.ALLOW_SYNTHETIC_FALLBACK:
                log.error(f"Météo {code_dep} : API injoignable, aucun repli fictif autorisé ({exc})")
                raise
            log.warning(f"Météo {code_dep} : données synthétiques ({exc})")
            df = synthetic.meteo_daily(lat, lon, start, end)
        df["code_dep"] = code_dep
        frames.append(df)
    meteo = pd.concat(frames, ignore_index=True)
    meteo.to_csv(cache, index=False)
    log.info(f"Météo : {len(meteo)} relevés journaliers")
    return meteo


if __name__ == "__main__":
    print(extract().head())
