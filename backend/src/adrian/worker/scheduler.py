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
import uuid
from collections.abc import Callable

from sqlalchemy import case, exists, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from adrian.db.models import JobKind, Monitor, Scan, ScanStatus, ScanTrigger, Site
from adrian.worker import queue

logger = logging.getLogger("adrian.worker")

# How often the worker loop runs the scheduler.
SCHEDULE_EVERY_SECONDS = 600

# Failed ownership checks in a row before a monitor is paused.
MAX_FAILED_CHECKS = 2

# Each check is a network call made while the worker takes no jobs, so a round checks at
# most this many monitors; the rest are still due and get their turn 10 minutes later.
MAX_CHECKS_PER_RUN = 20


def _due_monitors(session: Session) -> list[Monitor]:
    """Up to MAX_CHECKS_PER_RUN verified monitors whose site is due and not being scanned.

    Due means the site's latest scan is older than the monitor's interval (or there is none).
    A site that already has a queued or running scan is left out *before* its ownership is
    checked, so a check is only counted when a re-scan can really follow.
    """
    latest = (
        select(Scan.site_id, func.max(Scan.created_at).label("last_scan"))
        .group_by(Scan.site_id)
        .subquery()
    )
    active = exists().where(
        Scan.site_id == Monitor.site_id,
        Scan.status.in_((ScanStatus.QUEUED, ScanStatus.RUNNING)),
    )
    now = func.now()
    due = (
        select(Monitor)
        .outerjoin(latest, latest.c.site_id == Monitor.site_id)
        .where(
            Monitor.verified_at.is_not(None),
            ~active,
            (latest.c.last_scan.is_(None))
            | (
                latest.c.last_scan
                < now - func.make_interval(0, 0, 0, 0, Monitor.rescan_every_hours)
            ),
        )
        .order_by(Monitor.created_at)
        .limit(MAX_CHECKS_PER_RUN)
    )
    return list(session.scalars(due))


def _record_check(session: Session, monitor_id: uuid.UUID, owned: bool) -> bool:
    """Save one ownership check; True if the monitor is still verified afterwards.

    Each outcome is one conditional UPDATE, so it can't undo what happened meanwhile: if
    another scheduler paused the monitor, or the owner re-verified it while our check was
    in flight, the database's current state wins and we never queue for a paused monitor.
    """
    still_verified = Monitor.id == monitor_id, Monitor.verified_at.is_not(None)
    if owned:
        statement = update(Monitor).where(*still_verified).values(verification_failures=0)
    else:
        failures = Monitor.verification_failures + 1
        pause = failures >= MAX_FAILED_CHECKS
        statement = (
            update(Monitor)
            .where(*still_verified)
            .values(
                verification_failures=failures,
                verified_at=case((pause, None), else_=Monitor.verified_at),
                verification_lost_at=case((pause, func.now()), else_=None),
            )
        )
    row = session.execute(statement.returning(Monitor.verified_at)).first()
    session.commit()
    return row is not None and row.verified_at is not None


def enqueue_due_rescans(
    session: Session,
    ruleset_version: str,
    region: str,
    still_owned: Callable[[str, str], bool],
) -> int:
    """Queue one scheduled scan per due monitor whose owner still has control."""
    due = [
        (monitor.id, monitor.site_id, monitor.verification_token)
        for monitor in _due_monitors(session)
    ]
    # End the read transaction: no database work stays open during the network checks.
    session.commit()
    queued = 0
    for monitor_id, site_id, token in due:
        origin = session.get_one(Site, site_id).origin
        session.commit()
        owned = still_owned(origin, token)
        if not _record_check(session, monitor_id, owned):
            logger.warning(
                "Ownership check failed %d times in a row for %s; monitor paused",
                MAX_FAILED_CHECKS,
                origin,
            )
            continue
        if not owned:
            # Probably a blip: scan anyway this time, and look again before the next re-scan.
            logger.warning("Ownership check failed once for %s; scanning anyway", origin)
        scan = Scan(
            site_id=site_id,
            monitor_id=monitor_id,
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
            # A scan of this site was queued meanwhile: nothing to do this round.
            session.rollback()
    if queued:
        logger.info("Scheduler queued %d re-scan(s)", queued)
    return queued
