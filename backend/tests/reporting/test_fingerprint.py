"""Fingerprints stay stable across scans and differ between problems (reporting/fingerprint.py)."""

from adrian.checks.base import Finding, Result, Severity
from adrian.reporting.fingerprint import fingerprint


def make(**changes) -> Finding:
    base = {
        "check_id": "C05",
        "result": Result.NEEDS_REVIEW,
        "severity": Severity.HIGH,
        "title": "Trackers load before consent",
        "summary": "Meta loaded before consent.",
        "fix": "Hold it until consent.",
        "page_url": "https://www.shop.example.in/",
        "identity": ("Meta",),
    }
    return Finding(**(base | changes))


def test_same_problem_same_fingerprint_even_if_wording_or_host_changes() -> None:
    first = make()
    later = make(summary="Different words.", page_url="https://shop.example.in/", evidence={"x": 1})
    assert fingerprint(first) == fingerprint(later)


def test_different_problems_differ() -> None:
    assert fingerprint(make()) != fingerprint(make(identity=("Google Ads",)))
    assert fingerprint(make()) != fingerprint(make(page_url="https://shop.example.in/other"))
    assert fingerprint(make()) != fingerprint(make(check_id="C12"))


def test_parts_cannot_run_together() -> None:
    assert fingerprint(make(identity=("a", "bc"))) != fingerprint(make(identity=("ab", "c")))


def test_a_grouped_form_finding_ignores_which_page_came_first() -> None:
    """Plan E1: a form repeated on many pages is one finding; its first page may change
    from scan to scan, so the fingerprint comes from the check and identity alone."""
    first = make(page_url="https://shop.example.in/a", evidence={"pages": ["/a", "/b"]})
    later = make(page_url="https://shop.example.in/b", evidence={"pages": ["/b"]})
    assert fingerprint(first) == fingerprint(later)
