"""
Scan endpoints: start a scan, and read one.

Big picture: `POST /api/scans` is the front door of Adrian. A visitor sends an address; we
make sure it's a website we may scan, work out which site it really is (its canonical
origin), and then either hand back a scan that already exists (finished in the last few
minutes, or still running) or queue a new one for the worker. The API itself never crawls:
the only outbound traffic is the capped redirect check in `scanner/urls.py` (ARCHITECTURE §5).

Order of `POST /api/scans`:
  1. rate limit per client IP (ADR-0015)           → 429
  2. validate + canonical origin (network guard)   → 400 with a friendly message
  3. find or create the site row
  4. reuse a recent `done` scan, or the active one  → 200, reused=true
  5. else create scan + job in one transaction      → 201
"""

import logging
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated
from urllib.parse import unquote, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from adrian.api.rate_limit import scan_rate_limiter
from adrian.api.schemas import PageNote, ScanCreate, ScanOut
from adrian.config import get_settings
from adrian.db.models import JobKind, Page, Scan, ScanStatus, ScanTrigger, Site
from adrian.db.session import get_session
from adrian.logs import safe_url
from adrian.scanner.urls import canonical_origin, normalise_input
from adrian.worker import queue

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/scans", tags=["scans"])

DbSession = Annotated[Session, Depends(get_session)]

ACTIVE_STATUSES = (ScanStatus.QUEUED, ScanStatus.RUNNING)


# The live scan view shows the last few pages read. Paths only, short, and with anything
# that looks personal (an email, a reset token) masked: rule 13, show as little as possible.
RECENT_PAGES_SHOWN = 5
RECENT_PATH_MAX_CHARS = 80
# A token: 20+ letters and digits (base64 and URL-safe base64 included), or long hex.
TOKEN_LIKE_SEGMENT = re.compile(r"^(?=.*\d)(?=.*[a-zA-Z])[A-Za-z0-9_+/=-]{20,}$|^[0-9a-fA-F]{16,}$")
# Ten or more digits in a row: most likely a phone number.
PHONE_LIKE = re.compile(r"\d{10,}")


def progress_path(url: str) -> str:
    """A page address as the scan view shows it: `/privacy`, never host, query or fragment.

    `/u/a%40b.com` becomes `/u/…` and `/reset/8f3a…` becomes `/reset/…`, so a link that
    carries someone's email or a secret token never appears on screen.
    """
    path = urlsplit(url).path.split(";", 1)[0] or "/"
    segments = ["…" if _looks_personal(segment) else segment for segment in path.split("/")]
    shown = "/".join(segments)
    if len(shown) > RECENT_PATH_MAX_CHARS:
        shown = shown[: RECENT_PATH_MAX_CHARS - 1] + "…"
    return shown


def _looks_personal(segment: str) -> bool:
    """True for a path segment that may carry an email, a phone number or a secret token.

    We decode twice (`%2540` is a double-encoded `@`) and judge each dot-separated piece,
    so a JWT (`header.payload.signature`) is caught by its long first piece.
    """
    decoded = unquote(unquote(segment))
    if "@" in decoded or PHONE_LIKE.search(decoded):
        return True
    return any(TOKEN_LIKE_SEGMENT.match(piece) for piece in decoded.split("."))


def recent_pages(session: Session, scan: Scan) -> list[str]:
    """The last pages a running scan read, newest first. Empty outside a run.

    Only the URL column is read (never the large evidence column), through the scan_id
    index, so the web app's poll every 2 seconds stays cheap.
    """
    if scan.status != ScanStatus.RUNNING:
        return []
    urls = session.scalars(
        select(Page.url)
        .where(Page.scan_id == scan.id)
        .order_by(Page.id.desc())
        .limit(RECENT_PAGES_SHOWN)
    ).all()
    return [progress_path(url) for url in urls]


# The live feed lists every page read so far; a scan reads at most 30.
PAGE_NOTES_SHOWN = 30


def page_title(title: str | None) -> str | None:
    """A page title as the scan view shows it: words that look personal masked, 80 chars max."""
    words = ["…" if _looks_personal(word) else word for word in (title or "").split()]
    shown = " ".join(words)
    if len(shown) > RECENT_PATH_MAX_CHARS:
        shown = shown[: RECENT_PATH_MAX_CHARS - 1] + "…"
    return shown or None


def page_notes(session: Session, scan: Scan) -> list[PageNote]:
    """One "what we saw" note per page a running scan read, oldest first. Empty outside a run.

    Like recent_pages, only small columns are read (the worker's precomputed `glance`,
    never the evidence). Rows saved before `glance` existed (NULL) are skipped: we'd rather
    show no note than a note claiming "0 forms" we never counted.
    """
    if scan.status != ScanStatus.RUNNING:
        return []
    rows = session.execute(
        select(Page.url, Page.title, Page.glance)
        .where(Page.scan_id == scan.id, Page.glance.is_not(None))
        .order_by(Page.id)
        .limit(PAGE_NOTES_SHOWN)
    ).all()
    return [
        PageNote(path=progress_path(url), title=page_title(title), **glance)
        for url, title, glance in rows
    ]


def to_scan_out(
    scan: Scan,
    origin: str,
    reused: bool = False,
    recent: list[str] | None = None,
    notes: list[PageNote] | None = None,
) -> ScanOut:
    """Database row → API shape (the origin lives on the site row, so it's passed in)."""
    return ScanOut(
        id=scan.id,
        site_id=scan.site_id,
        origin=origin,
        status=scan.status.value,
        trigger=scan.trigger.value,
        ruleset_version=scan.ruleset_version,
        pages_found=scan.pages_found,
        pages_scanned=scan.pages_scanned,
        score=scan.score,
        error=scan.error,
        created_at=scan.created_at,
        started_at=scan.started_at,
        finished_at=scan.finished_at,
        reused=reused,
        recent_pages=recent or [],
        page_notes=notes or [],
    )


