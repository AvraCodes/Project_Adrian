"""C05: trackers that load before consent (checks/c05_trackers_before_consent.py)."""

from adrian.checks.c05_trackers_before_consent import TrackersBeforeConsent
from adrian.scanner.evidence import RequestRecord

from .evidence_builders import page, results, site

check = TrackersBeforeConsent()


def request(url: str) -> RequestRecord:
    return RequestRecord(url=url, method="GET", resource_type="script")


def test_meta_pixel_needs_review_once_with_high_severity() -> None:
    pixel = request("https://connect.facebook.net/en_US/fbevents.js")
    findings = check.run(site(page("/", requests=[pixel]), page("/a", requests=[pixel])))

    assert results(findings) == [("needs_review", "/")]
    assert findings[0].severity.value == "high"
    assert findings[0].identity == ("Meta",)


def test_analytics_tracker_is_medium() -> None:
    ga = request("https://www.google-analytics.com/g/collect?v=2")
    findings = check.run(site(page("/", requests=[ga])))
    assert [f.severity.value for f in findings] == ["medium"]


def test_first_party_requests_pass() -> None:
    own = request("https://shop.example.in/app.js")
    assert results(check.run(site(page("/", requests=[own])))) == [("pass", None)]
