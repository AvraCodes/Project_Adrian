"""
The scan pipeline: what the worker does with one scan job.

The worker clears an earlier attempt, discovers and captures same-origin pages (storing each
page's evidence and screenshot as it goes), runs every DPDP check on the evidence, scores
the findings, and marks the scan done (ARCHITECTURE §5, ADR-0011). Between capture and checks,
the optional AI enrich stage (ai/enrich.py) adds notes and drafts a notice; without an API key
it does nothing and the checks use their keyword rules.

What already behaves like the real thing:
- A retried scan starts by deleting the pages, findings and screenshots an earlier attempt
  left behind, so retries never duplicate rows or leave orphan files (ARCHITECTURE §12).
- When robots.txt keeps us off the whole site, the scan still finishes, with a plain note
  in `scans.error` telling the user why no pages were scanned.
- Findings (with fingerprints, ADR-0013), the score (ADR-0006) and `done` are written in
  one transaction. A scan with no readable page gets no findings and no score.
- `mark_scan_failed` and `fail_scans_whose_job_gave_up` turn a scan `failed` with a
  plain-language message once its job has no retries left.
"""

import logging
import time
import uuid
from collections.abc import Callable

from sqlalchemy import cast, delete, func, select, update
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Session

from adrian.ai.client import AiClient
from adrian.ai.enrich import enrich
from adrian.checks import REGISTRY, run_all
from adrian.checks.base import checked_pages
from adrian.config import get_settings
from adrian.db.models import Finding, Job, JobKind, JobStatus, Page, Scan, ScanStatus, Site
from adrian.logs import set_log_field
from adrian.reporting.fingerprint import fingerprint
from adrian.reporting.score import score
from adrian.scanner.crawler import CrawlPlan, crawl_site
from adrian.scanner.egress_proxy import EgressProxy
from adrian.scanner.evidence import EnrichedSiteEvidence
from adrian.scanner.page_capture import CaptureResult, capture_pages
from adrian.storage.media import LocalMediaStore, MediaStore

logger = logging.getLogger("adrian.worker")

# What a user sees when a scan could not be finished. Technical detail goes to the logs.
SCAN_FAILED_MESSAGE = "We couldn't finish scanning this site. Please try again later."

# Shown (via `scans.error`, with status `done`) when robots.txt stopped the whole scan.
ROBOTS_NOTES = {
    "disallowed": (
        "This site's robots.txt asks crawlers like Adrian not to visit its pages, so no "
        "pages were scanned. Allow Adrian in robots.txt and scan again."
    ),
    "unreachable": (
        "We couldn't read this site's robots.txt, so to be safe no pages were scanned. "
        "Please try again later."
    ),
}


def scan_note(plan: CrawlPlan, captured: CaptureResult) -> str | None:
    """A plain note when the report is incomplete, shown above it (M7 task 7.3).

    Each case says what happened and what the owner can do, so a short or empty report is
    never a mystery: robots.txt kept us out, the site refused automated visitors, nothing
    loaded, every page broke, we ran out of time part-way, or some pages were too slow or
    broke. Only pages that loaded count as covered.
    """
    if plan.robots_block:
        return ROBOTS_NOTES[plan.robots_block]
    readable = [page for page in captured.evidence.pages if page.capture_error is None]
    if not readable:
        home_status = next(
            (
                status
                for url, status in plan.error_pages
                if url.rstrip("/") == captured.evidence.origin.rstrip("/")
            ),
            None,
        )
        if home_status in (401, 403, 429):
            return (
                f"Your home page answered with an error (HTTP {home_status}). Many sites send "
                "this to automated visitors, so we couldn't scan any page. If you use a bot "
                "shield or firewall, allow Adrian's user agent and scan again."
            )
        if captured.evidence.pages:
            return (
                "Every page we opened froze or failed to load, so nothing could be checked. "
                "Please try again later."
            )
        return (
            "We couldn't load any page of this site. It may be down, very slow, or blocking "
            "automated visitors. Please try again later."
        )
    # `partial` means the scan's hard deadline stopped us, not that one page was slow.
    covered = len(readable)
    if plan.partial or captured.partial:
        return (
            f"We hit the time limit before checking every page: this report covers {covered} "
            f"of the {plan.pages_found} pages we found."
        )
    # Some pages were too slow during discovery, or loaded but broke in the browser.
    unreadable = len(captured.evidence.pages) - covered + len(plan.slow_pages)
    if unreadable:
        pages = "1 page was" if unreadable == 1 else f"{unreadable} pages were"
        return (
            f"{pages} too slow or failed to load, so this report covers the other {covered}. "
            "Scanning again later may reach them."
        )
    return None


