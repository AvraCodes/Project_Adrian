"""
The scheduler: queue re-scans of verified, monitored sites when they are due (M6).

Big picture: the worker loop calls `enqueue_due_rescans` every 10 minutes. For each
*verified* monitor (CLAUDE.md rule 9: no scheduled scans of unverified sites) whose site
hasn't been scanned within `rescan_every_hours`, it queues a scheduled scan and its job in
one transaction. If the site already has a scan queued or running, the one-active-scan-per-
site index refuses the insert and we skip it: two schedulers, or a scheduler and a person,
can never create duplicate scans.

Before queuing, it checks that the owner still controls the site (ADR-0024): the same meta
tag or DNS record check they passed when they verified. One failure is tolerated (a site
can be briefly down); after MAX_FAILED_CHECKS failures in a row the monitor is paused:
`verified_at` is cleared, so no more re-scans are queued and retention stops keeping its
screenshots, and the monitor page says "verification lost" until the owner verifies again.

Input:  a database session, the ruleset version and region to stamp on new scans, and the
        ownership check (`still_owned(origin, token)`; the worker passes the real one)
Output: how many scans were queued
"""

import logging
from collections.abc import Callable

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from adrian.db.models import JobKind, Monitor, Scan, ScanStatus, ScanTrigger, Site
from adrian.worker import queue

logger = logging.getLogger("adrian.worker")

# How often the worker loop runs the scheduler.
SCHEDULE_EVERY_SECONDS = 600

# Failed ownership checks in a row before a monitor is paused.
MAX_FAILED_CHECKS = 2


def _due_monitors(session: Session) -> list[Monitor]:
    """Verified monitors whose site's latest scan is older than their interval (or none)."""
    latest = (
        select(Scan.site_id, func.max(Scan.created_at).label("last_scan"))
        .group_by(Scan.site_id)
        .subquery()
    )
    now = func.now()
    due = (
        select(Monitor)
        .outerjoin(latest, latest.c.site_id == Monitor.site_id)
        .where(
            Monitor.verified_at.is_not(None),
            (latest.c.last_scan.is_(None))
            | (
                latest.c.last_scan
                < now - func.make_interval(0, 0, 0, 0, Monitor.rescan_every_hours)
            ),
        )
        .order_by(Monitor.created_at)
    )
    return list(session.scalars(due))


def _ownership_holds(
    session: Session, monitor: Monitor, still_owned: Callable[[str, str], bool]
) -> bool:
    """Re-check ownership and record the result; False once the monitor is paused."""
    origin = session.get_one(Site, monitor.site_id).origin
    if still_owned(origin, monitor.verification_token):
        monitor.verification_failures = 0
        session.commit()
        return True
    monitor.verification_failures += 1
    if monitor.verification_failures < MAX_FAILED_CHECKS:
        # Probably a blip: scan anyway this time, and look again before the next re-scan.
        logger.warning("Ownership check failed once for %s; scanning anyway", origin)
        session.commit()
        return True
    monitor.verified_at = None
    monitor.verification_lost_at = func.now()
    session.commit()
    logger.warning(
        "Ownership check failed %d times for %s; monitor paused", MAX_FAILED_CHECKS, origin
    )
    return False


def enqueue_due_rescans(
    session: Session,
    ruleset_version: str,
    region: str,
    still_owned: Callable[[str, str], bool],
) -> int:
    """Queue one scheduled scan per due monitor whose owner still has control."""
    queued = 0
    for monitor in _due_monitors(session):
        if not _ownership_holds(session, monitor, still_owned):
            continue
        scan = Scan(
            site_id=monitor.site_id,
            monitor_id=monitor.id,
            status=ScanStatus.QUEUED,
            trigger=ScanTrigger.SCHEDULED,
            ruleset_version=ruleset_version,
            region=region,
        )
        session.add(scan)
        try:
            # Flush checks the one-active-scan-per-site index now; enqueue commits both.
            session.flush()
            # Re-scans are background work: a person's own scan goes ahead of them.
            queue.enqueue(
                session,
                JobKind.SCAN,
                {"scan_id": str(scan.id)},
                priority=queue.PRIORITY_BACKGROUND,
            )
            queued += 1
        except IntegrityError:
            # A scan of this site is already queued or running: nothing to do this round.
            session.rollback()
    if queued:
        logger.info("Scheduler queued %d re-scan(s)", queued)
    return queued
