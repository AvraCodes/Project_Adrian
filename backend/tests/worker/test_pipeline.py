"""
Tests for the M2 scan pipeline in worker/pipeline.py.

Big picture: a scan may be retried after a crash half-way through. The retry must start by
removing what the earlier attempt wrote (rows and screenshots), so the report never shows
duplicate pages or findings and no orphan files stay on disk (ARCHITECTURE §12). Media is
written to a temporary folder per test.
"""

import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from adrian.checks import REGISTRY
from adrian.config import get_settings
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
from adrian.scanner.crawler import CrawlPlan
from adrian.scanner.evidence import PageEvidence, RequestRecord, SiteEvidence
from adrian.scanner.page_capture import CaptureResult
from adrian.storage.media import LocalMediaStore
from adrian.worker import pipeline

# Stand-in screenshot bytes for these offline tests (old scans saved PNGs, new ones JPEGs).
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"test screenshot"
JPEG_BYTES = b"\xff\xd8\xff" + b"test screenshot"


@pytest.fixture(autouse=True)
def media_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point the media store at a temporary folder, so tests never write into the repo."""
    folder = tmp_path / "media"
    monkeypatch.setenv("MEDIA_DIR", str(folder))
    get_settings.cache_clear()
    yield folder
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def no_stub_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep unit tests offline; crawler and browser details have their own integration tests."""
    monkeypatch.setattr(
        pipeline, "crawl_site", lambda origin, **_kwargs: CrawlPlan((origin + "/",), 1)
    )

    def capture(origin, urls, *, pages_found, on_page, **_kwargs):
        # One page per planned URL, like the real capture (an empty plan captures nothing).
        pages = [PageEvidence(url=url, title="Fresh capture") for url in urls]
        for page in pages:
            on_page(page, b"")
        return CaptureResult(
            SiteEvidence(origin=origin, pages_found=pages_found, pages=pages),
            False,
        )

    monkeypatch.setattr(pipeline, "capture_pages", capture)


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
    assert _count(session, Page, scan) == 1
    # The earlier attempt's finding is gone; this attempt wrote one result per check.
    fingerprints = session.scalars(select(Finding.fingerprint).where(Finding.scan_id == scan.id))
    assert "fp" not in set(fingerprints)
    assert _count(session, Finding, scan) == len(REGISTRY)
    assert finished.status == ScanStatus.DONE
    assert finished.started_at is not None and finished.finished_at is not None
    assert finished.pages_found == 1 and finished.pages_scanned == 1
    assert {"discovery", "capture", "enrich", "checks"} <= finished.stage_timings.keys()
    assert renewals, "the pipeline should renew its lease while working"


def test_screenshot_bytes_are_saved_through_the_media_store(
    session: Session,
    make_scan: Callable[..., Scan],
    monkeypatch: pytest.MonkeyPatch,
    media_dir: Path,
) -> None:
    # A capture that returns real screenshot bytes for its page.
    def capture(origin, urls, *, pages_found, on_page, **_kwargs):
        on_page(PageEvidence(url=next(iter(urls)), title="With screenshot"), JPEG_BYTES)
        return CaptureResult(SiteEvidence(origin=origin, pages_found=pages_found), False)

    monkeypatch.setattr(pipeline, "capture_pages", capture)
    scan = make_scan()

    pipeline.run_scan(session, scan.id, renew_lease=lambda: None)

    page = session.execute(select(Page).where(Page.scan_id == scan.id)).scalar_one()
    # M9 D1: screenshots are JPEGs with a `.jpg` key, and the scan records their size.
    assert page.screenshot_key == f"scans/{scan.id}/pages/1.jpg"
    # The live view's note is computed once, when the page is saved.
    assert page.glance is not None and page.glance["blocked"] is False
    saved = LocalMediaStore(media_dir).path_for(page.screenshot_key)
    assert saved.read_bytes() == JPEG_BYTES
    session.expire_all()
    screenshots = session.get_one(Scan, scan.id).stage_timings["screenshots"]
    assert screenshots == {
        "count": 1,
        "median_kb": round(len(JPEG_BYTES) / 1024, 1),
        "max_kb": round(len(JPEG_BYTES) / 1024, 1),
    }


