"""
The scan pipeline: what the worker does with one scan job.

THIS IS A STUB (milestone M1). It proves the plumbing (queue → worker → scan row turns
`done`) without visiting any website. Milestones M2–M3 replace the fake "work" step with
the real stages: capture (scanner) → enrich (ai) → check (checks) → score (reporting),
as described in docs/01-architecture/ARCHITECTURE.md §5.

What already behaves like the real thing:
- A retried scan starts by deleting the pages and findings an earlier attempt left behind,
  so retries never duplicate rows (ARCHITECTURE §12).
- The final results are written in one transaction, then the scan is marked `done`.
- `mark_scan_failed` and `fail_scans_whose_job_gave_up` turn a scan `failed` with a
  plain-language message once its job has no retries left.
"""

import time
import uuid
from collections.abc import Callable

from sqlalchemy import cast, delete, func, select, update
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Session

from adrian.db.models import Finding, Job, JobKind, JobStatus, Page, Scan, ScanStatus

# How long the stub pretends to work. Tests set this to 0 so they run instantly.
STUB_SECONDS = 1.0

# What a user sees when a scan could not be finished. Technical detail goes to the logs.
SCAN_FAILED_MESSAGE = "We couldn't finish scanning this site. Please try again later."


def run_scan(session: Session, scan_id: uuid.UUID, renew_lease: Callable[[], None]) -> None:
    """Run (for now: pretend to run) one scan from start to finish."""
    _start_fresh(session, scan_id)

    # Stub "capture" stage. The real one visits pages and calls renew_lease after each page
    # so the queue knows this worker is still alive.
    capture_started = time.monotonic()
    time.sleep(STUB_SECONDS)
    renew_lease()
    capture_seconds = round(time.monotonic() - capture_started, 3)

    # Write the results and mark the scan done in a single transaction, so a crash can
    # never leave a half-finished report behind.
    session.execute(
        update(Scan)
        .where(Scan.id == scan_id)
        .values(
            status=ScanStatus.DONE,
            finished_at=func.now(),
            stage_timings={"capture": capture_seconds},
        )
    )
    session.commit()


def _start_fresh(session: Session, scan_id: uuid.UUID) -> None:
    """Clear rows from any earlier attempt and mark the scan running (idempotent retry)."""
    # An earlier attempt may have crashed half-way; its pages and findings must go first.
    session.execute(delete(Finding).where(Finding.scan_id == scan_id))
    session.execute(delete(Page).where(Page.scan_id == scan_id))

    # Reset progress so the progress bar starts from zero on every attempt.
    result = session.execute(
        update(Scan)
        .where(Scan.id == scan_id)
        .values(
            status=ScanStatus.RUNNING,
            started_at=func.now(),
            finished_at=None,
            pages_found=0,
            pages_scanned=0,
            error=None,
        )
    )
    # A job pointing at a scan that no longer exists is a bug worth failing loudly on.
    if result.rowcount != 1:
        session.rollback()
        raise LookupError(f"scan {scan_id} not found")
    session.commit()


def mark_scan_failed(session: Session, scan_id: uuid.UUID, friendly_error: str) -> None:
    """Mark a scan failed with a message the user can read."""
    session.execute(
        update(Scan)
        .where(Scan.id == scan_id)
        .values(status=ScanStatus.FAILED, finished_at=func.now(), error=friendly_error)
    )
    session.commit()


def fail_scans_whose_job_gave_up(session: Session) -> int:
    """Fail queued/running scans whose job has failed for good. Returns how many changed."""
    # Safety net: when the reaper gives up on a crashed worker's job (or a worker died
    # between failing a job and failing its scan), nobody else would ever close the scan.
    # Left alone it would spin forever and block new scans of that site (one active scan
    # per site), so we fail it here.
    dead_scan_ids = select(cast(Job.payload["scan_id"].astext, UUID(as_uuid=True))).where(
        Job.kind == JobKind.SCAN, Job.status == JobStatus.FAILED
    )
    result = session.execute(
        update(Scan)
        .where(
            Scan.status.in_([ScanStatus.QUEUED, ScanStatus.RUNNING]),
            Scan.id.in_(dead_scan_ids),
        )
        .values(status=ScanStatus.FAILED, finished_at=func.now(), error=SCAN_FAILED_MESSAGE)
    )
    session.commit()
    return result.rowcount
