"""
Tests for the site endpoints (`api/routes/sites.py`): one site, and its scan history.

Big picture: rows are inserted straight into the test database, then read back through
the API, so these tests need no network and don't depend on the scan endpoint.
"""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from adrian.db.models import Scan, ScanStatus, Site

UNKNOWN_ID = "00000000-0000-0000-0000-000000000000"


def make_site_with_scans(session: Session, count: int) -> Site:
    """A site with `count` finished scans, created one minute apart (oldest first)."""
    site = Site(origin="https://history.example.in")
    session.add(site)
    session.flush()
    start = datetime.now(UTC) - timedelta(hours=1)
    for minute in range(count):
        session.add(
            Scan(
                site_id=site.id,
                status=ScanStatus.DONE,
                ruleset_version="test",
                region="test",
                created_at=start + timedelta(minutes=minute),
            )
        )
    session.commit()
    return site


def test_get_site(client: TestClient, session: Session) -> None:
    site = make_site_with_scans(session, 0)

    response = client.get(f"/api/sites/{site.id}")

    assert response.status_code == 200
    assert response.json()["origin"] == "https://history.example.in"


def test_get_unknown_site_is_404(client: TestClient) -> None:
    response = client.get(f"/api/sites/{UNKNOWN_ID}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Site not found."}


def test_site_scans_newest_first(client: TestClient, session: Session) -> None:
    site = make_site_with_scans(session, 3)

    scans = client.get(f"/api/sites/{site.id}/scans").json()

    assert len(scans) == 3
    created = [scan["created_at"] for scan in scans]
    assert created == sorted(created, reverse=True)
    assert all(scan["origin"] == "https://history.example.in" for scan in scans)


def test_site_scans_are_capped_at_50(client: TestClient, session: Session) -> None:
    site = make_site_with_scans(session, 55)

    assert len(client.get(f"/api/sites/{site.id}/scans").json()) == 50


def test_scans_of_unknown_site_is_404(client: TestClient) -> None:
    assert client.get(f"/api/sites/{UNKNOWN_ID}/scans").status_code == 404
