"""The live scan view's per-page note counts what we saw, and nothing more (reporting/glance.py)."""

from adrian.reporting.glance import page_glance
from adrian.scanner.evidence import (
    BannerEvidence,
    CookieRecord,
    FieldEvidence,
    FormEvidence,
    PageEvidence,
    RequestRecord,
)

PAGE_URL = "https://shop.example.in/contact"


def request(url: str) -> RequestRecord:
    return RequestRecord(url=url, method="GET", resource_type="script")


def test_counts_only_forms_that_ask_for_something() -> None:
    contact = FormEvidence(
        action="/send",
        method="post",
        fields=[
            FieldEvidence(tag="input", input_type="text", name="name"),
            FieldEvidence(tag="input", input_type="email", name="email"),
            FieldEvidence(tag="textarea", name="message"),
            FieldEvidence(tag="input", input_type="checkbox", name="newsletter"),
            FieldEvidence(tag="input", input_type="hidden", name="csrf"),
            FieldEvidence(tag="input", input_type="submit"),
        ],
    )
    # A form with only a button and a hidden token asks the visitor nothing.
    button_only = FormEvidence(
        action="/cart",
        method="post",
        fields=[
            FieldEvidence(tag="input", input_type="hidden", name="id"),
            FieldEvidence(tag="input", input_type="submit"),
        ],
    )
    glance = page_glance(PageEvidence(url=PAGE_URL, forms=[contact, button_only]))

    assert glance["forms"] == 1
    assert glance["fields"] == 4


def test_tracker_names_are_distinct_and_capped_at_five() -> None:
    urls = [
        "https://connect.facebook.net/en_US/fbevents.js",
        "https://www.facebook.com/tr?id=1",  # Meta again
        "https://www.google-analytics.com/g/collect",
        "https://www.googletagmanager.com/gtm.js",
        "https://googleads.g.doubleclick.net/pagead",
        "https://static.hotjar.com/c/hotjar.js",
        "https://www.clarity.ms/tag/abc",
        "https://cdn.shop.example.in/app.js",  # the site's own script, not a tracker
    ]
    glance = page_glance(PageEvidence(url=PAGE_URL, requests=[request(url) for url in urls]))

    assert glance["trackers"] == [
        "Meta",
        "Google Analytics",
        "Google Tag Manager",
        "Google Ads",
        "Hotjar",
    ]


def test_cookies_banner_and_notice_link() -> None:
    page = PageEvidence(
        url=PAGE_URL,
        cookies=[CookieRecord(name="_ga", domain=".shop.example.in")],
        banner=BannerEvidence(detected=True),
        footer_links=["https://shop.example.in/about", "https://shop.example.in/privacy-policy"],
    )
    glance = page_glance(page)

    assert glance["cookies"] == 1
    assert glance["cookie_banner"] is True
    assert glance["notice_link"] is True
    assert glance["blocked"] is False


def test_no_notice_link_when_none_looks_like_one() -> None:
    page = PageEvidence(url=PAGE_URL, header_links=["https://shop.example.in/shop"])
    assert page_glance(page)["notice_link"] is False


def test_a_blocked_page_says_only_that_it_was_blocked() -> None:
    page = PageEvidence(
        url=PAGE_URL,
        capture_error="bot wall",
        block_reason="challenge",
        requests=[request("https://connect.facebook.net/en_US/fbevents.js")],
        footer_links=["https://shop.example.in/privacy"],
    )
    assert page_glance(page) == {
        "forms": 0,
        "fields": 0,
        "trackers": [],
        "cookies": 0,
        "cookie_banner": False,
        "notice_link": False,
        "blocked": True,
    }
