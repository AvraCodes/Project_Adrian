"""
Tests for the scan endpoints (`api/routes/scans.py`).

Big picture: we call the real FastAPI app against the test database. The canonical-origin
lookup (which would contact the website) is replaced by a fake that returns a fixed origin,
so there is no network at all, except in the tests that prove the network guard refuses
private addresses and odd schemes: those use the real guard, which rejects them before any
request is made.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from adrian.api.routes import scans as scans_route
from adrian.config import get_settings
from adrian.db.models import Job, JobKind, Page, Scan, ScanStatus, Site
from adrian.worker import queue

ORIGIN = "https://shop.example.in"


@pytest.fixture
def fake_origin(monkeypatch: pytest.MonkeyPatch) -> Callable[[str], None]:
    """Make the redirect check return a chosen origin (no network). Default: ORIGIN."""

    def use(origin: str) -> None:
        monkeypatch.setattr(scans_route, "canonical_origin", lambda url, **_: origin)

    use(ORIGIN)
    return use


def add_scan(session: Session, origin: str, status: ScanStatus, finished_ago: timedelta | None):
    """Insert a site (if new) and a scan in the given state."""
    site = session.scalar(select(Site).where(Site.origin == origin)) or Site(origin=origin)
    session.add(site)
    session.flush()
    finished = datetime.now(UTC) - finished_ago if finished_ago is not None else None
    scan = Scan(
        site_id=site.id,
        status=status,
        ruleset_version="old",
        region="test",
        finished_at=finished,
    )
    session.add(scan)
    session.commit()
    return scan


# --- creating a scan --------------------------------------------------------------------


def test_new_scan_is_queued_with_a_job(
    client: TestClient, session: Session, fake_origin: Callable[[str], None]
) -> None:
    response = client.post("/api/scans", json={"url": "shop.example.in"})

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "queued"
    assert body["origin"] == ORIGIN
    assert body["reused"] is False
    assert body["trigger"] == "manual"
    assert body["ruleset_version"] == "test-ruleset"  # from settings, pinned in conftest

    # The worker will find exactly one scan job pointing at this scan.
    jobs = session.scalars(select(Job)).all()
    assert len(jobs) == 1
    assert jobs[0].kind == JobKind.SCAN
    assert jobs[0].payload == {"scan_id": body["id"]}


def test_same_site_twice_returns_the_active_scan(
    client: TestClient, session: Session, fake_origin: Callable[[str], None]
) -> None:
    first = client.post("/api/scans", json={"url": "shop.example.in"}).json()
    second = client.post("/api/scans", json={"url": "https://www.shop.example.in/"})

    assert second.status_code == 200
    assert second.json()["id"] == first["id"]
    assert second.json()["reused"] is True
    assert len(session.scalars(select(Job)).all()) == 1  # no second job


def test_asking_for_a_queued_scheduled_rescan_moves_it_to_the_front(
    client: TestClient, session: Session, fake_origin: Callable[[str], None]
) -> None:
    first = client.post("/api/scans", json={"url": "shop.example.in"}).json()
    # Pretend the scheduler queued it: background priority.
    session.execute(update(Job).values(priority=queue.PRIORITY_BACKGROUND))
    session.commit()

    again = client.post("/api/scans", json={"url": "shop.example.in"}).json()

    assert again["id"] == first["id"]
    [job] = session.scalars(select(Job)).all()
    session.refresh(job)
    assert job.priority == queue.PRIORITY_PERSON_WAITING


def test_recent_done_scan_is_reused(
    client: TestClient, session: Session, fake_origin: Callable[[str], None]
) -> None:
    recent = add_scan(session, ORIGIN, ScanStatus.DONE, finished_ago=timedelta(minutes=5))

    response = client.post("/api/scans", json={"url": "shop.example.in"})

    assert response.status_code == 200
    assert response.json()["id"] == str(recent.id)
    assert response.json()["reused"] is True


def test_old_done_scan_is_not_reused(
    client: TestClient, session: Session, fake_origin: Callable[[str], None]
) -> None:
    old = add_scan(session, ORIGIN, ScanStatus.DONE, finished_ago=timedelta(minutes=20))

    response = client.post("/api/scans", json={"url": "shop.example.in"})

    assert response.status_code == 201
    assert response.json()["id"] != str(old.id)


def test_failed_scan_is_not_reused(
    client: TestClient, session: Session, fake_origin: Callable[[str], None]
) -> None:
    add_scan(session, ORIGIN, ScanStatus.FAILED, finished_ago=timedelta(minutes=1))

    assert client.post("/api/scans", json={"url": "shop.example.in"}).status_code == 201


def test_lost_race_returns_the_winners_scan(
    client: TestClient,
    session: Session,
    fake_origin: Callable[[str], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Simulate another request queuing a scan of the same site just after our "is there an
    # active scan?" check: the first lookup says "none", then the other scan appears, and
    # our insert hits the one-active-scan-per-site index.
    real_lookup = scans_route.find_reusable_scan
    calls = {"n": 0}

    def lookup_that_misses_once(db: Session, site: Site) -> Scan | None:
        calls["n"] += 1
        if calls["n"] == 1:
            add_scan(session, ORIGIN, ScanStatus.QUEUED, finished_ago=None)
            return None
        return real_lookup(db, site)

    monkeypatch.setattr(scans_route, "find_reusable_scan", lookup_that_misses_once)

    response = client.post("/api/scans", json={"url": "shop.example.in"})

    assert response.status_code == 200
    assert response.json()["reused"] is True
    assert len(session.scalars(select(Scan)).all()) == 1


# --- refusing bad addresses (real network guard, no request is ever made) -----------------


def test_cloud_metadata_address_is_refused(client: TestClient) -> None:
    response = client.post("/api/scans", json={"url": "http://169.254.169.254/"})

    assert response.status_code == 400
    assert "private or internal network" in response.json()["detail"]


@pytest.mark.parametrize(
    "url", ["ftp://example.com/file", "javascript:alert(1)", "file:///etc/passwd"]
)
def test_non_web_addresses_are_refused(client: TestClient, url: str) -> None:
    response = client.post("/api/scans", json={"url": url})

    assert response.status_code == 400
    assert response.json()["detail"]  # a plain-English message, not a stack trace


def test_empty_url_is_a_validation_error(client: TestClient) -> None:
    assert client.post("/api/scans", json={"url": ""}).status_code == 422


def test_refused_address_creates_nothing(client: TestClient, session: Session) -> None:
    client.post("/api/scans", json={"url": "http://10.0.0.5/"})

    assert session.scalars(select(Site)).all() == []
    assert session.scalars(select(Job)).all() == []


# --- rate limit (ADR-0015) ----------------------------------------------------------------


def test_rate_limit_per_ip(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, fake_origin: Callable[[str], None]
) -> None:
    monkeypatch.setenv("SCAN_RATE_LIMIT_PER_IP_PER_MINUTE", "3")
    get_settings.cache_clear()

    statuses = [
        client.post("/api/scans", json={"url": "shop.example.in"}).status_code for _ in range(4)
    ]

    assert statuses[:3] == [201, 200, 200]  # new, then reused twice: all count
    assert statuses[3] == 429


def test_rate_limit_applies_before_any_outbound_request(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SCAN_RATE_LIMIT_PER_IP_PER_MINUTE", "1")
    get_settings.cache_clear()
    contacted: list[str] = []
    monkeypatch.setattr(
        scans_route, "canonical_origin", lambda url, **_: contacted.append(url) or ORIGIN
    )

    client.post("/api/scans", json={"url": "shop.example.in"})
    response = client.post("/api/scans", json={"url": "other.example.in"})

    assert response.status_code == 429
    assert contacted == ["https://shop.example.in"]  # the blocked call never left the API


# --- reading a scan -----------------------------------------------------------------------


def test_get_scan(client: TestClient, fake_origin: Callable[[str], None]) -> None:
    created = client.post("/api/scans", json={"url": "shop.example.in"}).json()

    response = client.get(f"/api/scans/{created['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert response.json()["origin"] == ORIGIN
    assert response.json()["pages_scanned"] == 0


def test_get_unknown_scan_is_404(client: TestClient) -> None:
    response = client.get("/api/scans/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
    assert response.json() == {"detail": "Scan not found."}


def test_get_scan_with_malformed_id_is_422(client: TestClient) -> None:
    assert client.get("/api/scans/not-a-uuid").status_code == 422


# --- recent_pages: the live scan view (frontend round 2, point 2a) -------------------------


@pytest.mark.parametrize(
    ("url", "shown"),
    [
        ("https://shop.example.in", "/"),
        ("https://shop.example.in/p?email=a@b.c#x", "/p"),
        ("https://user:pw@shop.example.in/contact", "/contact"),
        ("https://shop.example.in/a;jsessionid=1", "/a"),
        ("https://shop.example.in/u/a%40b.com", "/u/…"),
        ("https://shop.example.in/reset/8f3a9c2b1d4e5f60718293a4", "/reset/…"),
        ("https://shop.example.in/collections/summer-dresses", "/collections/summer-dresses"),
        # Review M9: tokens and personal data that the first version let through.
        ("https://shop.example.in/verify/eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOjF9.abc123def", "/verify/…"),
        ("https://shop.example.in/t/Zm9vYmFyYmF6cXV4MTIzNA==", "/t/…"),
        ("https://shop.example.in/reset/abc%2Bdef%3D1234567890abcdefgh", "/reset/…"),
        ("https://shop.example.in/u/a%2540b.com", "/u/…"),
        ("https://shop.example.in/u/9876543210", "/u/…"),
        ("https://shop.example.in/products/size-10", "/products/size-10"),
        ("https://shop.example.in/blog/2026/12/05/launch", "/blog/2026/12/05/launch"),
    ],
)
def test_progress_path_shows_only_a_safe_path(url: str, shown: str) -> None:
    assert scans_route.progress_path(url) == shown


def test_progress_path_is_capped() -> None:
    shown = scans_route.progress_path("https://shop.example.in/" + "a/" * 150)
    assert len(shown) == scans_route.RECENT_PATH_MAX_CHARS and shown.endswith("…")


def test_a_running_scan_lists_its_last_five_pages_newest_first(
    client: TestClient, session: Session, make_scan: Callable[..., Scan]
) -> None:
    scan = make_scan(status=ScanStatus.RUNNING)
    for number in range(1, 8):
        session.add(Page(scan_id=scan.id, url=f"https://x.example.in/p{number}?q=secret"))
    session.commit()

    body = client.get(f"/api/scans/{scan.id}").json()

    assert body["recent_pages"] == ["/p7", "/p6", "/p5", "/p4", "/p3"]


@pytest.mark.parametrize("state", [ScanStatus.QUEUED, ScanStatus.DONE])
def test_recent_pages_is_empty_outside_a_run(
    client: TestClient, session: Session, make_scan: Callable[..., Scan], state: ScanStatus
) -> None:
    scan = make_scan(status=state)
    session.add(Page(scan_id=scan.id, url="https://x.example.in/privacy"))
    session.commit()

    assert client.get(f"/api/scans/{scan.id}").json()["recent_pages"] == []


# --- page_notes: one "what we saw" note per page, for the live scan view -------------------

GLANCE = {
    "forms": 1,
    "fields": 3,
    "trackers": ["Meta"],
    "cookies": 2,
    "cookie_banner": False,
    "notice_link": True,
    "blocked": False,
}


def test_a_running_scan_lists_page_notes_oldest_first_capped_at_30(
    client: TestClient, session: Session, make_scan: Callable[..., Scan]
) -> None:
    scan = make_scan(status=ScanStatus.RUNNING)
    # A row saved before glance existed (NULL) is skipped, not shown as "0 forms".
    session.add(Page(scan_id=scan.id, url="https://x.example.in/old"))
    for number in range(1, 33):
        session.add(
            Page(
                scan_id=scan.id,
                url=f"https://x.example.in/p{number}?q=secret",
                title=f"Page {number}",
                glance=GLANCE,
            )
        )
    session.commit()

    notes = client.get(f"/api/scans/{scan.id}").json()["page_notes"]

    assert [note["path"] for note in notes] == [f"/p{number}" for number in range(1, 31)]
    assert notes[0] == {"path": "/p1", "title": "Page 1", **GLANCE}


def test_page_note_titles_are_masked_and_trimmed() -> None:
    assert scans_route.page_title("Welcome back a@b.com | Shop") == "Welcome back … | Shop"
    assert scans_route.page_title("   ") is None
    assert scans_route.page_title(None) is None
    long_title = scans_route.page_title("word " * 40)
    assert long_title is not None and len(long_title) == 80 and long_title.endswith("…")


@pytest.mark.parametrize("state", [ScanStatus.QUEUED, ScanStatus.DONE])
def test_page_notes_is_empty_outside_a_run(
    client: TestClient, session: Session, make_scan: Callable[..., Scan], state: ScanStatus
) -> None:
    scan = make_scan(status=state)
    session.add(Page(scan_id=scan.id, url="https://x.example.in/privacy", glance=GLANCE))
    session.commit()

    assert client.get(f"/api/scans/{scan.id}").json()["page_notes"] == []