def run_scan(session: Session, scan_id: uuid.UUID, renew_lease: Callable[[], None]) -> None:
    """Capture a bounded set of pages and finish with the evidence collected so far."""
    settings = get_settings()
    media = LocalMediaStore(settings.media_dir)
    # Log lines from here on name the stage they come from (adrian/logs.py).
    set_log_field(stage="capture")
    _start_fresh(session, scan_id, media)
    scan = session.get_one(Scan, scan_id)
    origin = session.get_one(Site, scan.site_id).origin
    started = time.monotonic()
    deadline = started + settings.scan_hard_timeout_seconds
    scanned = 0
    with EgressProxy(allow_private=settings.allow_private_targets) as proxy:
        plan = crawl_site(
            origin,
            proxy_url=proxy.url,
            user_agent=settings.scan_user_agent,
            max_pages=settings.scan_max_pages,
            page_timeout_s=settings.scan_page_timeout_seconds,
            deadline=deadline,
        )

        def save_page(evidence, screenshot: bytes) -> None:
            nonlocal scanned
            key = f"scans/{scan_id}/pages/{scanned + 1}.png" if screenshot else None
            if key:
                media.put(key, screenshot, "image/png")
            session.add(
                Page(
                    scan_id=scan_id,
                    url=evidence.url,
                    http_status=evidence.http_status,
                    title=evidence.title,
                    screenshot_key=key,
                    evidence=evidence.model_dump(mode="json"),
                )
            )
            scanned += 1
            session.execute(
                update(Scan)
                .where(Scan.id == scan_id)
                .values(pages_found=plan.pages_found, pages_scanned=scanned)
            )
            session.commit()
            renew_lease()

        captured = capture_pages(
            origin,
            plan.urls,
            pages_found=plan.pages_found,
            proxy_url=proxy.url,
            user_agent=settings.scan_user_agent,
            allow_private=settings.allow_private_targets,
            page_timeout_s=settings.scan_page_timeout_seconds,
            deadline=deadline,
            initially_partial=plan.partial,
            on_page=save_page,
        )
        # Keep page discovery progress even if the deadline expires before Chromium starts.
        session.execute(update(Scan).where(Scan.id == scan_id).values(pages_found=plan.pages_found))
        session.commit()
    capture_seconds = round(time.monotonic() - started, 3)

    # Stage 2 (ADR-0011): enrich. With an API key and budget left, the AI adds notes the
    # interpretive checks prefer; without, checks use their keyword rules. Never fails a scan.
    set_log_field(stage="enrich")
    evidence = captured.evidence.model_copy(update={"error_pages": dict(plan.error_pages)})
    enrich_started = time.monotonic()
    enrichment = enrich(
        evidence,
        AiClient(
            session,
            settings.anthropic_api_key.get_secret_value(),
            settings.ai_daily_budget_usd,
        ),
        model=settings.adrian_ai_model,
        fast_model=settings.adrian_ai_fast_model,
    )
    enrich_seconds = round(time.monotonic() - enrich_started, 3)

    # Stages 3-4: run every check, then score.
    set_log_field(stage="checks")
    checks_started = time.monotonic()
    findings, scan_score, not_run = _check_and_score(scan_id, enrichment.site)
    checks_seconds = round(time.monotonic() - checks_started, 3)

    # Last lease check right before we declare the scan done, so a worker that lost its job
    # while capturing can't overwrite the new owner's result (lease fencing, Q9).
    renew_lease()
    # Findings, score and "done" are written in one transaction: a report is never half
    # there (ARCHITECTURE §12).
    session.add_all(findings)
    session.execute(
        update(Scan)
        .where(Scan.id == scan_id)
        .values(
            status=ScanStatus.DONE,
            finished_at=func.now(),
            score=scan_score,
            checks_not_run=not_run,
            stage_timings={
                "capture": capture_seconds,
                "enrich": enrich_seconds,
                "checks": checks_seconds,
            },
            ai_used=enrichment.ai_used,
            notice_draft=enrichment.notice_draft,
            pages_found=plan.pages_found,
            pages_scanned=scanned,
            error=scan_note(plan, captured),
        )
    )
    session.commit()


def _check_and_score(
    scan_id: uuid.UUID, site: EnrichedSiteEvidence
) -> tuple[list[Finding], int | None, list[str]]:
    """Run every check on the evidence; return the finding rows, score and checks not run.

    With no readable page (robots.txt blocked us, or every page broke) there is nothing to
    judge: no findings and no score, rather than a report full of false "not found" results.
    """
    if not checked_pages(site):
        return [], None, sorted(REGISTRY)
    run = run_all(site)
    if run.crashed_checks:
        logger.error("Scan %s: checks crashed: %s", scan_id, ", ".join(run.crashed_checks))
    rows = [
        Finding(
            scan_id=scan_id,
            check_id=finding.check_id,
            result=finding.result.value,
            severity=finding.severity.value,
            title=finding.title,
            summary=finding.summary,
            fix=finding.fix,
            page_url=finding.page_url,
            evidence=finding.evidence,
            fingerprint=fingerprint(finding),
        )
        for finding in run.findings
    ]
    # A score that silently leaves out a crashed check would look better than the site is.
    # Keep the findings that did run, but give no score (the report lists checks_not_run).
    return (
        rows,
        None if run.crashed_checks else score(run.findings).value,
        sorted(run.crashed_checks),
    )


def _start_fresh(session: Session, scan_id: uuid.UUID, media: MediaStore) -> None:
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
            # The score and timings belong to one attempt too; never show a stale score.
            score=None,
            stage_timings={},
            checks_not_run=[],
            ai_used=False,
            notice_draft=None,
        )
    )
    # A job pointing at a scan that no longer exists is a bug worth failing loudly on.
    if result.rowcount != 1:
        session.rollback()
        raise LookupError(f"scan {scan_id} not found")
    session.commit()

    # Screenshots from the earlier attempt would otherwise stay on disk with no row pointing
    # at them, which breaks our own retention promise (CLAUDE.md rule 13).
    media.delete_prefix(f"scans/{scan_id}")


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
