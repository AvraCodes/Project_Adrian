"""C03: forms collecting personal data link to the notice (checks/c03_notice_at_collection.py)."""

from adrian.checks.c03_notice_at_collection import NoticeAtCollection

from .evidence_builders import PRIVACY, field, form, page, results, site

check = NoticeAtCollection()


def test_newsletter_form_without_notice_fails() -> None:
    newsletter = form(field("email", "email"), action="https://shop.example.in/newsletter")
    findings = check.run(site(page("/", forms=[newsletter])))

    assert results(findings) == [("fail", "/")]
    assert findings[0].severity.value == "critical"
    assert findings[0].evidence["personal_fields"] == ["email"]


def test_form_with_a_consent_box_and_no_notice_fails() -> None:
    signup = form(
        field("email", "email"),
        field("offers", "checkbox", label="Send me offers"),
        action="https://shop.example.in/account",
    )
    assert results(check.run(site(page("/signup", forms=[signup])))) == [("fail", "/signup")]


def test_enquiry_form_without_notice_needs_review() -> None:
    # No consent is asked, so a "legitimate use" exception may apply (ADR-0020, L1).
    enquiry = form(field("name"), field("phone", "tel"), action="https://shop.example.in/ask")
    findings = check.run(site(page("/contact", forms=[enquiry])))

    assert results(findings) == [("needs_review", "/contact")]
    assert findings[0].severity.value == "high"
    assert "needs a human to confirm" in findings[0].summary


def test_form_with_notice_link_passes() -> None:
    newsletter = form(field("email", "email"), links=[PRIVACY])
    assert results(check.run(site(page("/", forms=[newsletter])))) == [("pass", None)]


def test_form_without_personal_data_is_ignored() -> None:
    search = form(field("q", "search"))
    assert results(check.run(site(page("/", forms=[search])))) == [("pass", None)]


def test_fingerprint_identity_names_the_fields_not_their_order() -> None:
    one = check.run(site(page("/", forms=[form(field("phone", "tel"), field("name"))])))
    two = check.run(site(page("/", forms=[form(field("name"), field("phone", "tel"))])))
    assert one[0].identity == two[0].identity


def test_notice_wording_next_to_the_form_counts() -> None:
    newsletter = form(field("email", "email"), action="https://shop.example.in/newsletter")
    newsletter = newsletter.model_copy(
        update={
            "context_text": "We use your email only for the newsletter. See our privacy notice."
        }
    )
    assert results(check.run(site(page("/", forms=[newsletter])))) == [("pass", None)]


def test_notice_link_next_to_the_form_counts() -> None:
    newsletter = form(field("email", "email"), action="https://shop.example.in/newsletter")
    newsletter = newsletter.model_copy(update={"context_links": [PRIVACY]})
    assert results(check.run(site(page("/", forms=[newsletter])))) == [("pass", None)]
