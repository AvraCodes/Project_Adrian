"""
Tests for `GET /api/health`.

Big picture: the health endpoint must say "ok" when Postgres answers, and "degraded" with
HTTP 503 (same JSON shape, no technical detail) when it does not. The first test uses the
real local Postgres (`make db`); the second points the app at a closed localhost port.
"""

from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from adrian.api.main import app
from adrian.db.session import get_session

# Nothing listens on port 1, so connecting fails at once with "connection refused".
DEAD_DATABASE_URL = "postgresql+psycopg://adrian:adrian@127.0.0.1:1/adrian"


def test_health_ok_when_database_reachable(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_health_degraded_when_database_unreachable(client: TestClient) -> None:
    # Swap the app's session for one bound to a database that isn't there.
    dead_engine = create_engine(DEAD_DATABASE_URL, connect_args={"connect_timeout": 1})

    def dead_session() -> Iterator[Session]:
        with Session(dead_engine) as session:
            yield session

    app.dependency_overrides[get_session] = dead_session

    # The `client` fixture removes the override afterwards; we always close the dead
    # engine, even if an assertion fails.
    try:
        response = client.get("/api/health")
        assert response.status_code == 503
        assert response.json() == {"status": "degraded", "db": "unreachable"}
    finally:
        dead_engine.dispose()
