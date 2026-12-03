"""
Tests for the report endpoint (`api/routes/reports.py`) and the checks list (`routes/checks.py`).

Big picture: rows are inserted straight into the test database (a finished scan with a few
findings and a page), then read back through the API, so no scan has to run.
"""

from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from adrian.checks import REGISTRY
from adrian.db.models import Finding, FindingResult, Page, Scan, ScanStatus, Severity

UNKNOWN_ID = "00000000-0000-0000-0000-000000000000"


def add_finding(session: Session, scan: Scan, check_id: str, result, severity) -> None:
    session.add(
        Finding(
            scan_id=scan.id,
            check_id=check_id,
            result=result,
            severity=severity,
            title=f"Title {check_id}",
            summary="What we saw.",
            fix="What to do.",
            page_url=None,
            evidence={"reasoning": "because"},
            fingerprint=f"fp-{check_id}",
        )
    )


def finished_scan(session: Session, make_scan: Callable[..., Scan]) -> Scan:
    scan = make_scan(status=ScanStatus.DONE)
    scan.score = 77
    add_finding(session, scan, "C13", FindingResult.PASS, Severity.LOW)
    add_finding(session, scan, "C05", FindingResult.NEEDS_REVIEW, Severity.HIGH)
    add_finding(session, scan, "C04", FindingResult.FAIL, Severity.CRITICAL)
    session.add(Page(scan_id=scan.id, url="https://x.example.in/", screenshot_key="scans/a/1.png"))
    session.commit()
    return scan


def test_report_lists_problems_first_with_the_score_maths(
    client: TestClient, session: Session, make_scan: Callable[..., Scan]
) -> None:
    scan = finished_scan(session, make_scan)

    response = client.get(f"/api/scans/{scan.id}/report")

    assert response.status_code == 200
    report = response.json()
    assert report["scan"]["score"] == 77
    assert [f["check_id"] for f in report["findings"]] == ["C04", "C05", "C13"]
    assert [(d["check_id"], d["points"]) for d in report["score_deductions"]] == [
        ("C04", 15),
        ("C05", 4),
    ]
    assert report["pages"][0]["screenshot_url"] == "/media/scans/a/1.png"
    # Actionable fields (ADR-0021): only a needs-review finding gets the yes/no question.
    by_check = {f["check_id"]: f for f in report["findings"]}
    assert by_check["C05"]["review_question"] == REGISTRY["C05"].meta.review_question
    assert by_check["C04"]["review_question"] is None
    assert by_check["C04"]["legal_basis"] == "Act s.6(1)"
    assert by_check["C04"]["fix_group"] == "forms"
    assert report["duties_apply_from"] == "May 2027"
    assert "not legal advice" in report["disclaimer"]
    # Only three checks left a result, so the other ten are listed as not run.
    assert "C01" in report["checks_not_run"] and "C04" not in report["checks_not_run"]
    assert len(report["checks_not_run"]) == len(REGISTRY) - 3


def test_report_of_unfinished_scan_is_409(
    client: TestClient, make_scan: Callable[..., Scan]
) -> None:
    scan = make_scan(status=ScanStatus.RUNNING)

    response = client.get(f"/api/scans/{scan.id}/report")

    assert response.status_code == 409
    assert response.json() == {"detail": "The report isn't ready yet."}


def test_report_of_unknown_scan_is_404(client: TestClient) -> None:
    assert client.get(f"/api/scans/{UNKNOWN_ID}/report").status_code == 404


def test_checks_list_matches_the_registry(client: TestClient) -> None:
    checks = client.get("/api/checks").json()

    assert [check["id"] for check in checks] == sorted(REGISTRY)
    c04 = next(check for check in checks if check["id"] == "C04")
    assert c04 == {
        "id": "C04",
        "title": "Consent boxes are not pre-ticked",
        "problem_title": "A consent box is pre-ticked",
        "what_we_check": REGISTRY["C04"].meta.what_we_check,
        "certainty": "deterministic",
        "severity": "critical",
        "legal_basis": "Act s.6(1)",
        "fix_group": "forms",
    }
