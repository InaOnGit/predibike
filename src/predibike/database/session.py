from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from predibike import config


@lru_cache
def get_engine(url: str | None = None) -> Engine:
    return create_engine(url or config.DATABASE_URL, pool_pre_ping=True, future=True)


def get_session_factory(url: str | None = None) -> sessionmaker:
    return sessionmaker(bind=get_engine(url), autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """Dépendance FastAPI : une session par requête."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()
