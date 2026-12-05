"""
Bot-wall and broken-page detection (scanner/blocking.py, M9 plan A1).

Big picture: a page that is not really the site (an error status, a bot check, Chromium's
own error page, an empty shell) must be recognised, and a real page that merely talks
about "access denied" must not be.
"""

from datetime import UTC, datetime

import pytest

from adrian.scanner import blocking
from adrian.scanner.blocking import (
    SlowDownTracker,
    classify_page,
    classify_unreadable_page,
    parse_retry_after,
)

REAL_TEXT = "Welcome to our shop. " * 20
URL = "https://shop.example.in/"


@pytest.mark.parametrize(
    ("status", "final_url", "title", "text", "links", "reason"),
    [
        (403, URL, "Forbidden", "Forbidden", 0, "refused"),
        (401, URL, "Login", REAL_TEXT, 5, "refused"),
        (429, URL, "", "Too many requests", 0, "rate_limited"),
        (502, URL, "Bad gateway", "Bad gateway", 0, "server_error"),
        (404, URL, "Not found", REAL_TEXT, 9, "not_found"),
        (410, URL, "Gone", REAL_TEXT, 9, "not_found"),
        # 408 and 451 don't say the page doesn't exist.
        (408, URL, "Timeout", REAL_TEXT, 9, "client_error"),
        (451, URL, "Unavailable", REAL_TEXT, 9, "client_error"),
        (None, "chrome-error://chromewebdata/", "", "This site can't be reached", 0, "load_failed"),
        (200, URL, "Just a moment...", "Checking your browser", 0, "challenge"),
        # Cloudflare's older check page arrives as 503: still a bot check, not "broken".
        (503, URL, "Just a moment...", "Enable JavaScript and cookies to continue", 0, "challenge"),
        (
            403,
            URL,
            "Access Denied",
            "You don't have permission to access / on this server.",
            0,
            "challenge",
        ),
        (
            200,
            URL,
            "Attention Required! | Cloudflare",
            "Sorry, you have been blocked",
            1,
            "challenge",
        ),
        (202, URL, "", "", 0, "challenge"),
        (
            403,
            URL,
            "Access Denied",
            "Access Denied. Reference #18.6f2f1302.1733300000",
            0,
            "challenge",
        ),
        (200, URL, "Pardon Our Interruption", "Please verify you are human", 0, "challenge"),
        (
            200,
            URL,
            "Request unsuccessful. Incapsula incident ID: 123",
            "Incapsula incident ID",
            0,
            "challenge",
        ),
        (200, URL, "", "", 0, "empty"),
    ],
)
def test_pages_that_are_not_the_site_are_named(status, final_url, title, text, links, reason):
    block = classify_page(status, final_url, title, text, links)
    assert block is not None and block.reason == reason
    assert block.message  # always a plain sentence for the report


def test_a_real_page_is_not_flagged() -> None:
    assert classify_page(200, URL, "Shop", REAL_TEXT, 12) is None
    assert classify_page(None, URL, "Slow shop", REAL_TEXT, 12) is None  # load timed out


def test_an_article_about_access_denied_is_not_a_bot_check() -> None:
    article = "Access denied: how to verify you are human on our app. " + REAL_TEXT * 5
    assert classify_page(200, URL, "Access Denied", article, 30) is None


def test_a_short_page_with_links_is_not_empty() -> None:
    assert classify_page(200, URL, "Home", "Shop", 3) is None


def test_an_unreadable_page_is_judged_by_status_and_address_only() -> None:
    assert classify_unreadable_page(403, URL).reason == "refused"
    assert classify_unreadable_page(None, "chrome-error://x").reason == "load_failed"
    assert classify_unreadable_page(200, URL) is None


@pytest.mark.parametrize(
    ("header", "seconds"), [("5", 5.0), (" 0 ", 0.0), (None, None), ("Wed, 21 Oct", None)]
)
def test_retry_after_in_seconds_and_junk(header, seconds) -> None:
    assert parse_retry_after(header) == seconds


def test_retry_after_as_a_date_is_the_seconds_left() -> None:
    now = datetime(2026, 10, 21, 7, 27, 42, tzinfo=UTC)
    assert parse_retry_after("Wed, 21 Oct 2026 07:28:00 GMT", now=now) == 18.0
    # A date already past means "now", never a negative wait.
    assert parse_retry_after("Wed, 21 Oct 2026 07:00:00 GMT", now=now) == 0.0


def test_a_long_article_titled_just_a_moment_is_real() -> None:
    assert classify_page(200, URL, "Just a moment...", REAL_TEXT * 10, 40) is None


def test_slow_down_tracker_retries_then_skips_a_section_then_stops() -> None:
    tracker = SlowDownTracker()
    assert tracker.on_rate_limited(f"{URL}collections/bags", important=False) == "retry"
    assert tracker.on_rate_limited(f"{URL}collections/shoes", important=False) == "skip_section"
    assert tracker.is_skipped(f"{URL}collections/wallets")
    assert not tracker.is_skipped(f"{URL}pages/privacy")
    # A second section refusing us means the site wants us gone.
    assert tracker.on_rate_limited(f"{URL}products/x", important=False) == "stop"


def test_slow_down_on_an_important_page_stops_at_once() -> None:
    tracker = SlowDownTracker()
    tracker.on_rate_limited(URL, important=True)
    assert tracker.on_rate_limited(f"{URL}privacy", important=True) == "stop"


def test_retry_after_waits_are_capped(monkeypatch: pytest.MonkeyPatch) -> None:
    """A site asking for an hour gets at most RETRY_AFTER_MAX_SECONDS, never past the deadline."""
    from adrian.scanner import page_capture

    slept: list[float] = []
    monkeypatch.setattr(page_capture.time, "sleep", slept.append)
    page_capture._wait_before_retry(parse_retry_after("3600"), deadline=None)
    page_capture._wait_before_retry(None, deadline=page_capture.time.monotonic() + 2)
    assert slept[0] == blocking.RETRY_AFTER_MAX_SECONDS
    assert 0 <= slept[1] <= 2


def test_a_retry_never_waits_less_than_our_own_pace(monkeypatch: pytest.MonkeyPatch) -> None:
    """robots.txt asked for 5 s between visits; "Retry-After: 0" must not undercut it."""
    from adrian.scanner import crawler, page_capture

    slept: list[float] = []
    monkeypatch.setattr(page_capture.time, "sleep", slept.append)
    monkeypatch.setattr(crawler.time, "sleep", slept.append)
    page_capture._wait_before_retry(0.0, deadline=None, floor_s=5.0)
    crawler._wait_before_retry("0", deadline=None, floor_s=5.0)
    assert slept == [5.0, 5.0]
