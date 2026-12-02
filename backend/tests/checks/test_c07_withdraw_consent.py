"""C07: the site explains how to withdraw consent (checks/c07_withdraw_consent.py)."""

from adrian.checks.c07_withdraw_consent import WithdrawConsent

from .evidence_builders import page, results, site

check = WithdrawConsent()


def test_withdrawal_wording_passes() -> None:
    text = "You can withdraw consent from your account settings at any time."
    assert results(check.run(site(page("/privacy", text=text)))) == [("pass", "/privacy")]


def test_no_withdrawal_wording_needs_review_on_the_notice() -> None:
    findings = check.run(site(page("/"), page("/privacy", text="We value your privacy.")))
    assert results(findings) == [("needs_review", "/privacy")]
