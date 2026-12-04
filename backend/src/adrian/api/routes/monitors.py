"""
Monitor endpoints: watch a site, prove you own it, and see what changed (M6, ADR-0014).

Big picture: from a report, an owner can ask Adrian to keep an eye on the site. We create a
monitor with a random token and show two ways to prove control (a meta tag or a DNS TXT
record). Only after `verify` succeeds does the worker's scheduler re-scan the site on its own
(CLAUDE.md rule 9). A verified owner can also ask for a fresh scan at once ("Scan now"),
which skips the recent-result reuse of `POST /api/scans`. The diff endpoint compares the
site's last two finished scans. v1 has no logins, so a monitor is reached by its unguessable
id (ADR-0008).
"""

import secrets
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adrian.api.rate_limit import scan_rate_limiter
from adrian.api.routes.reports import finding_out
from adrian.api.routes.scans import create_scan, find_active_scan, to_scan_out
from adrian.api.schemas import DiffOut, MonitorOut, ScanOut, VerificationSteps
from adrian.config import get_settings
from adrian.db.models import Finding, Monitor, Page, Scan, ScanStatus, Site
from adrian.db.session import get_session
from adrian.reporting.diff import diff_findings
from adrian.scanner.verify import META_NAME, TXT_PREFIX, verify_site
from adrian.worker import queue

router = APIRouter(tags=["monitors"])
DbSession = Annotated[Session, Depends(get_session)]

RECENT_SCANS = 10


def _load(session: Session, monitor_id: uuid.UUID) -> tuple[Monitor, Site]:
    row = session.execute(
        select(Monitor, Site).join(Site, Site.id == Monitor.site_id).where(Monitor.id == monitor_id)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Monitor not found.")
    return row[0], row[1]


def _limit_per_visitor(request: Request) -> None:
    """Share the per-IP scan limit (ADR-0015): answer 429 when this visitor is over it."""
    limit = get_settings().scan_rate_limit_per_ip_per_minute
    client_ip = request.client.host if request.client else "unknown"
    if not scan_rate_limiter.allow(client_ip, limit):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please wait a minute."
        )


def _monitor_out(
    session: Session, monitor: Monitor, site: Site, message: str | None = None
) -> MonitorOut:
    scans = session.scalars(
        select(Scan)
        .where(Scan.site_id == site.id)
        .order_by(Scan.created_at.desc())
        .limit(RECENT_SCANS)
    )
    host = site.origin.split("://", 1)[-1].split(":")[0].removeprefix("www.")
    return MonitorOut(
        id=monitor.id,
        site_id=site.id,
        origin=site.origin,
        verified=monitor.verified_at is not None,
        verified_at=monitor.verified_at,
        verification_lost_at=monitor.verification_lost_at,
        rescan_every_hours=monitor.rescan_every_hours,
        verification=VerificationSteps(
            meta_tag=f'<meta name="{META_NAME}" content="{monitor.verification_token}">',
            dns_txt_name=host,
            dns_txt_value=f"{TXT_PREFIX}{monitor.verification_token}",
        ),
        verification_message=message,
        recent_scans=[to_scan_out(scan, site.origin) for scan in scans],
    )


@router.post(
    "/api/sites/{site_id}/monitors",
    response_model=MonitorOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "No such site."},
        429: {"description": "Too many requests."},
    },
)
def create_monitor(site_id: uuid.UUID, request: Request, session: DbSession) -> MonitorOut:
    """Start watching a site. Re-scans begin once ownership is verified."""
    # No logins in v1, so the per-visitor limit stops anyone flooding us with monitors.
    _limit_per_visitor(request)
    site = session.get(Site, site_id)
    if site is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Site not found.")
    monitor = Monitor(site_id=site.id, verification_token=secrets.token_urlsafe(16))
    session.add(monitor)
    session.commit()
    return _monitor_out(session, monitor, site)


@router.get(
    "/api/monitors/{monitor_id}",
    response_model=MonitorOut,
    responses={404: {"description": "No such monitor."}},
)
def get_monitor(monitor_id: uuid.UUID, session: DbSession) -> MonitorOut:
    """A monitor: whether it's verified, how to verify, and the site's recent scans."""
    monitor, site = _load(session, monitor_id)
    return _monitor_out(session, monitor, site)


