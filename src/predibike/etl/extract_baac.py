"""C1 - Extraction automatisée depuis des FICHIERS de données (CSV BAAC, data.gouv.fr).

1. interroge l'API data.gouv.fr pour lister les ressources du jeu BAAC ;
2. télécharge (avec cache local) les 4 fichiers par année : caractéristiques, lieux, véhicules, usagers ;
3. lit les CSV (séparateur ';', encodage variable selon les années) ;
4. filtre les accidents impliquant au moins un vélo (catv = 1 bicyclette ou 80 VAE) dans les départements Rhône-Alpes.
"""
from __future__ import annotations

import re

import pandas as pd
import requests

from predibike import config
from predibike.etl import synthetic
from predibike.logging_config import get_logger

log = get_logger("predibike.etl")

BAAC_DIR = config.RAW_DIR / "baac"
BAAC_DIR.mkdir(parents=True, exist_ok=True)

# Les noms de fichiers varient selon les années (ex. "carcteristiques-2022.csv")
FILE_PATTERNS = {
    "caracteristiques": re.compile(r"^(caract|carct)[a-z]*[-_](\d{4})\.csv$", re.I),
    "lieux": re.compile(r"^lieux[-_](\d{4})\.csv$", re.I),
    "vehicules": re.compile(r"^vehicules[-_](\d{4})\.csv$", re.I),
    "usagers": re.compile(r"^usagers[-_](\d{4})\.csv$", re.I),
}


def list_resources() -> list[dict]:
    url = f"https://www.data.gouv.fr/api/1/datasets/{config.BAAC_DATASET_ID}/"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    return resp.json()["resources"]


def resolve_urls(resources: list[dict], years: list[int]) -> dict[tuple[str, int], str]:
    urls: dict[tuple[str, int], str] = {}
    for res in resources:
        title = res.get("title", "").strip()
        for table, pattern in FILE_PATTERNS.items():
            m = pattern.match(title)
            if m and int(m.groups()[-1]) in years:
                urls.setdefault((table, int(m.groups()[-1])), res["url"])
    return urls


def download(url: str, table: str, year: int) -> str:
    target = BAAC_DIR / f"{table}_{year}.csv"
    if not target.exists():
        log.info(f"Téléchargement {table} {year}")
        with requests.get(url, timeout=120, stream=True) as r:
            r.raise_for_status()
            with open(target, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
    return str(target)


def read_baac_csv(path: str) -> pd.DataFrame:
    for enc in ("utf-8", "latin-1"):
        try:
            df = pd.read_csv(path, sep=";", dtype=str, encoding=enc, low_memory=False)
            break
        except UnicodeDecodeError:
            continue
    df.columns = [c.strip().strip('"').lstrip("﻿") for c in df.columns]
    # 2022 : la clé s'appelle "Accident_Id"
    return df.rename(columns={"Accident_Id": "Num_Acc"})


def local_files(years: list[int]) -> dict[tuple[str, int], str] | None:
    """Fichiers BAAC déjà présents dans data/raw/baac (livrés avec le projet) : aucun téléchargement."""
    files = {(t, y): BAAC_DIR / f"{t}_{y}.csv" for t in FILE_PATTERNS for y in years}
    if all(p.exists() and p.stat().st_size > 0 for p in files.values()):
        return {k: str(v) for k, v in files.items()}
    return None


def extract_real(years: list[int]) -> dict[str, pd.DataFrame]:
    paths = local_files(years)
    if paths:
        log.info(f"BAAC : {len(paths)} fichiers locaux utilisés (data/raw/baac), pas de téléchargement")
    else:
        urls = resolve_urls(list_resources(), years)
        paths = {key: download(url, *key) for key, url in urls.items()}
    tables: dict[str, list[pd.DataFrame]] = {t: [] for t in FILE_PATTERNS}
    for (table, year), path in sorted(paths.items()):
        df = read_baac_csv(path)
        df["annee_fichier"] = year
        tables[table].append(df)
    missing = [t for t, v in tables.items() if not v]
    if missing:
        raise RuntimeError(f"Fichiers BAAC introuvables : {missing}")
    return {t: pd.concat(v, ignore_index=True) for t, v in tables.items()}


def filter_velo_rhone_alpes(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    caract = tables["caracteristiques"].astype({"Num_Acc": str})
    caract["dep"] = caract["dep"].astype(str).str.zfill(2)
    caract = caract[caract["dep"].isin(config.DEPARTEMENTS)]
    vehic = tables["vehicules"].astype({"Num_Acc": str})
    velo_acc = set(vehic.loc[vehic["catv"].astype(str).str.strip().isin(config.CATV_VELO), "Num_Acc"])
    caract = caract[caract["Num_Acc"].isin(velo_acc)]
    keep = set(caract["Num_Acc"])
    out = {"caracteristiques": caract}
    for t in ("lieux", "vehicules", "usagers"):
        df = tables[t].astype({"Num_Acc": str})
        out[t] = df[df["Num_Acc"].isin(keep)]
    log.info(f"{len(caract)} accidents vélo retenus en Rhône-Alpes")
    return out


def extract_raw(years: list[int] | None = None) -> dict[str, pd.DataFrame]:
    """Tables BAAC nationales complètes (tous véhicules, toute la France)."""
    years = years or config.BAAC_YEARS
    if config.DATA_MODE != "synthetic":
        try:
            return extract_real(years)
        except Exception as exc:  # réseau indisponible, format inattendu...
            if not config.ALLOW_SYNTHETIC_FALLBACK:
                log.error(f"Extraction BAAC réelle impossible : {exc}")
                raise
            log.warning(f"Extraction BAAC réelle impossible ({exc}) : bascule sur le jeu synthétique")
    tables = {k: v.astype(str) for k, v in synthetic.baac_tables(years).items()}
    for _name, df in tables.items():
        df["annee_fichier"] = df["Num_Acc"].str[:4].astype(int)
    return tables


def extract(years: list[int] | None = None) -> dict[str, pd.DataFrame]:
    return filter_velo_rhone_alpes(extract_raw(years))


if __name__ == "__main__":
    for name, frame in extract().items():
        out = config.RAW_DIR / f"baac_velo_{name}.csv"
        frame.to_csv(out, index=False)
        print(name, frame.shape, "->", out)
