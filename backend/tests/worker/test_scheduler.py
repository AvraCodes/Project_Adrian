"""
The re-scan scheduler (worker/scheduler.py).

Big picture: only verified monitors whose site is due get a scheduled scan; running the
scheduler twice never creates two scans.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from adrian.db.models import Job, Monitor, Scan, ScanStatus, ScanTrigger
from adrian.worker import queue
from adrian.worker.scheduler import enqueue_due_rescans


def monitor_for(session: Session, scan: Scan, verified: bool, every_hours: int = 24) -> Monitor:
    m = Monitor(
        site_id=scan.site_id,
        verification_token="t",
        verified_at=datetime.now(UTC) if verified else None,
        rescan_every_hours=every_hours,
    )
    session.add(m)
    session.commit()
    return m


def age(session: Session, scan: Scan, hours: int) -> None:
    session.execute(
        update(Scan)
        .where(Scan.id == scan.id)
        .values(created_at=func.now() - timedelta(hours=hours))
    )
    session.commit()


def owned(_origin: str, _token: str) -> bool:
    return True


def not_owned(_origin: str, _token: str) -> bool:
    return False


def scheduled(session: Session) -> list[Scan]:
    return list(session.scalars(select(Scan).where(Scan.trigger == ScanTrigger.SCHEDULED)))


def test_due_verified_monitor_gets_one_scheduled_scan(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    old = make_scan(status=ScanStatus.DONE)
    age(session, old, hours=30)
    monitor = monitor_for(session, old, verified=True, every_hours=24)

    assert enqueue_due_rescans(session, "v", "test", owned) == 1
    assert enqueue_due_rescans(session, "v", "test", owned) == 0  # second run: already queued

    [scan] = scheduled(session)
    assert scan.monitor_id == monitor.id and scan.status == ScanStatus.QUEUED
    [job] = session.scalars(select(Job))
    assert job.priority == queue.PRIORITY_BACKGROUND  # people's own scans go first


def test_unverified_monitor_is_never_scheduled(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    old = make_scan(status=ScanStatus.DONE)
    age(session, old, hours=500)
    monitor_for(session, old, verified=False)

    assert enqueue_due_rescans(session, "v", "test", owned) == 0


def test_recently_scanned_site_is_not_due(session: Session, make_scan: Callable[..., Scan]) -> None:
    recent = make_scan(status=ScanStatus.DONE)
    age(session, recent, hours=2)
    monitor_for(session, recent, verified=True, every_hours=24)

    assert enqueue_due_rescans(session, "v", "test", owned) == 0


# --- ownership re-check before each re-scan (ADR-0024) ------------------------------------


def due_verified_monitor(session: Session, make_scan: Callable[..., Scan]) -> Monitor:
    old = make_scan(status=ScanStatus.DONE)
    age(session, old, hours=30)
    return monitor_for(session, old, verified=True, every_hours=24)


def test_one_failed_ownership_check_still_scans(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    monitor = due_verified_monitor(session, make_scan)

    assert enqueue_due_rescans(session, "v", "test", not_owned) == 1

    session.refresh(monitor)
    assert monitor.verification_failures == 1 and monitor.verified_at is not None


def test_two_failed_checks_in_a_row_pause_the_monitor(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    monitor = due_verified_monitor(session, make_scan)
    monitor.verification_failures = 1  # the previous re-scan's check failed too
    session.commit()

    assert enqueue_due_rescans(session, "v", "test", not_owned) == 0

    session.refresh(monitor)
    assert monitor.verified_at is None and monitor.verification_lost_at is not None
    assert scheduled(session) == []
    # Paused means paused: the next round doesn't even look.
    assert enqueue_due_rescans(session, "v", "test", owned) == 0


def test_a_passing_check_resets_the_failure_count(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    monitor = due_verified_monitor(session, make_scan)
    monitor.verification_failures = 1
    session.commit()

    assert enqueue_due_rescans(session, "v", "test", owned) == 1

    session.refresh(monitor)
    assert monitor.verification_failures == 0


def test_a_monitor_paused_during_the_check_gets_no_scan(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    # Another scheduler paused it while our check was in flight; our passing check must
    # not bring it back (CLAUDE.md rule 9).
    monitor = due_verified_monitor(session, make_scan)

    def paused_meanwhile(_origin: str, _token: str) -> bool:
        session.execute(update(Monitor).where(Monitor.id == monitor.id).values(verified_at=None))
        session.commit()
        return True

    assert enqueue_due_rescans(session, "v", "test", paused_meanwhile) == 0
    assert scheduled(session) == []


def test_a_reverification_during_the_check_is_not_undone(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    monitor = due_verified_monitor(session, make_scan)
    monitor.verification_failures = 1
    session.commit()

    def reverified_meanwhile(_origin: str, _token: str) -> bool:
        # The owner fixed the tag and pressed "Check now" (count reset) as we looked.
        session.execute(
            update(Monitor).where(Monitor.id == monitor.id).values(verification_failures=0)
        )
        session.commit()
        return False

    assert enqueue_due_rescans(session, "v", "test", reverified_meanwhile) == 1
    session.refresh(monitor)
    assert monitor.verified_at is not None and monitor.verification_failures == 1


def test_a_site_already_being_scanned_is_not_checked(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    # Otherwise a failed check would be counted with no re-scan to show for it.
    monitor = due_verified_monitor(session, make_scan)
    # Someone pressed "Scan" on the same site: it has a queued scan.
    session.add(
        Scan(site_id=monitor.site_id, status=ScanStatus.QUEUED, ruleset_version="v", region="t")
    )
    session.commit()
    checks: list[str] = []

    def record(origin: str, _token: str) -> bool:
        checks.append(origin)
        return False

    assert enqueue_due_rescans(session, "v", "test", record) == 0
    assert checks == []
    session.refresh(monitor)
    assert monitor.verification_failures == 0
