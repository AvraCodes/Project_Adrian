"""C08: a privacy or grievance contact is published (checks/c08_privacy_contact.py)."""

import pytest

from adrian.checks.c08_privacy_contact import PrivacyContact

from .evidence_builders import ORIGIN, field, form, page, results, site

check = PrivacyContact()


@pytest.mark.parametrize(
    "text",
    [
        "For privacy and grievance questions, email privacy@shop.example.in.",
        "Grievance officer: Asha Rao, +91 98765 43210",
        "Write to dpo@shop.example.in about your personal data.",
    ],
)
def test_contact_near_privacy_words_passes(text: str) -> None:
    findings = check.run(site(page("/contact", text=text)))
    assert results(findings) == [("pass", "/contact")]


def test_no_contact_fails_site_wide() -> None:
    findings = check.run(site(page("/contact", text="Send us a message using the form below.")))
    assert results(findings) == [("fail", None)]


def test_unrelated_email_far_from_privacy_words_does_not_count() -> None:
    text = "Sales: sales@shop.example.in. " + "x" * 400 + " Read our privacy notice."
    assert results(check.run(site(page("/", text=text)))) == [("fail", None)]


def test_privacy_request_form_counts_as_a_contact() -> None:
    request_form = form(field("email", "email"), action=f"{ORIGIN}/privacy-request")
    findings = check.run(site(page("/contact", forms=[request_form], text="Write to us.")))
    assert results(findings) == [("pass", "/contact")]


def test_general_contact_form_is_not_a_privacy_contact() -> None:
    contact_form = form(field("email", "email"), action=f"{ORIGIN}/contact")
    assert results(check.run(site(page("/contact", forms=[contact_form])))) == [("fail", None)]


def test_form_labelled_as_a_privacy_enquiry_counts() -> None:
    enquiry = form(field("email", "email"), action=f"{ORIGIN}/submit").model_copy(
        update={"context_text": "Privacy or grievance enquiry. Tell us what you need."}
    )
    assert results(check.run(site(page("/contact", forms=[enquiry])))) == [("pass", "/contact")]
