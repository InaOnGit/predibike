"""C1 / C2 - Système BIG DATA : data lake Parquet partitionné + moteur SQL analytique DuckDB.

Les tables BAAC nationales (≈ 50 000 accidents / 120 000 usagers par an) sont stockées en
Parquet colonne, partitionné par année (data/lake/<table>/annee=YYYY/...).
DuckDB interroge directement ces fichiers en SQL, sans chargement préalable en mémoire.
"""
from __future__ import annotations

import shutil

import duckdb
import pandas as pd

from predibike import config
from predibike.logging_config import get_logger

log = get_logger("predibike.etl")

LAKE_COLUMNS = {
    "caracteristiques": ["Num_Acc", "jour", "mois", "an", "hrmn", "lum", "dep", "com", "agg", "atm", "col"],
    "lieux": ["Num_Acc", "catr", "vosp", "surf", "vma"],
    "vehicules": ["Num_Acc", "id_vehicule", "catv"],
    "usagers": ["Num_Acc", "id_vehicule", "grav", "catu"],
}


def build_lake(tables: dict[str, pd.DataFrame]) -> None:
    for name, df in tables.items():
        target = config.LAKE_DIR / name
        if target.exists():
            shutil.rmtree(target)
        cols = [c for c in LAKE_COLUMNS[name] if c in df.columns] + ["annee_fichier"]
        out = df[cols].astype(str).rename(columns={"annee_fichier": "annee"})
        out.to_parquet(target, partition_cols=["annee"], index=False)
        log.info(f"Data lake : {name} -> {len(out)} lignes en Parquet partitionné")


# C2 - requêtes SQL analytiques sur le data lake (dialecte DuckDB)
QUERY_PART_VELO_PAR_DEP = """
WITH acc AS (
    SELECT c.Num_Acc, lpad(c.dep, 2, '0') AS dep, c.annee
    FROM read_parquet('{lake}/caracteristiques/**/*.parquet', hive_partitioning = true) c
),
velo AS (
    SELECT DISTINCT Num_Acc
    FROM read_parquet('{lake}/vehicules/**/*.parquet', hive_partitioning = true)
    WHERE trim(catv) IN ('1', '80')
)
SELECT acc.dep,
       acc.annee,
       COUNT(*)                                        AS nb_accidents,
       COUNT(velo.Num_Acc)                             AS nb_accidents_velo,
       ROUND(100.0 * COUNT(velo.Num_Acc) / COUNT(*), 2) AS part_velo_pct
FROM acc
LEFT JOIN velo USING (Num_Acc)
GROUP BY acc.dep, acc.annee
ORDER BY nb_accidents_velo DESC;
"""

QUERY_GRAVITE_PAR_VMA = """
SELECT CAST(l.vma AS INTEGER)                                        AS vitesse_max,
       COUNT(*)                                                      AS nb_cyclistes,
       ROUND(100.0 * AVG(CASE WHEN trim(u.grav) IN ('2','3') THEN 1 ELSE 0 END), 1) AS taux_grave_pct
FROM read_parquet('{lake}/usagers/**/*.parquet', hive_partitioning = true) u
JOIN read_parquet('{lake}/vehicules/**/*.parquet', hive_partitioning = true) v
  ON u.id_vehicule = v.id_vehicule AND u.Num_Acc = v.Num_Acc
JOIN read_parquet('{lake}/lieux/**/*.parquet', hive_partitioning = true) l
  ON l.Num_Acc = u.Num_Acc
WHERE trim(v.catv) IN ('1', '80') AND TRY_CAST(l.vma AS INTEGER) BETWEEN 10 AND 130
GROUP BY 1
HAVING COUNT(*) > 30
ORDER BY 1;
"""


def query(sql: str) -> pd.DataFrame:
    lake = config.LAKE_DIR.as_posix()
    with duckdb.connect() as con:
        return con.execute(sql.format(lake=lake)).df()


def run_analyses() -> dict[str, pd.DataFrame]:
    res = {
        "part_velo_par_departement": query(QUERY_PART_VELO_PAR_DEP),
        "gravite_par_vitesse_max": query(QUERY_GRAVITE_PAR_VMA),
    }
    for name, df in res.items():
        df.to_csv(config.PROCESSED_DIR / f"bigdata_{name}.csv", index=False)
        log.info(f"Analyse big data '{name}' : {len(df)} lignes")
    return res


if __name__ == "__main__":
    for k, v in run_analyses().items():
        print(k, v.head(10), sep="\n")
