"""Orchestrateur ETL : extraction (4 sources + big data) -> nettoyage/agrégation -> import BDD.

Usage (dans Docker) :  docker compose run --rm etl
Options :  --no-db   n'importe pas en base (génère seulement data/processed)
"""
from __future__ import annotations

import argparse

from predibike import config
from predibike.etl import (
    bigdata,
    clean_aggregate,
    extract_amenagements,
    extract_baac,
    extract_insee,
    extract_meteo,
    load_db,
)
from predibike.logging_config import get_logger

log = get_logger("predibike.etl")


def run(load_database: bool = True) -> dict:
    log.info(f"Pipeline ETL démarré (mode={config.DATA_MODE}, années={config.BAAC_YEARS})")
    # 1. Extraction
    communes_raw = extract_insee.extract()
    baac_raw = extract_baac.extract_raw()
    bigdata.build_lake(baac_raw)
    bigdata.run_analyses()
    baac = extract_baac.filter_velo_rhone_alpes(baac_raw)
    meteo_raw = extract_meteo.extract()
    amenagements_raw = extract_amenagements.extract()

    # 2. Nettoyage / agrégation
    communes = clean_aggregate.clean_communes(communes_raw)
    meteo = clean_aggregate.clean_meteo(meteo_raw)
    amenagements = clean_aggregate.clean_amenagements(amenagements_raw, communes)
    accidents, usagers = clean_aggregate.clean_accidents(baac, communes)
    dataset = clean_aggregate.build_ml_dataset(
        accidents, communes, meteo, clean_aggregate.aggregate_amenagements(amenagements)
    )
    datasets = {
        "communes": communes, "meteo": meteo, "amenagements": amenagements,
        "accidents": accidents, "usagers": usagers,
    }
    for name, df in {**datasets, "dataset_ml": dataset}.items():
        df.to_csv(config.PROCESSED_DIR / f"{name}.csv", index=False)
    log.info(f"Jeu d'entraînement final : {dataset.shape[0]} lignes, taux d'accidents graves {dataset['grave'].mean():.1%}")

    # 3. Stockage
    if load_database:
        load_db.load(datasets)
    return datasets


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-db", action="store_true")
    run(load_database=not parser.parse_args().no_db)
