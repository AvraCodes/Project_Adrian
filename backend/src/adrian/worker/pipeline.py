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
- Every scan records, in `stage_timings`, the seconds and peak memory of each stage and the
  size of its screenshots (worker/stage_meter.py), so we can see it fits a 1 GB machine.
"""

import logging
import statistics
import time
import uuid
from collections.abc import Callable
from dataclasses import replace
from urllib.parse import urlsplit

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
from adrian.rules.links import path_of
from adrian.scanner.blocking import BOT_WALL_REASONS, SlowDownTracker, classify_unreadable_page
from adrian.scanner.crawler import (
    CaptureQueue,
    CrawlPlan,
    LinkChecker,
    crawl_site,
)
from adrian.scanner.egress_proxy import EgressProxy
from adrian.scanner.evidence import EnrichedSiteEvidence, PageEvidence
from adrian.scanner.page_capture import POLITE_DELAY_SECONDS, CaptureResult, capture_pages
from adrian.storage.media import LocalMediaStore, MediaStore
from adrian.worker.stage_meter import StageMeter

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


# Statuses that mean "the site keeps automated visitors out" when the home page answers them.
BOT_WALL_STATUSES = frozenset({401, 403, 407, 429})

# Why a page was skipped, in words a site owner understands (scanner/blocking.py reasons).
SKIP_REASONS = {
    "refused": "the site turned us away",
    "rate_limited": "the site asked us to slow down",
    "challenge": "a bot check",
    "not_found": "page not found",
    "client_error": "the site answered with an error",
    "server_error": "the site had an error",
    "load_failed": "didn't load",
    "empty": "empty page",
}
# How many skipped pages a note names before it says "and N more".
SKIPPED_PAGES_NAMED = 5


def bot_wall_note(what_happened: str, egress_ip: str = "") -> str:
    """The note for a site that turns automated visitors away, and how to let Adrian in.

    It leads with reassurance (this isn't a privacy problem), then gives the web developer a
    safe rule: our name AND our server's address, page visits only. A rule on the user agent
    alone would let any bot that copies our name through, so we never suggest it.
    """
    # Without our server's address we give no rule at all: a rule on the name alone is unsafe.
    if egress_ip:
        advice = (
            "For your web developer: to let Adrian in, allow page visits (GET requests) whose "
            f'user agent contains "AdrianBot" and that come from our server\'s IP address '
            f"{egress_ip}."
        )
    else:
        advice = (
            "For your web developer: write to us for our server's IP address, then allow page "
            'visits (GET requests) from that address whose user agent contains "AdrianBot".'
        )
    return (
        f"We couldn't check this site: it turns away automated visitors ({what_happened}). "
        "That isn't a privacy problem and doesn't count against you. Adrian never gets around "
        f"this protection, so there is no score. {advice} Don't turn off bot protection for "
        "everyone. Then scan again."
    )


SHOPIFY_SLOW_DOWN_NOTE = (
    "We couldn't check this site: Shopify limits how fast automated visitors can open pages, "
    "and it asked us to stop. That isn't a privacy problem and doesn't count against you, and "
    "there's nothing to change on your side. Please try again in an hour."
)


def bot_wall(plan: CrawlPlan, captured: CaptureResult, egress_ip: str = "") -> str | None:
    """Return the note when the site kept us out entirely, else None (M9 plan, A3).

    "Kept out" means the home page was refused, rate-limited or a bot check, or no page we
    opened was readable and the reason was a wall. When the home page loads but some other
    pages are walled, we still score what we could read; scan_note names the skipped pages.
    """
    pages = captured.evidence.pages
    readable = [page for page in pages if page.capture_error is None]
    walled = [page for page in pages if page.block_reason in BOT_WALL_REASONS]
    home_status = next((status for url, status in plan.error_pages if _is_home(url)), None)
    home_walled = any(_is_home(page.url) for page in walled)
    nothing_readable = not readable and (
        walled or home_status in BOT_WALL_STATUSES or plan.rate_limited
    )
    if not home_walled and not nothing_readable:
        return None

    rate_limited = (
        home_status == 429
        or plan.rate_limited
        or captured.rate_limited
        or (bool(walled) and all(page.block_reason == "rate_limited" for page in walled))
    )
    if rate_limited and (plan.shopify or _loads_from_shopify(pages)):
        return SHOPIFY_SLOW_DOWN_NOTE
    if any(page.block_reason == "challenge" for page in walled):
        return bot_wall_note("it showed a 'checking your browser' page", egress_ip)
    if rate_limited:
        return bot_wall_note("it asked us to slow down and stop", egress_ip)
    status = home_status or next((page.http_status for page in walled if page.http_status), None)
    return bot_wall_note(f"it answered HTTP {status}" if status else "it refused", egress_ip)


def _is_home(url: str) -> bool:
    """True for the site's front page ("/" with no query), on www or not."""
    parts = urlsplit(url)
    return parts.path in ("", "/") and not parts.query


def _loads_from_shopify(pages: list[PageEvidence]) -> bool:
    """True when the pages load Shopify's own files: the site runs on Shopify."""
    return any(
        urlsplit(request.url).hostname == "cdn.shopify.com"
        for page in pages
        for request in page.requests
    )


def scan_note(
    plan: CrawlPlan,
    captured: CaptureResult,
    egress_ip: str = "",
    skipped_sections: tuple[str, ...] = (),
) -> str | None:
    """A plain note when the report is incomplete, shown above it (M7 task 7.3, M9 A3).

    Each case says what happened and what the owner can do, so a short or empty report is
    never a mystery: robots.txt kept us out, the site turned automated visitors away,
    nothing loaded, every page broke, the site asked us to slow down, we ran out of time,
    or some pages were skipped (named, with the reason).
    """
    if plan.robots_block:
        return ROBOTS_NOTES[plan.robots_block]
    walled_off = bot_wall(plan, captured, egress_ip)
    if walled_off:
        return walled_off
    readable = [page for page in captured.evidence.pages if page.capture_error is None]
    if not readable:
        return _nothing_readable_note(plan, captured)
    covered = len(readable)
    pages_word = "1 page" if covered == 1 else f"{covered} pages"
    if plan.rate_limited or captured.rate_limited:
        stopped = (
            f"The site asked us to visit more slowly, so after {pages_word} we stopped. This "
            f"report covers those {pages_word}. This is common on Shopify and isn't a fault "
            "on your site. A later scan may reach more."
        )
        # Still name the pages we skipped, so the owner knows what the score leaves out.
        skipped = _skipped_pages(plan, captured)
        return f"{stopped} Skipped: {_named(skipped)}." if skipped else stopped
    # `partial` means the scan's hard deadline stopped us, not that one page was slow.
    if plan.partial or captured.partial:
        return (
            f"We hit the time limit before checking every page: this report covers {covered} "
            f"of the {plan.pages_found} pages we found."
        )
    return _skipped_pages_note(plan, captured, covered, skipped_sections)


def _nothing_readable_note(plan: CrawlPlan, captured: CaptureResult) -> str:
    """No page could be read, and it wasn't a wall: the site is down, broken or empty."""
    home_status = next((status for url, status in plan.error_pages if _is_home(url)), None)
    if home_status is not None and home_status >= 500:
        return (
            f"Your home page answered with an error (HTTP {home_status}), so we couldn't "
            "scan any page. Please try again later."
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


def _skipped_pages(plan: CrawlPlan, captured: CaptureResult) -> list[tuple[str, str]]:
    """Pages left out of the report and why: captured but unreadable, refused during
    discovery (plan.error_pages), or too slow. Each URL once."""
    skipped: dict[str, str] = {}
    for page in captured.evidence.pages:
        if page.capture_error is not None:
            skipped[page.url] = SKIP_REASONS.get(page.block_reason or "", "too slow or broken")
    for url, status in plan.error_pages:
        reason = classify_unreadable_page(status, url)
        skipped.setdefault(url, SKIP_REASONS.get(reason.reason, "error") if reason else "error")
    for url in plan.slow_pages:
        skipped.setdefault(url, "too slow")
    return list(skipped.items())


def _named(skipped: list[tuple[str, str]]) -> str:
    """'/a (page not found), /b (a bot check) and 3 more'."""
    named = [f"{path_of(url)} ({reason})" for url, reason in skipped[:SKIPPED_PAGES_NAMED]]
    more = len(skipped) - len(named)
    if more:
        named.append(f"and {more} more")
    return ", ".join(named)


def _skipped_pages_note(
    plan: CrawlPlan, captured: CaptureResult, covered: int, skipped_sections: tuple[str, ...]
) -> str | None:
    """Name the pages we skipped and why, so the owner can tell a wall from a broken page."""
    skipped = _skipped_pages(plan, captured)
    sections = [f"/{section}/…" for section in skipped_sections]
    if not skipped and not sections and not captured.stopped_by_walls:
        return None
    parts = []
    if captured.stopped_by_walls:
        parts.append("Two pages in a row turned us away, so we stopped visiting more.")
    if skipped:
        pages = "1 page" if len(skipped) == 1 else f"{len(skipped)} pages"
        parts.append(f"We skipped {pages}: {_named(skipped)}.")
    if sections:
        parts.append(
            f"We left out {', '.join(sections)} because the site asked us to slow down there."
        )
    parts.append(f"This report covers the other {covered}. A later scan may reach them.")
    return " ".join(parts)


def run_scan(session: Session, scan_id: uuid.UUID, renew_lease: Callable[[], None]) -> None:
    """Capture a bounded set of pages and finish with the evidence collected so far."""
    settings = get_settings()
    media = LocalMediaStore(settings.media_dir)
    # Log lines from here on name the stage they come from (adrian/logs.py).
    set_log_field(stage="discovery")
    _start_fresh(session, scan_id, media)
    scan = session.get_one(Scan, scan_id)
    origin = session.get_one(Site, scan.site_id).origin
    # Seconds and peak memory per stage, saved on the scan as `stage_timings`.
    meter = StageMeter()
    screenshot_sizes: list[int] = []
    deadline = time.monotonic() + settings.scan_hard_timeout_seconds
    scanned = 0
    with EgressProxy(allow_private=settings.allow_private_targets) as proxy:
        with meter.stage("discovery"):
            plan = crawl_site(
                origin,
                proxy_url=proxy.url,
                user_agent=settings.scan_user_agent,
                max_pages=settings.scan_max_pages,
                page_timeout_s=settings.scan_page_timeout_seconds,
                deadline=deadline,
            )
        # Capture visits the plan's pages and adds links it finds in the rendered pages, so
        # sites that build their links in JavaScript aren't one-page scans (M9 B1).
        # Each new link is checked first (LinkChecker): no redirect into a page robots.txt
        # disallows, no error pages or files.
        link_checker = LinkChecker(
            origin,
            plan.robots,
            proxy_url=proxy.url,
            user_agent=settings.scan_user_agent,
            page_timeout_s=settings.scan_page_timeout_seconds,
            deadline=deadline,
        )
        capture_queue = CaptureQueue(plan, origin, settings.scan_max_pages, link_checker)

        def save_page(evidence, screenshot: bytes) -> None:
            nonlocal scanned
            # Screenshots are JPEGs (scanner/page_capture.py); their sizes are logged and
            # summed up on the scan, to check they stay light (M9 D1).
            key = f"scans/{scan_id}/pages/{scanned + 1}.jpg" if screenshot else None
            if key:
                media.put(key, screenshot, "image/jpeg")
                screenshot_sizes.append(len(screenshot))
                logger.info("screenshot %s: %.0f KB", key, len(screenshot) / 1024)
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
                .values(pages_found=capture_queue.pages_found, pages_scanned=scanned)
            )
            session.commit()
            renew_lease()

        # Capture follows the same "slow down" rule as discovery, and remembers what the
        # site already told it (scanner/blocking.SlowDownTracker).
        slow_down = SlowDownTracker()
        slow_down.waited = plan.slowed_down
        slow_down.skipped_sections = set(plan.skipped_sections)
        # When discovery was already told to stop (a second "slow down"), we visit nothing
        # more: the site wants us gone (rule 9). The note then explains the empty report.
        set_log_field(stage="capture")
        with meter.stage("capture"), link_checker:
            captured = capture_pages(
                origin,
                () if plan.rate_limited else capture_queue,
                pages_found=plan.pages_found,
                proxy_url=proxy.url,
                user_agent=settings.scan_user_agent,
                allow_private=settings.allow_private_targets,
                page_timeout_s=settings.scan_page_timeout_seconds,
                deadline=deadline,
                initially_partial=plan.partial,
                # Keep the pace robots.txt asked for (Crawl-delay), never faster than our own.
                polite_delay_s=max(POLITE_DELAY_SECONDS, plan.crawl_delay_s),
                on_page=save_page,
                slow_down=slow_down,
                # Address or link words: a "Privacy policy" link at /p is important too.
                is_important=capture_queue.is_important,
                # Notice pages keep up to 60 000 characters of text, others 12 000 (M9 E4).
                is_notice=capture_queue.is_notice,
                on_links=capture_queue.add_links,
            )
        # From here on, "pages found" includes the pages the rendered links led to.
        plan = replace(plan, pages_found=capture_queue.pages_found)
        # Keep page discovery progress even if the deadline expires before Chromium starts.
        session.execute(update(Scan).where(Scan.id == scan_id).values(pages_found=plan.pages_found))
        session.commit()

    # A site that keeps automated visitors out gets no findings and no score: the pages we
    # did see are not a fair picture of it, and AI money is not spent on it (M9 plan, A3).
    note = scan_note(
        plan, captured, settings.scan_egress_ip, tuple(sorted(slow_down.skipped_sections))
    )
    if bot_wall(plan, captured):
        renew_lease()  # lease fencing, as below: never overwrite a new owner's result
        _finish(session, scan_id, plan, scanned, _timings(meter, screenshot_sizes), note)
        return

    # Stage 2 (ADR-0011): enrich. With an API key and budget left, the AI adds notes the
    # interpretive checks prefer; without, checks use their keyword rules. Never fails a scan.
    set_log_field(stage="enrich")
    evidence = captured.evidence.model_copy(
        update={"error_pages": dict(plan.error_pages), "pages_found": plan.pages_found}
    )
    with meter.stage("enrich"):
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

    # Stages 3-4: run every check, then score.
    set_log_field(stage="checks")
    with meter.stage("checks"):
        findings, scan_score, not_run = _check_and_score(scan_id, enrichment.site)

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
            stage_timings=_timings(meter, screenshot_sizes),
            ai_used=enrichment.ai_used,
            notice_draft=enrichment.notice_draft,
            pages_found=plan.pages_found,
            pages_scanned=scanned,
            error=note,
        )
    )
    session.commit()


def _timings(meter: StageMeter, screenshot_sizes: list[int]) -> dict[str, object]:
    """Seconds and peak memory per stage, plus how heavy this scan's screenshots were."""
    timings = meter.timings()
    # Median and largest screenshot, to check they stay light (M9 D1: median <= 300 KB).
    if screenshot_sizes:
        timings["screenshots"] = {
            "count": len(screenshot_sizes),
            "median_kb": round(statistics.median(screenshot_sizes) / 1024, 1),
            "max_kb": round(max(screenshot_sizes) / 1024, 1),
        }
    logger.info("scan stage timings: %s", timings)
    return timings


def _finish(
    session: Session,
    scan_id: uuid.UUID,
    plan: CrawlPlan,
    scanned: int,
    stage_timings: dict[str, object],
    note: str | None,
) -> None:
    """Close a scan that has nothing to check: done, no findings, no score, a plain note."""
    session.execute(
        update(Scan)
        .where(Scan.id == scan_id)
        .values(
            status=ScanStatus.DONE,
            finished_at=func.now(),
            score=None,
            checks_not_run=sorted(REGISTRY),
            stage_timings=stage_timings,
            pages_found=plan.pages_found,
            pages_scanned=scanned,
            error=note,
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
