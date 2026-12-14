"""C4 - Import programmé du jeu de données nettoyé dans la base PostgreSQL/PostGIS.

- référentiels (département, commune) : UPSERT (idempotent, ne casse pas les prédictions existantes)
- données de faits (accidents, usagers, météo, aménagements) : rechargement complet en transaction
"""
from __future__ import annotations

import pandas as pd
from sqlalchemy import delete
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from predibike import config
from predibike.database.models import (
    Accident,
    AmenagementCyclable,
    Base,
    Commune,
    Departement,
    MeteoJournaliere,
    UsagerVelo,
)
from predibike.database.session import get_engine
from predibike.logging_config import get_logger
from predibike.security import ensure_admin

log = get_logger("predibike.etl")


def _records(df: pd.DataFrame) -> list[dict]:
    return df.astype(object).where(pd.notna(df), None).to_dict("records")


def _upsert(conn, model, df: pd.DataFrame, pk: str) -> None:
    rows = _records(df)
    if not rows:
        return
    dialect = postgresql if conn.dialect.name == "postgresql" else sqlite
    for i in range(0, len(rows), 1000):
        stmt = dialect.insert(model).values(rows[i:i + 1000])
        stmt = stmt.on_conflict_do_update(
            index_elements=[pk], set_={c: stmt.excluded[c] for c in df.columns if c != pk}
        )
        conn.execute(stmt)


def _bulk_insert(conn, model, df: pd.DataFrame) -> None:
    rows = _records(df)
    for i in range(0, len(rows), 2000):
        conn.execute(model.__table__.insert(), rows[i:i + 2000])


def load(datasets: dict[str, pd.DataFrame], engine: Engine | None = None) -> None:
    engine = engine or get_engine()
    if engine.dialect.name != "postgresql":
        Base.metadata.create_all(engine)  # en production, le schéma vient du script MPD
    deps = pd.DataFrame(
        [(k, v[0], v[1], v[2]) for k, v in config.DEPARTEMENTS.items()],
        columns=["code_dep", "nom", "latitude_station", "longitude_station"],
    )
    acc_cols = [c.name for c in Accident.__table__.columns]
    with engine.begin() as conn:
        _upsert(conn, Departement, deps, "code_dep")
        _upsert(conn, Commune, datasets["communes"], "code_insee")
        for model in (UsagerVelo, Accident, AmenagementCyclable, MeteoJournaliere):
            conn.execute(delete(model))
        _bulk_insert(conn, MeteoJournaliere, datasets["meteo"])
        _bulk_insert(conn, AmenagementCyclable, datasets["amenagements"])
        _bulk_insert(conn, Accident, datasets["accidents"][acc_cols])
        _bulk_insert(conn, UsagerVelo, datasets["usagers"])
    with Session(engine) as db:
        ensure_admin(db)
    log.info(
        "Import terminé : "
        + ", ".join(f"{k}={len(v)}" for k, v in datasets.items())
    )