def test_retry_deletes_the_earlier_attempts_screenshots(
    session: Session, make_scan: Callable[..., Scan], media_dir: Path
) -> None:
    # An earlier attempt saved a screenshot, then crashed before finishing.
    scan = make_scan(status=ScanStatus.RUNNING)
    store = LocalMediaStore(media_dir)
    store.put(f"scans/{scan.id}/pages/7.png", PNG_BYTES, "image/png")
    other_scan_file = f"scans/{uuid.uuid4()}/pages/1.png"
    store.put(other_scan_file, PNG_BYTES, "image/png")

    pipeline.run_scan(session, scan.id, renew_lease=lambda: None)

    assert not store.path_for(f"scans/{scan.id}/pages/7.png").exists()
    assert store.path_for(other_scan_file).exists()


def test_robots_block_finishes_with_a_plain_note(
    session: Session, make_scan: Callable[..., Scan], monkeypatch: pytest.MonkeyPatch
) -> None:
    # robots.txt keeps us off the whole site: no pages, but the user is told why.
    monkeypatch.setattr(
        pipeline,
        "crawl_site",
        lambda origin, **_kwargs: CrawlPlan((), 0, robots_block="disallowed"),
    )
    scan = make_scan()

    pipeline.run_scan(session, scan.id, renew_lease=lambda: None)

    session.expire_all()
    finished = session.get_one(Scan, scan.id)
    assert finished.status == ScanStatus.DONE
    assert finished.pages_scanned == 0
    assert finished.error == pipeline.ROBOTS_NOTES["disallowed"]
    assert "robots.txt" in finished.error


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


