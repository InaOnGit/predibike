"""C1 - Extraction depuis un FICHIER open data : aménagements cyclables par commune (BNAC).

Source : data.gouv.fr, jeu « Linéaire cyclable pour 1000 habitants » (BNAC, export OpenStreetMap
diffusé par Geovelo, licence ODbL). Une ligne par commune, année de mesure et type d'aménagement ;
`numerateur` = kilomètres d'aménagements, `denominateur` = population.

1. utilise le fichier local data/raw/amenagements/ s'il existe (pas de téléchargement) ;
2. sinon le télécharge depuis l'API data.gouv.fr (fichier « commune ») ;
3. lit le CSV par blocs et ne garde que les communes des départements du périmètre.
Aucune donnée n'est inventée : sans fichier ni réseau, l'extraction s'arrête avec une erreur.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import requests

from predibike import config
from predibike.etl import synthetic
from predibike.logging_config import get_logger

log = get_logger("predibike.etl")

COLONNES = ["annee", "geocode_commune", "type_amenagement", "numerateur"]


def find_resource_url() -> str:
    """URL du fichier « commune » dans les ressources du jeu de données (API data.gouv.fr)."""
    resp = requests.get(f"https://www.data.gouv.fr/api/1/datasets/{config.AMENAGEMENTS_DATASET}/", timeout=30)
    resp.raise_for_status()
    for res in resp.json()["resources"]:
        title = res.get("title", "").strip().lower()
        if res.get("format", "").lower() == "csv" and re.search(r"commune(\.csv)?$", title):
            return res["url"]
    raise RuntimeError("Fichier « commune » introuvable dans le jeu de données data.gouv.fr")


def download(target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    log.info("Téléchargement des aménagements cyclables (BNAC, fichier commune)")
    with requests.get(find_resource_url(), timeout=300, stream=True) as r:
        r.raise_for_status()
        with open(target, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)


def read_csv(path: Path) -> pd.DataFrame:
    """Lecture par blocs (fichier de ~100 Mo pour toute la France) avec filtre sur les départements."""
    deps = set(config.DEPARTEMENTS)
    parts = []
    for chunk in pd.read_csv(path, usecols=COLONNES, dtype={"geocode_commune": str}, chunksize=200_000):
        parts.append(chunk[chunk["geocode_commune"].str.zfill(5).str[:2].isin(deps)])
    return pd.concat(parts, ignore_index=True)


def extract() -> pd.DataFrame:
    if config.DATA_MODE == "synthetic":
        return synthetic.amenagements_bnac()
    path = config.AMENAGEMENTS_CSV
    if not path.exists():
        try:
            download(path)
        except Exception as exc:
            path.unlink(missing_ok=True)  # pas de fichier partiel
            log.error(f"Aménagements cyclables indisponibles : {exc}")
            raise RuntimeError(
                f"Fichier absent ({path}) et téléchargement impossible ({exc}). "
                f"Téléchargez le fichier « commune » sur {config.AMENAGEMENTS_URL} et placez-le à cet endroit."
            ) from exc
    df = read_csv(path)
    log.info(
        f"Aménagements (BNAC) : {len(df)} lignes, {df['geocode_commune'].nunique()} communes, "
        f"années {int(df['annee'].min())}-{int(df['annee'].max())}"
    )
    return df


if __name__ == "__main__":
    print(extract().head())
