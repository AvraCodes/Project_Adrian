"""
Bot-wall and broken-page detection (scanner/blocking.py, M9 plan A1).

Big picture: a page that is not really the site (an error status, a bot check, Chromium's
own error page, an empty shell) must be recognised, and a real page that merely talks
about "access denied" must not be.
"""

import pytest

from adrian.scanner.blocking import classify_page, classify_unreadable_page, parse_retry_after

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
        (202, URL, "", "", 0, "empty"),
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
def test_retry_after_is_read_in_seconds_only(header, seconds) -> None:
    assert parse_retry_after(header) == seconds
