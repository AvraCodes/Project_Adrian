"""
Database engine and sessions.

Big picture: one SQLAlchemy engine (a pool of Postgres connections) is created per
process from `DATABASE_URL`. API routes ask for a short-lived `Session` through
`get_session()`; the worker (M1) will use `get_session_factory()` directly. Everything is sync
(ADR-0004) because it is easier to read and follow than async here.
"""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from adrian.config import get_settings

# How long we wait for Postgres to answer a new connection. Kept short so the health
# check reports "unreachable" quickly instead of hanging when the database is down.
CONNECT_TIMEOUT_SECONDS = 3


@lru_cache
def get_engine() -> Engine:
    """Create the shared engine on first use (not at import, so importing never connects)."""
    # pool_pre_ping quietly replaces pooled connections that died (e.g. after a DB restart).
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Factory that hands out sessions bound to the shared engine."""
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    with get_session_factory()() as session:
        yield session
