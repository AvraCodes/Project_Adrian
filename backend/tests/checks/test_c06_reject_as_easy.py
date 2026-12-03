"""C06: a consent banner offers reject next to accept (checks/c06_reject_as_easy.py)."""

from adrian.checks.c06_reject_as_easy import RejectAsEasy
from adrian.scanner.evidence import BannerEvidence

from .evidence_builders import page, results, site

check = RejectAsEasy()
ACCEPT_ONLY = BannerEvidence(detected=True, accept_buttons=["Accept all"])
BOTH = BannerEvidence(detected=True, accept_buttons=["Accept"], reject_buttons=["Reject all"])


def test_banner_without_reject_needs_review_once_for_the_site() -> None:
    findings = check.run(site(page("/", banner=ACCEPT_ONLY), page("/a", banner=ACCEPT_ONLY)))

    assert results(findings) == [("needs_review", None)]
    assert "needs a human to confirm" in findings[0].summary
    assert findings[0].evidence["reasoning"]


def test_banner_with_reject_passes() -> None:
    assert results(check.run(site(page("/", banner=BOTH)))) == [("pass", None)]


def test_no_banner_passes() -> None:
    assert results(check.run(site(page("/")))) == [("pass", None)]
