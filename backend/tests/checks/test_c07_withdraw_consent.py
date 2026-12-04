"""C07: the site explains how to withdraw consent (checks/c07_withdraw_consent.py)."""

from adrian.checks.c07_withdraw_consent import WithdrawConsent
from adrian.scanner.evidence import BannerEvidence

from .evidence_builders import ORIGIN, field, form, page, results, site

check = WithdrawConsent()
NEWSLETTER = form(field("email", "email"), action=f"{ORIGIN}/newsletter")


def test_withdrawal_wording_passes() -> None:
    text = "You can withdraw consent from your account settings at any time."
    findings = check.run(site(page("/", forms=[NEWSLETTER]), page("/privacy", text=text)))
    assert results(findings) == [("pass", "/privacy")]


def test_no_withdrawal_wording_needs_review_on_the_notice() -> None:
    findings = check.run(
        site(page("/", forms=[NEWSLETTER]), page("/privacy", text="We value your privacy."))
    )
    assert results(findings) == [("needs_review", "/privacy")]


def test_negated_wording_is_not_instructions() -> None:
    text = "Once given, you cannot withdraw consent."
    findings = check.run(site(page("/", forms=[NEWSLETTER]), page("/privacy", text=text)))
    assert results(findings) == [("needs_review", "/privacy")]


def test_consent_banner_also_makes_the_check_apply() -> None:
    banner = BannerEvidence(detected=True, accept_buttons=["Accept"])
    findings = check.run(site(page("/", banner=banner), page("/privacy", text="Hello.")))
    assert results(findings) == [("needs_review", "/privacy")]


def test_site_that_never_asks_for_consent_passes() -> None:
    assert results(check.run(site(page("/"), page("/privacy", text="Hello.")))) == [("pass", None)]


def test_two_word_negation_is_not_instructions() -> None:
    text = "It is not possible to opt out once you sign up."
    findings = check.run(site(page("/", forms=[NEWSLETTER]), page("/privacy", text=text)))
    assert results(findings) == [("needs_review", "/privacy")]


def test_saying_you_can_withdraw_without_saying_how_is_not_enough() -> None:
    text = "You can withdraw consent."
    findings = check.run(site(page("/", forms=[NEWSLETTER]), page("/privacy", text=text)))
    assert results(findings) == [("needs_review", "/privacy")]


def test_withdrawal_by_email_passes() -> None:
    text = "To withdraw consent, email privacy@shop.example.in."
    findings = check.run(site(page("/", forms=[NEWSLETTER]), page("/privacy", text=text)))
    assert results(findings) == [("pass", "/privacy")]


def test_ai_verdict_is_preferred_and_never_a_fail() -> None:
    from adrian.scanner.evidence import NoticeAnnotation

    text = "You can withdraw consent by emailing privacy@shop.example.in."  # keywords would pass
    graded = site(page("/", forms=[NEWSLETTER]), page("/privacy", text=text)).model_copy(
        update={
            "notice_annotation": NoticeAnnotation(
                explains_withdrawal=False, reasoning="The email bounces.", quotes=["x"]
            )
        }
    )
    findings = check.run(graded)
    assert results(findings) == [("needs_review", "/privacy")]
    # Its own short point (the AI's whole reading lives on C02, not repeated here).
    assert "doesn't explain how to withdraw" in findings[0].evidence["reasoning"]


def test_a_route_on_another_page_outweighs_a_negative_ai_verdict_on_the_notice() -> None:
    from adrian.scanner.evidence import NoticeAnnotation

    settings_page = page("/settings", text="To withdraw consent, email privacy@shop.example.in.")
    graded = site(
        page("/", forms=[NEWSLETTER]), page("/privacy", text="We value privacy."), settings_page
    ).model_copy(update={"notice_annotation": NoticeAnnotation(explains_withdrawal=False)})
    assert results(check.run(graded)) == [("pass", "/settings")]