def resolve_origin(raw_url: str) -> str:
    """Tidy the typed address and find the site's canonical origin, or answer 400."""
    settings = get_settings()
    try:
        return canonical_origin(
            normalise_input(raw_url),
            allow_private=settings.allow_private_targets,
            user_agent=settings.scan_user_agent,
        )
    except ValueError as err:
        # The scanner's errors carry a user-friendly message (str) and a technical one
        # (.detail) for us. Only the friendly one leaves the API.
        logger.info("Scan request refused for %r: %s", safe_url(raw_url), type(err).__name__)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(err)) from err


def find_or_create_site(session: Session, origin: str) -> Site:
    """The site row for this origin; created the first time anyone scans it."""
    site = session.scalar(select(Site).where(Site.origin == origin))
    if site is not None:
        return site
    site = Site(origin=origin)
    session.add(site)
    try:
        session.commit()
    except IntegrityError:
        # Someone created the same site a moment ago (unique origin): use theirs.
        session.rollback()
        site = session.scalars(select(Site).where(Site.origin == origin)).one()
    return site


def find_active_scan(session: Session, site: Site) -> Scan | None:
    """The site's scan that is still queued or running, if any (at most one per site)."""
    return session.scalar(
        select(Scan).where(Scan.site_id == site.id, Scan.status.in_(ACTIVE_STATUSES))
    )


def find_reusable_scan(session: Session, site: Site) -> Scan | None:
    """A scan we should hand back instead of starting a new one, if any.

    Either one that is still queued/running (never run two scans of one site at once), or
    one that finished successfully within SCAN_REUSE_MINUTES (the site barely changed).
    """
    active = find_active_scan(session, site)
    if active is not None:
        return active
    reuse_after = datetime.now(UTC) - timedelta(minutes=get_settings().scan_reuse_minutes)
    return session.scalar(
        select(Scan)
        .where(
            Scan.site_id == site.id,
            Scan.status == ScanStatus.DONE,
            Scan.finished_at >= reuse_after,
        )
        .order_by(Scan.finished_at.desc())
        .limit(1)
    )


def create_scan(session: Session, site: Site, monitor_id: uuid.UUID | None = None) -> Scan | None:
    """Insert a queued scan and its job, committed together. None if we lost a race.

    `monitor_id` is set when an owner asks for the scan from their monitor page.
    """
    settings = get_settings()
    scan = Scan(
        site_id=site.id,
        monitor_id=monitor_id,
        status=ScanStatus.QUEUED,
        trigger=ScanTrigger.MANUAL,
        ruleset_version=settings.ruleset_version,
        region=settings.scan_region,
    )
    session.add(scan)
    try:
        # Flush first so the scan gets its id and the one-active-scan-per-site index is
        # checked now; `enqueue` then commits scan and job in the same transaction.
        session.flush()
        queue.enqueue(session, JobKind.SCAN, {"scan_id": str(scan.id)})
    except IntegrityError:
        # Another request queued a scan of this site between our check and our insert.
        session.rollback()
        return None
    return scan


@router.post(
    "",
    response_model=ScanOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"model": ScanOut, "description": "An existing scan was returned (reused=true)."},
        400: {"description": "The address isn't a website Adrian can scan."},
        429: {"description": "Too many scans from this network in the last minute."},
    },
)
def create_or_reuse_scan(
    body: ScanCreate, request: Request, response: Response, session: DbSession
) -> ScanOut:
    """Start a scan of a website, or hand back a recent/running scan of the same site."""
    # 1. Rate limit before doing any work, including the outbound redirect check.
    client_ip = request.client.host if request.client else "unknown"
    if not scan_rate_limiter.allow(client_ip, get_settings().scan_rate_limit_per_ip_per_minute):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many scans from your network. Please wait a minute and try again.",
        )

    # 2–3. Which site is this, really?
    origin = resolve_origin(body.url)
    site = find_or_create_site(session, origin)

    # 4. Hand back an existing scan when there is one.
    existing = find_reusable_scan(session, site)
    if existing is not None:
        # A queued scheduled re-scan now has a person waiting for it: let it go first.
        if existing.status == ScanStatus.QUEUED:
            queue.promote_scan_job(session, str(existing.id))
        response.status_code = status.HTTP_200_OK
        return to_scan_out(existing, origin, reused=True)

    # 5. Queue a new scan. If we lost a race, the winner's scan is the active one.
    scan = create_scan(session, site)
    if scan is None:
        winner = find_reusable_scan(session, site)
        if winner is None:  # the other scan already failed: extremely unlikely, be honest
            raise HTTPException(status.HTTP_409_CONFLICT, "Please try again in a moment.")
        response.status_code = status.HTTP_200_OK
        return to_scan_out(winner, origin, reused=True)
    logger.info("Queued scan %s for %s", scan.id, origin)
    return to_scan_out(scan, origin)


@router.get("/{scan_id}", response_model=ScanOut, responses={404: {"description": "No such scan."}})
def get_scan(scan_id: uuid.UUID, session: DbSession) -> ScanOut:
    """Status, progress and (once done) score of one scan. The web app polls this."""
    row = session.execute(
        select(Scan, Site.origin).join(Site, Site.id == Scan.site_id).where(Scan.id == scan_id)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scan not found.")
    scan, origin = row
    return to_scan_out(
        scan, origin, recent=recent_pages(session, scan), notes=page_notes(session, scan)
    )
