"""
Tests for the (stub) scan pipeline in worker/pipeline.py.

Big picture: a scan may be retried after a crash half-way through. The retry must start by
removing what the earlier attempt wrote, so the report never shows duplicate pages or
findings (ARCHITECTURE §12).
"""

import uuid
from collections.abc import Callable

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adrian.db.models import (
    Finding,
    FindingResult,
    Job,
    JobKind,
    JobStatus,
    Page,
    Scan,
    ScanStatus,
    Severity,
)
from adrian.worker import pipeline


@pytest.fixture(autouse=True)
def no_stub_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    """The stub pretends to work for a second; tests don't need to wait."""
    monkeypatch.setattr(pipeline, "STUB_SECONDS", 0)


def _count(session: Session, model: type[Page] | type[Finding], scan: Scan) -> int:
    return session.execute(
        select(func.count()).select_from(model).where(model.scan_id == scan.id)
    ).scalar_one()


def test_retried_scan_clears_leftover_rows_and_finishes(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    # A scan that crashed mid-way on an earlier attempt, leaving a page and a finding.
    scan = make_scan(status=ScanStatus.RUNNING)
    session.add(Page(scan_id=scan.id, url="https://example.in/"))
    session.add(
        Finding(
            scan_id=scan.id,
            check_id="C05",
            result=FindingResult.FAIL,
            severity=Severity.HIGH,
            title="t",
            summary="s",
            fix="f",
            fingerprint="fp",
        )
    )
    session.commit()
    renewals: list[None] = []

    pipeline.run_scan(session, scan.id, renew_lease=lambda: renewals.append(None))

    session.expire_all()
    finished = session.get_one(Scan, scan.id)
    assert _count(session, Page, scan) == 0
    assert _count(session, Finding, scan) == 0
    assert finished.status == ScanStatus.DONE
    assert finished.started_at is not None and finished.finished_at is not None
    assert finished.pages_found == 0 and finished.pages_scanned == 0
    assert "capture" in finished.stage_timings
    assert renewals, "the pipeline should renew its lease while working"


def test_unknown_scan_raises(session: Session) -> None:
    with pytest.raises(LookupError):
        pipeline.run_scan(session, uuid.uuid4(), renew_lease=lambda: None)


def test_mark_scan_failed_records_friendly_error(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    scan = make_scan(status=ScanStatus.RUNNING)

    pipeline.mark_scan_failed(session, scan.id, pipeline.SCAN_FAILED_MESSAGE)

    session.expire_all()
    failed = session.get_one(Scan, scan.id)
    assert failed.status == ScanStatus.FAILED
    assert failed.error == pipeline.SCAN_FAILED_MESSAGE
    assert failed.finished_at is not None


def test_scan_whose_job_gave_up_is_failed(session: Session, make_scan: Callable[..., Scan]) -> None:
    # E.g. the reaper failed the job of a crashed worker on its last attempt.
    stuck = make_scan(status=ScanStatus.RUNNING)
    healthy = make_scan(status=ScanStatus.RUNNING)
    session.add(Job(kind=JobKind.SCAN, payload={"scan_id": str(stuck.id)}, status=JobStatus.FAILED))
    session.add(
        Job(kind=JobKind.SCAN, payload={"scan_id": str(healthy.id)}, status=JobStatus.RUNNING)
    )
    session.commit()

    assert pipeline.fail_scans_whose_job_gave_up(session) == 1

    session.expire_all()
    assert session.get_one(Scan, stuck.id).status == ScanStatus.FAILED
    assert session.get_one(Scan, healthy.id).status == ScanStatus.RUNNING
