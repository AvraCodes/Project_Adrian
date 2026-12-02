"""
Shared pytest fixtures for the backend.

Big picture: API tests call the real FastAPI app in-process through `TestClient` (no
server, no open port). Tests that need Postgres use the local database from `make db`.
Later milestones add a test database and a fixture-site server here.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from adrian.api.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    """An HTTP client for the app; any dependency overrides are undone after each test."""
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
