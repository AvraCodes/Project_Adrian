"""
Tests for monitoring (api/routes/monitors.py) and M6's acceptance scenario.

Big picture: create a monitor, verify ownership against a real local page carrying the
meta tag, scan the site, "add a tracker" to it, re-scan, and the tracker must appear under
"new" in the diff. Capture is faked (no browser) but everything else is real: API, pipeline,
checks, fingerprints and the diff.
"""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func
from sqlalchemy.orm import Session

from adrian.config import get_settings
from adrian.db.models import Monitor, Scan, ScanStatus, Site
from adrian.scanner.crawler import CrawlPlan
from adrian.scanner.evidence import PageEvidence, RequestRecord, SiteEvidence
from adrian.scanner.page_capture import CaptureResult
from adrian.worker import pipeline

UNKNOWN = "00000000-0000-0000-0000-000000000000"


def new_site(session: Session, origin: str = "https://shop.example.in") -> Site:
    site = Site(origin=origin)
    session.add(site)
    session.commit()
    return site


def test_create_and_read_a_monitor(client: TestClient, session: Session) -> None:
    site = new_site(session)

    created = client.post(f"/api/sites/{site.id}/monitors")

    assert created.status_code == 201
    body = created.json()
    assert body["verified"] is False
    token = session.get(Monitor, body["id"]).verification_token
    assert (
        body["verification"]["meta_tag"] == f'<meta name="adrian-verification" content="{token}">'
    )
    assert body["verification"]["dns_txt_value"] == f"adrian-verification={token}"
    assert client.get(f"/api/monitors/{body['id']}").json()["id"] == body["id"]


def test_unknown_site_and_monitor_are_404(client: TestClient) -> None:
    assert client.post(f"/api/sites/{UNKNOWN}/monitors").status_code == 404
    assert client.get(f"/api/monitors/{UNKNOWN}").status_code == 404


def test_creating_monitors_is_rate_limited_per_visitor(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No logins in v1: without a limit anyone could fill the table with monitors.
    monkeypatch.setattr(get_settings(), "scan_rate_limit_per_ip_per_minute", 2)
    site = new_site(session)

    codes = [client.post(f"/api/sites/{site.id}/monitors").status_code for _ in range(3)]

    assert codes == [201, 201, 429]


def test_verify_fails_with_a_plain_reason_when_the_tag_is_missing(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = new_site(session)
    monitor = client.post(f"/api/sites/{site.id}/monitors").json()
    monkeypatch.setattr(
        "adrian.api.routes.monitors.verify_site",
        lambda *a, **k: __import__("adrian.scanner.verify", fromlist=["Verification"]).Verification(
            None, "Your home page doesn't have the tag yet."
        ),
    )

    body = client.post(f"/api/monitors/{monitor['id']}/verify").json()

    assert body["verified"] is False
    assert body["verification_message"] == "Your home page doesn't have the tag yet."


def test_verifying_again_resumes_a_paused_monitor(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from adrian.scanner.verify import Verification

    site = new_site(session)
    created = client.post(f"/api/sites/{site.id}/monitors").json()
    monitor = session.get_one(Monitor, created["id"])
    monitor.verification_failures = 2
    monitor.verification_lost_at = func.now()
    session.commit()
    assert client.get(f"/api/monitors/{monitor.id}").json()["verification_lost_at"] is not None

    monkeypatch.setattr(
        "adrian.api.routes.monitors.verify_site",
        lambda *a, **k: Verification("meta_tag", "Found the verification tag on your home page."),
    )
    body = client.post(f"/api/monitors/{monitor.id}/verify").json()

    assert body["verified"] is True and body["verification_lost_at"] is None
    session.refresh(monitor)
    assert monitor.verification_failures == 0


def test_diff_needs_two_finished_scans(client: TestClient, session: Session) -> None:
    site = new_site(session)
    monitor = client.post(f"/api/sites/{site.id}/monitors").json()
    response = client.get(f"/api/monitors/{monitor['id']}/diff")
    assert response.status_code == 409


def fake_capture(pages: list[PageEvidence]) -> Callable[..., CaptureResult]:
    def capture(origin, urls, *, pages_found, on_page, **_kwargs):
        for page in pages:
            on_page(page, b"")
        return CaptureResult(
            SiteEvidence(origin=origin, pages_found=pages_found, pages=pages), False
        )

    return capture


def test_acceptance_added_tracker_shows_as_new_after_a_rescan(
    client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch, serve_routes
) -> None:
    monkeypatch.setenv("ALLOW_PRIVATE_TARGETS", "true")  # the local test site is on loopback
    get_settings.cache_clear()
    with serve_routes({"/": "<html><head></head></html>"}) as origin:
        site = new_site(session, origin)
        monitor = client.post(f"/api/sites/{site.id}/monitors").json()
        token = session.get(Monitor, monitor["id"]).verification_token

        # 1. The owner adds the tag; verification succeeds against the real page.
        tagged = f'<html><head><meta name="adrian-verification" content="{token}"></head></html>'
        with serve_routes({"/": tagged}) as tagged_origin:
            session.query(Site).filter(Site.id == site.id).update({"origin": tagged_origin})
            session.commit()
            verified = client.post(f"/api/monitors/{monitor['id']}/verify").json()
    assert verified["verified"] is True, verified["verification_message"]

    # 2. First scan: no trackers. 3. The site adds the Meta pixel. Second scan.
    home = f"{site.origin}/"
    pixel = RequestRecord(
        url="https://connect.facebook.net/en_US/fbevents.js", method="GET", resource_type="script"
    )
    monkeypatch.setattr(pipeline, "crawl_site", lambda origin, **_: CrawlPlan((home,), 1))
    scan_ids = []
    for pages in ([PageEvidence(url=home)], [PageEvidence(url=home, requests=[pixel])]):
        scan = Scan(site_id=site.id, status=ScanStatus.QUEUED, ruleset_version="v", region="test")
        session.add(scan)
        session.commit()
        monkeypatch.setattr(pipeline, "capture_pages", fake_capture(pages))
        pipeline.run_scan(session, scan.id, renew_lease=lambda: None)
        scan_ids.append(str(scan.id))

    diff = client.get(f"/api/monitors/{monitor['id']}/diff").json()

    # The tracker itself (C05) and, now that there is tracking to explain, the notice's
    # silence about it (C12) are both new; nothing else changed.
    assert sorted(f["check_id"] for f in diff["new"]) == ["C05", "C12"]
    c05 = next(f for f in diff["new"] if f["check_id"] == "C05")
    assert "Meta" in c05["summary"]
    assert diff["fixed"] == []
    assert diff["not_rechecked"] == []
    assert diff["ruleset_changed"] is False

    # Asking with the two scans swapped gives the same answer: "from" is the earlier scan.
    first, second = scan_ids
    swapped = client.get(
        f"/api/monitors/{monitor['id']}/diff", params={"from": second, "to": first}
    ).json()
    assert swapped["from_scan"]["id"] == first and swapped["to_scan"]["id"] == second
    assert sorted(f["check_id"] for f in swapped["new"]) == ["C05", "C12"]