@router.post(
    "/api/monitors/{monitor_id}/verify",
    response_model=MonitorOut,
    responses={
        404: {"description": "No such monitor."},
        429: {"description": "Too many requests."},
    },
)
def verify_monitor(monitor_id: uuid.UUID, request: Request, session: DbSession) -> MonitorOut:
    """Look for the meta tag or DNS record now; on success, monitoring starts."""
    monitor, site = _load(session, monitor_id)
    if monitor.verified_at is not None:
        return _monitor_out(session, monitor, site, "This site is already verified.")
    # Verifying makes an outbound request, so it shares the per-visitor limit with scans.
    _limit_per_visitor(request)
    settings = get_settings()
    result = verify_site(
        site.origin,
        monitor.verification_token,
        allow_private=settings.allow_private_targets,
        user_agent=settings.scan_user_agent,
    )
    if result.method is not None:
        # Verifying again also resumes a monitor paused after failed re-checks (ADR-0024).
        monitor.verified_at = func.now()
        monitor.verification_failures = 0
        monitor.verification_lost_at = None
        session.commit()
        session.refresh(monitor)
    return _monitor_out(session, monitor, site, result.detail)


@router.post(
    "/api/monitors/{monitor_id}/scan",
    response_model=ScanOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"model": ScanOut, "description": "A scan already queued or running (reused=true)."},
        404: {"description": "No such monitor."},
        409: {"description": "The site isn't verified yet."},
        429: {"description": "Too many requests."},
    },
)
def scan_monitor_now(
    monitor_id: uuid.UUID, request: Request, response: Response, session: DbSession
) -> ScanOut:
    """Start a fresh scan for a verified owner, even if one finished a few minutes ago."""
    _limit_per_visitor(request)
    monitor, site = _load(session, monitor_id)
    # Only a proven owner may skip the reuse rule: it is what keeps strangers from making
    # us re-crawl someone else's site over and over.
    if monitor.verified_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Verify that you run this site first.")

    # Never run two scans of one site at once: hand back the one in progress. A queued
    # scheduled re-scan now has a person waiting for it, so it moves to the front.
    active = find_active_scan(session, site)
    if active is None:
        scan = create_scan(session, site, monitor_id=monitor.id)
        if scan is not None:
            return to_scan_out(scan, site.origin)
        # Someone queued a scan of this site between our check and our insert: use theirs.
        active = find_active_scan(session, site)
        if active is None:
            raise HTTPException(status.HTTP_409_CONFLICT, "Please try again in a moment.")
    if active.status == ScanStatus.QUEUED:
        queue.promote_scan_job(session, str(active.id))
    response.status_code = status.HTTP_200_OK
    return to_scan_out(active, site.origin, reused=True)


@router.get(
    "/api/monitors/{monitor_id}/diff",
    response_model=DiffOut,
    responses={
        404: {"description": "No such monitor or scan."},
        409: {"description": "Fewer than two finished scans."},
    },
)
def monitor_diff(
    monitor_id: uuid.UUID,
    session: DbSession,
    from_scan: Annotated[uuid.UUID | None, Query(alias="from")] = None,
    to_scan: Annotated[uuid.UUID | None, Query(alias="to")] = None,
) -> DiffOut:
    """What changed between two finished scans of the site (default: the last two)."""
    _monitor, site = _load(session, monitor_id)
    done = list(
        session.scalars(
            select(Scan)
            .where(Scan.site_id == site.id, Scan.status == ScanStatus.DONE)
            .order_by(Scan.finished_at.desc(), Scan.created_at.desc(), Scan.id.desc())
        )
    )
    by_id = {scan.id: scan for scan in done}
    if from_scan is None and to_scan is None:
        if len(done) < 2:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "We need two finished scans of this site to compare."
            )
        newer, older = done[0], done[1]
    else:
        older = by_id.get(from_scan) if from_scan else None
        newer = by_id.get(to_scan) if to_scan else None
        if older is None or newer is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Scan not found for this site.")
        # Accept the two scans in either order: "from" is always the earlier one. `done` is
        # newest first with a fixed tie-breaker, so equal finish times still give one order.
        if done.index(older) < done.index(newer):
            older, newer = newer, older

    def findings_of(scan: Scan) -> list[Finding]:
        return list(session.scalars(select(Finding).where(Finding.scan_id == scan.id)))

    newer_pages = list(session.scalars(select(Page).where(Page.scan_id == newer.id)))
    screenshots = {
        page.url: f"/media/{page.screenshot_key}" for page in newer_pages if page.screenshot_key
    }
    # Pages the newer scan read properly; a problem on any other page isn't "fixed".
    pages_read = [page.url for page in newer_pages if not page.evidence.get("capture_error")]
    result = diff_findings(
        findings_of(older),
        findings_of(newer),
        older.ruleset_version,
        newer.ruleset_version,
        newer_checks_not_run=newer.checks_not_run,
        newer_pages_read=pages_read,
    )
    return DiffOut(
        from_scan=to_scan_out(older, site.origin),
        to_scan=to_scan_out(newer, site.origin),
        new=[finding_out(f, screenshots) for f in result.new],
        fixed=[finding_out(f, {}) for f in result.fixed],
        not_rechecked=[finding_out(f, {}) for f in result.not_rechecked],
        unchanged=[finding_out(f, screenshots) for f in result.unchanged],
        ruleset_changed=result.ruleset_changed,
    )
