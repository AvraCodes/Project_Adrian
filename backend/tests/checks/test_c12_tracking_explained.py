"""C12: the notice explains tracking (checks/c12_tracking_explained.py, ADR-0020 L7)."""

from adrian.checks.c12_tracking_explained import TrackingExplained
from adrian.scanner.evidence import RequestRecord

from .evidence_builders import page, results, site

check = TrackingExplained()
PIXEL = RequestRecord(
    url="https://connect.facebook.net/en_US/fbevents.js", method="GET", resource_type="script"
)


def test_trackers_with_silent_notice_need_review_at_low_severity() -> None:
    findings = check.run(
        site(page("/", requests=[PIXEL]), page("/privacy", text="We value your privacy."))
    )
    assert results(findings) == [("needs_review", "/privacy")]
    assert findings[0].severity.value == "low"


def test_notice_describing_tracking_passes_without_naming_companies() -> None:
    text = "We use advertising cookies to measure how our ads perform."
    findings = check.run(site(page("/", requests=[PIXEL]), page("/privacy", text=text)))
    assert results(findings) == [("pass", "/privacy")]


def test_no_trackers_passes() -> None:
    assert results(check.run(site(page("/"), page("/privacy")))) == [("pass", None)]


def test_security_measures_wording_is_not_a_tracking_explanation() -> None:
    text = "We use appropriate security measures to protect your information."
    findings = check.run(site(page("/", requests=[PIXEL]), page("/privacy", text=text)))
    assert results(findings) == [("needs_review", "/privacy")]