def test_findings_and_score_are_saved_with_the_finished_scan(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    # The fake capture returns one bare page: no privacy notice and no privacy contact.
    scan = make_scan(status=ScanStatus.RUNNING)

    pipeline.run_scan(session, scan.id, renew_lease=lambda: None)

    session.expire_all()
    finished = session.get_one(Scan, scan.id)
    rows = session.scalars(select(Finding).where(Finding.scan_id == scan.id)).all()
    failed = {row.check_id for row in rows if row.result == FindingResult.FAIL}
    assert {"C01", "C08"} <= failed
    assert all(len(row.fingerprint) == 32 for row in rows)
    assert finished.score is not None and finished.score < 100
    assert "checks" in finished.stage_timings


def test_scan_with_no_readable_page_gets_no_findings_and_no_score(
    session: Session, make_scan: Callable[..., Scan], monkeypatch: pytest.MonkeyPatch
) -> None:
    # robots.txt blocked everything: nothing was captured, so there is nothing to judge.
    monkeypatch.setattr(pipeline, "crawl_site", lambda origin, **_kwargs: CrawlPlan((), 0))
    scan = make_scan(status=ScanStatus.RUNNING)

    pipeline.run_scan(session, scan.id, renew_lease=lambda: None)

    session.expire_all()
    assert _count(session, Finding, scan) == 0
    assert session.get_one(Scan, scan.id).score is None


def test_a_site_behind_a_bot_wall_gets_no_findings_no_score_and_no_ai(
    session: Session, make_scan: Callable[..., Scan], monkeypatch: pytest.MonkeyPatch
) -> None:
    def walled_capture(origin, urls, *, pages_found, on_page, **_kwargs):
        pages = [
            PageEvidence(
                url=url,
                http_status=403,
                capture_error="The site refused automated visits (HTTP 403).",
                block_reason="refused",
            )
            for url in urls
        ]
        for page in pages:
            on_page(page, b"")
        return CaptureResult(
            SiteEvidence(origin=origin, pages_found=pages_found, pages=pages), False
        )

    def no_ai(*_args, **_kwargs):
        raise AssertionError("a walled-off site must not reach the AI stage")

    monkeypatch.setattr(pipeline, "capture_pages", walled_capture)
    monkeypatch.setattr(pipeline, "enrich", no_ai)
    scan = make_scan(status=ScanStatus.RUNNING)

    pipeline.run_scan(session, scan.id, renew_lease=lambda: None)

    session.expire_all()
    finished = session.get_one(Scan, scan.id)
    assert finished.status == ScanStatus.DONE
    assert finished.score is None
    assert _count(session, Finding, scan) == 0
    assert finished.error is not None and "AdrianBot" in finished.error
    assert finished.checks_not_run == sorted(REGISTRY)


def test_a_retry_forgets_the_previous_attempts_score_and_timings(
    session: Session, make_scan: Callable[..., Scan]
) -> None:
    scan = make_scan(status=ScanStatus.RUNNING)
    scan.score = 42
    scan.stage_timings = {"capture": 9.9}
    scan.checks_not_run = ["C05"]
    session.commit()

    pipeline._start_fresh(session, scan.id, LocalMediaStore(get_settings().media_dir))

    session.expire_all()
    fresh = session.get_one(Scan, scan.id)
    assert fresh.score is None
    assert fresh.stage_timings == {}
    assert fresh.checks_not_run == []


def test_a_crashed_check_means_no_score(
    session: Session, make_scan: Callable[..., Scan], monkeypatch: pytest.MonkeyPatch
) -> None:
    # One check breaking must not leave a better-looking score than the site deserves.
    real_run_all = pipeline.run_all

    def run_all_with_a_crash(site):
        run = real_run_all(site)
        return run.model_copy(update={"crashed_checks": ["C04"]})

    monkeypatch.setattr(pipeline, "run_all", run_all_with_a_crash)
    scan = make_scan(status=ScanStatus.RUNNING)

    pipeline.run_scan(session, scan.id, renew_lease=lambda: None)

    session.expire_all()
    finished = session.get_one(Scan, scan.id)
    assert finished.status == ScanStatus.DONE
    assert finished.score is None
    assert _count(session, Finding, scan) > 0  # the checks that ran are kept


def test_checks_not_run_are_saved_with_the_scan(
    session: Session, make_scan: Callable[..., Scan], monkeypatch: pytest.MonkeyPatch
) -> None:
    real_run_all = pipeline.run_all
    monkeypatch.setattr(
        pipeline,
        "run_all",
        lambda site: real_run_all(site).model_copy(update={"crashed_checks": ["C04"]}),
    )
    crashed = make_scan(status=ScanStatus.RUNNING)
    pipeline.run_scan(session, crashed.id, renew_lease=lambda: None)

    # And a scan with no readable page lists every check as not run.
    monkeypatch.setattr(pipeline, "crawl_site", lambda origin, **_kwargs: CrawlPlan((), 0))
    empty = make_scan(status=ScanStatus.RUNNING)
    pipeline.run_scan(session, empty.id, renew_lease=lambda: None)

    session.expire_all()
    assert session.get_one(Scan, crashed.id).checks_not_run == ["C04"]
    assert session.get_one(Scan, empty.id).checks_not_run == sorted(REGISTRY)


def test_with_ai_the_draft_notice_is_saved_and_ai_used_is_set(
    session: Session, make_scan: Callable[..., Scan], monkeypatch: pytest.MonkeyPatch
) -> None:
    from adrian.ai.enrich import Enrichment
    from adrian.scanner.evidence import EnrichedSiteEvidence

    def fake_enrich(evidence, ai, **_models):
        site = EnrichedSiteEvidence(evidence=evidence)
        return Enrichment(site=site, notice_draft="# Draft notice", ai_used=True)

    monkeypatch.setattr(pipeline, "enrich", fake_enrich)
    scan = make_scan(status=ScanStatus.RUNNING)

    pipeline.run_scan(session, scan.id, renew_lease=lambda: None)

    session.expire_all()
    finished = session.get_one(Scan, scan.id)
    assert finished.ai_used is True
    assert finished.notice_draft == "# Draft notice"
    assert "enrich" in finished.stage_timings


# --- notes for incomplete scans (M7 task 7.3) ---------------------------------------------


def _plan(**fields) -> CrawlPlan:
    return CrawlPlan(urls=fields.pop("urls", ()), pages_found=fields.pop("found", 0), **fields)


def _captured(pages, partial: bool = False) -> CaptureResult:
    return CaptureResult(SiteEvidence(origin="https://shop.example.in", pages=pages), partial)


def test_note_when_the_home_page_refuses_automated_visitors() -> None:
    plan = _plan(error_pages=(("https://shop.example.in/", 403),))
    note = pipeline.scan_note(plan, _captured([]))
    assert note is not None and "HTTP 403" in note and "AdrianBot" in note


def _walled(path: str, reason: str = "refused", status: int | None = 403) -> PageEvidence:
    return PageEvidence(
        url=f"https://shop.example.in{path}",
        http_status=status,
        capture_error="The site refused automated visits.",
        block_reason=reason,
    )


def _ok(path: str) -> PageEvidence:
    return PageEvidence(url=f"https://shop.example.in{path}", http_status=200)


def test_a_walled_home_page_means_no_score() -> None:
    captured = _captured([_walled("/"), _ok("/privacy"), _ok("/contact")])
    note = pipeline.bot_wall(_plan(found=3), captured)
    assert note is not None and "HTTP 403" in note and "AdrianBot" in note


def test_a_bot_check_page_is_named_in_the_note() -> None:
    captured = _captured([_walled("/", "challenge", 200)])
    note = pipeline.bot_wall(_plan(found=1), captured)
    assert note is not None and "checking your browser" in note


def test_walled_pages_beyond_a_readable_home_are_skipped_and_named() -> None:
    """bluetokai: the home page loaded, so we score what we read and name what we skipped."""
    pages = [_ok("/"), _walled("/a"), _walled("/b", "not_found", 404), _ok("/c"), _walled("/d")]
    plan, captured = _plan(found=5), _captured(pages)
    assert pipeline.bot_wall(plan, captured) is None
    note = pipeline.scan_note(plan, captured)
    assert note is not None
    assert "We skipped 3 pages: /a (the site turned us away), /b (page not found)" in note
    assert "covers the other 2" in note


def test_a_walled_legal_page_is_not_mistaken_for_the_home_page() -> None:
    """If the home page redirected off-site it isn't captured; the first page is then a
    legal page, and one challenged legal page must not wall off the whole site."""
    pages = [_walled("/privacy", "challenge", 200), _ok("/contact"), _ok("/about")]
    assert pipeline.bot_wall(_plan(found=3), _captured(pages)) is None


def test_the_note_names_our_ip_so_sites_never_allow_by_name_alone() -> None:
    note = pipeline.bot_wall(_plan(found=1), _captured([_walled("/")]), egress_ip="203.0.113.7")
    assert note is not None and "203.0.113.7" in note and "AdrianBot" in note
    assert "doesn't count against you" in note


def test_shopify_slowing_us_down_gets_its_own_note() -> None:
    plan = _plan(error_pages=(("https://shop.example.in/", 429),), shopify=True)
    note = pipeline.bot_wall(plan, _captured([]))
    assert note == pipeline.SHOPIFY_SLOW_DOWN_NOTE


def test_left_out_sections_are_named() -> None:
    note = pipeline.scan_note(_plan(found=3), _captured([_ok("/")]), "", ("collections",))
    assert note is not None and "/collections/…" in note


def test_one_walled_page_among_many_is_only_skipped() -> None:
    pages = [_ok("/"), _ok("/a"), _ok("/b"), _ok("/c"), _walled("/d")]
    assert pipeline.bot_wall(_plan(found=5), _captured(pages)) is None


def test_broken_pages_are_not_a_bot_wall() -> None:
    pages = [_walled("/", "server_error", 502), _walled("/a", "not_found", 404)]
    assert pipeline.bot_wall(_plan(found=2), _captured(pages)) is None


def test_note_when_the_site_asked_us_to_slow_down() -> None:
    captured = CaptureResult(
        SiteEvidence(origin="https://shop.example.in", pages=[_ok("/"), _ok("/a")]),
        False,
        rate_limited=True,
    )
    note = pipeline.scan_note(_plan(found=9), captured)
    assert note is not None and "after 2 pages we stopped" in note


def test_note_when_nothing_loaded() -> None:
    note = pipeline.scan_note(_plan(), _captured([]))
    assert note is not None and note.startswith("We couldn't load any page")


def test_note_when_every_page_broke() -> None:
    broken = PageEvidence(url="https://shop.example.in/", capture_error="froze")
    note = pipeline.scan_note(_plan(found=1), _captured([broken]))
    assert note is not None and note.startswith("Every page we opened froze")


def test_note_when_the_time_limit_cut_the_scan_short() -> None:
    ok = PageEvidence(url="https://shop.example.in/")
    note = pipeline.scan_note(_plan(found=12), _captured([ok], partial=True))
    assert note == (
        "We hit the time limit before checking every page: this report covers 1 of the 12 "
        "pages we found."
    )


def test_time_limit_note_counts_only_pages_that_loaded() -> None:
    ok = PageEvidence(url="https://shop.example.in/")
    broken = PageEvidence(url="https://shop.example.in/faq", capture_error="froze")
    note = pipeline.scan_note(_plan(found=12), _captured([ok, broken], partial=True))
    assert note is not None and "covers 1 of the 12" in note


def test_note_when_one_page_was_slow_but_time_was_left() -> None:
    ok = PageEvidence(url="https://shop.example.in/")
    plan = _plan(found=3, slow_pages=("https://shop.example.in/blog",))
    note = pipeline.scan_note(plan, _captured([ok]))
    assert note == (
        "We skipped 1 page: /blog (too slow). This report covers the other 1. "
        "A later scan may reach them."
    )


def test_note_counts_slow_and_broken_pages_together() -> None:
    ok = PageEvidence(url="https://shop.example.in/")
    broken = PageEvidence(url="https://shop.example.in/faq", capture_error="froze")
    plan = _plan(found=4, slow_pages=("https://shop.example.in/blog",))
    note = pipeline.scan_note(plan, _captured([ok, broken]))
    assert note is not None
    assert note.startswith("We skipped 2 pages: /faq (too slow or broken), /blog (too slow).")


def test_no_note_for_a_complete_scan() -> None:
    ok = PageEvidence(url="https://shop.example.in/")
    assert pipeline.scan_note(_plan(found=1), _captured([ok])) is None


def test_no_check_ever_cites_a_walled_page() -> None:
    """The original bug: 16 bot-check pages on bluetokai each got a C01 tip. Run every check
    on a site with walled pages and make sure no finding points at one of them."""
    from adrian.checks import run_all
    from adrian.scanner.evidence import EnrichedSiteEvidence

    walled = [_walled("/a"), _walled("/b", "challenge", 200), _walled("/c", "rate_limited", 429)]
    home = PageEvidence(
        url="https://shop.example.in/",
        http_status=200,
        visible_text="Welcome to the shop.",
        footer_links=["https://shop.example.in/privacy"],
    )
    site = EnrichedSiteEvidence(
        evidence=SiteEvidence(origin="https://shop.example.in", pages=[home, *walled])
    )
    cited = {finding.page_url for finding in run_all(site).findings}
    assert cited.isdisjoint({page.url for page in walled})


def test_without_our_ip_the_note_gives_no_rule_on_the_name_alone() -> None:
    note = pipeline.bot_wall(_plan(found=1), _captured([_walled("/")]))
    assert note is not None and "write to us for our server's IP address" in note


def test_stopping_after_two_walls_is_said_in_the_note() -> None:
    captured = CaptureResult(
        SiteEvidence(origin="https://shop.example.in", pages=[_ok("/"), _walled("/a")]),
        False,
        stopped_by_walls=True,
    )
    note = pipeline.scan_note(_plan(found=9), captured)
    assert note is not None and "Two pages in a row turned us away" in note


def test_shopify_is_judged_by_the_request_host_not_a_substring() -> None:
    fake = _ok("/").model_copy(
        update={
            "requests": [
                RequestRecord(
                    url="https://evil.example/cdn.shopify.com.js",
                    method="GET",
                    resource_type="script",
                )
            ]
        }
    )
    assert not pipeline._loads_from_shopify([fake])
    real = _ok("/").model_copy(
        update={
            "requests": [
                RequestRecord(
                    url="https://cdn.shopify.com/s/files/app.js",
                    method="GET",
                    resource_type="script",
                )
            ]
        }
    )
    assert pipeline._loads_from_shopify([real])


def test_after_discovery_is_told_to_stop_no_page_is_visited(
    session: Session, make_scan: Callable[..., Scan], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A second "slow down" during discovery means the site wants us gone (rule 9)."""
    visited: list[tuple[str, ...]] = []

    def stopped_crawl(origin, **_kwargs):
        return CrawlPlan(urls=(origin,), pages_found=1, rate_limited=True, slowed_down=True)

    def recording_capture(origin, urls, *, pages_found, **_kwargs):
        visited.append(tuple(urls))
        return CaptureResult(SiteEvidence(origin=origin, pages_found=pages_found), False)

    monkeypatch.setattr(pipeline, "crawl_site", stopped_crawl)
    monkeypatch.setattr(pipeline, "capture_pages", recording_capture)
    scan = make_scan(status=ScanStatus.RUNNING)

    pipeline.run_scan(session, scan.id, renew_lease=lambda: None)

    assert visited == [()]
    session.expire_all()
    assert session.get_one(Scan, scan.id).score is None


def test_a_rate_limited_report_still_names_the_skipped_pages() -> None:
    captured = CaptureResult(
        SiteEvidence(
            origin="https://shop.example.in",
            pages=[_ok("/"), _walled("/contact", "rate_limited", 429)],
        ),
        False,
        rate_limited=True,
    )
    note = pipeline.scan_note(_plan(found=5), captured)
    assert note is not None and "we stopped" in note and "/contact (the site asked us" in note


def test_pages_refused_during_discovery_are_named() -> None:
    plan = _plan(found=3, error_pages=(("https://shop.example.in/privacy", 403),))
    note = pipeline.scan_note(plan, _captured([_ok("/")]))
    assert note is not None and "/privacy (the site turned us away)" in note


def test_shopify_challenge_that_stopped_capture_gets_the_shopify_note() -> None:
    captured = CaptureResult(
        SiteEvidence(origin="https://shop.example.in", pages=[_walled("/", "challenge", 429)]),
        False,
        rate_limited=True,
    )
    assert pipeline.bot_wall(_plan(found=1, shopify=True), captured) == (
        pipeline.SHOPIFY_SLOW_DOWN_NOTE
    )


def test_pages_found_in_rendered_links_are_captured_and_counted(
    session: Session, make_scan: Callable[..., Scan], monkeypatch: pytest.MonkeyPatch
) -> None:
    """M9 B1: the home page's JavaScript footer links to the privacy notice. The pipeline
    hands capture a queue that grows with those links, and the scan counts the new page."""

    def capture(origin, urls, *, pages_found, on_page, on_links, **_kwargs):
        pages = []
        for url in urls:
            pages.append(PageEvidence(url=url, title="Page"))
            on_page(pages[-1], b"")
            on_links([(origin + "/privacy-policy", "Privacy policy")])
        return CaptureResult(
            SiteEvidence(origin=origin, pages_found=pages_found, pages=pages), False
        )

    class AcceptEveryLink:
        # Stands in for LinkChecker (tested in test_crawler.py): every link is a page.
        def __init__(self, *_args, **_kwargs) -> None: ...
        def __enter__(self):
            return self

        def __exit__(self, *_exc) -> None: ...
        def __call__(self, url: str) -> str:
            return url

    monkeypatch.setattr(pipeline, "capture_pages", capture)
    monkeypatch.setattr(pipeline, "LinkChecker", AcceptEveryLink)
    scan = make_scan()

    pipeline.run_scan(session, scan.id, renew_lease=lambda: None)

    urls = session.scalars(select(Page.url).where(Page.scan_id == scan.id).order_by(Page.id)).all()
    assert [url.rsplit("/", 1)[-1] for url in urls] == ["", "privacy-policy"]
    finished = session.get_one(Scan, scan.id)
    session.refresh(finished)
    assert finished.pages_found == 2 and finished.pages_scanned == 2
