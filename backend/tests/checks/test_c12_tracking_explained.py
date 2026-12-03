"""C12: the notice explains tracking (checks/c12_tracking_explained.py, ADR-0020 L7)."""

from adrian.checks.c12_tracking_explained import TrackingExplained
from adrian.scanner.evidence import RequestRecord

from .evidence_builders import ORIGIN, page, results, site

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


def test_a_blog_post_linked_next_to_the_notice_is_not_read_as_the_notice() -> None:
    footer = [f"{ORIGIN}/privacy", f"{ORIGIN}/blog/privacy-tips"]
    home = page("/", requests=[PIXEL], footer=footer)
    notice = page("/privacy", text="We value your privacy.", footer=footer)
    blog = page("/blog/privacy-tips", text="Tips: clear your cookies often.", footer=footer)
    findings = check.run(site(home, notice, blog))
    assert results(findings) == [("needs_review", "/privacy")]


def test_ai_verdict_on_tracking_is_preferred() -> None:
    from adrian.scanner.evidence import NoticeAnnotation

    text = "We use advertising cookies."  # keywords would pass
    graded = site(page("/", requests=[PIXEL]), page("/privacy", text=text)).model_copy(
        update={"notice_annotation": NoticeAnnotation(explains_tracking=False, reasoning="Vague.")}
    )
    findings = check.run(graded)
    assert results(findings) == [("needs_review", "/privacy")]
    assert "doesn't clearly explain" in findings[0].evidence["reasoning"]


def test_an_ai_rejection_says_the_explanation_is_unclear_not_absent() -> None:
    from adrian.scanner.evidence import NoticeAnnotation

    graded = site(page("/", requests=[PIXEL]), page("/privacy", text="We use cookies.")).model_copy(
        update={"notice_annotation": NoticeAnnotation(explains_tracking=False)}
    )
    [finding] = check.run(graded)
    assert "doesn't clearly explain" in finding.summary
