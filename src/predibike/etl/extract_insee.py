"""C1 / C2 - Extraction depuis une BASE DE DONNÉES (référentiel communal INSEE, SQLite).

La base source `insee_communes.sqlite` joue le rôle de la base SQL fournie par l'INSEE.
Si elle n'existe pas encore, elle est provisionnée depuis l'API officielle geo.api.gouv.fr
(populations légales INSEE), puis les données sont extraites par REQUÊTE SQL.
"""
from __future__ import annotations

import sqlite3

import pandas as pd
import requests

from predibike import config
from predibike.etl import synthetic
from predibike.logging_config import get_logger

log = get_logger("predibike.etl")

# C2 - requête d'extraction : communes du périmètre, avec densité calculée côté SGBD
SQL_EXTRACTION = """
SELECT c.code_insee,
       c.nom,
       c.code_dep,
       c.population,
       ROUND(c.surface_ha / 100.0, 2)                                 AS superficie_km2,
       ROUND(c.population / NULLIF(c.surface_ha / 100.0, 0), 1)       AS densite_hab_km2,
       c.latitude,
       c.longitude
FROM communes AS c
WHERE c.code_dep IN ({placeholders})
  AND c.population IS NOT NULL
ORDER BY c.population DESC;
"""


def provision_source_db() -> None:
    config.INSEE_SOURCE_DB.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    try:
        if config.DATA_MODE == "synthetic":
            raise RuntimeError("mode synthétique")
        for dep in config.DEPARTEMENTS:
            resp = requests.get(
                "https://geo.api.gouv.fr/communes",
                params={"codeDepartement": dep, "fields": "nom,code,population,surface,centre,codeDepartement"},
                timeout=30,
            )
            resp.raise_for_status()
            for c in resp.json():
                lon, lat = (c.get("centre") or {}).get("coordinates", [None, None])
                rows.append((c["code"], c["nom"], c["codeDepartement"], c.get("population"), c.get("surface"), lat, lon))
    except Exception as exc:
        if config.DATA_MODE != "synthetic" and not config.ALLOW_SYNTHETIC_FALLBACK:
            log.error(f"Référentiel INSEE en ligne indisponible : {exc}")
            raise
        log.warning(f"Référentiel INSEE en ligne indisponible ({exc}) : communes de repli")
        rows = [
            (code, nom, dep, pop, sup * 100, lat, lon)
            for code, nom, dep, pop, sup, lat, lon in synthetic.FALLBACK_COMMUNES
        ]
    with sqlite3.connect(config.INSEE_SOURCE_DB) as cnx:
        cnx.execute("DROP TABLE IF EXISTS communes")
        cnx.execute(
            "CREATE TABLE communes (code_insee TEXT PRIMARY KEY, nom TEXT, code_dep TEXT, "
            "population INTEGER, surface_ha REAL, latitude REAL, longitude REAL)"
        )
        cnx.executemany("INSERT INTO communes VALUES (?,?,?,?,?,?,?)", rows)
    log.info(f"Base source INSEE provisionnée : {len(rows)} communes")


def extract() -> pd.DataFrame:
    if not config.INSEE_SOURCE_DB.exists():
        provision_source_db()
    deps = list(config.DEPARTEMENTS)
    query = SQL_EXTRACTION.format(placeholders=",".join("?" * len(deps)))
    with sqlite3.connect(config.INSEE_SOURCE_DB) as cnx:
        df = pd.read_sql_query(query, cnx, params=deps)
    log.info(f"INSEE : {len(df)} communes extraites par requête SQL")
    return df


if __name__ == "__main__":
    print(extract().head())
