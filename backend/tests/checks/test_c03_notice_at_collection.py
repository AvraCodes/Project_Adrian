"""C03: forms collecting personal data link to the notice (checks/c03_notice_at_collection.py)."""

from adrian.checks.c03_notice_at_collection import NoticeAtCollection
from adrian.reporting.fingerprint import fingerprint

from .evidence_builders import ORIGIN, PRIVACY, field, form, page, results, site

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


# QA B8 / plan E1: one finding per repeated form, not one per page.


def test_the_same_footer_form_on_ten_pages_is_one_finding_listing_them() -> None:
    """A footer newsletter with no action of its own posts back to each page it sits on.

    Before E1 that gave one finding per page (10 rows); now the form's signature ignores
    the page-URL action, so it is one finding that lists the 10 pages.
    """
    pages = [
        page(f"/p{n}", forms=[form(field("email", "email"), action=f"{ORIGIN}/p{n}")])
        for n in range(10)
    ]
    findings = check.run(site(*pages))

    assert results(findings) == [("needs_review", "/p0")]
    assert findings[0].evidence["pages"] == [f"{ORIGIN}/p{n}" for n in range(10)]
    assert findings[0].evidence["more_pages"] == 0
    assert findings[0].summary.startswith("The same form on 10 pages")


def test_a_form_on_more_than_ten_pages_lists_ten_and_counts_the_rest() -> None:
    newsletter = form(field("email", "email"), action=f"{ORIGIN}/newsletter")
    findings = check.run(site(*[page(f"/p{n}", forms=[newsletter]) for n in range(13)]))

    assert len(findings) == 1
    assert len(findings[0].evidence["pages"]) == 10
    assert findings[0].evidence["more_pages"] == 3


def test_a_form_shown_twice_on_one_page_lists_the_page_once() -> None:
    newsletter = form(field("email", "email"), action=f"{ORIGIN}/newsletter")
    findings = check.run(site(page("/", forms=[newsletter, newsletter])))

    assert findings[0].evidence["pages"] == [f"{ORIGIN}/"]
    assert findings[0].summary.startswith("A form on this page")


def test_two_different_forms_are_two_findings() -> None:
    newsletter = form(field("email", "email"), action=f"{ORIGIN}/newsletter")
    enquiry = form(field("name"), field("phone", "tel"), action=f"{ORIGIN}/ask")
    pages = [page(f"/p{n}", forms=[newsletter, enquiry]) for n in range(3)]

    assert results(check.run(site(*pages))) == [("fail", "/p0"), ("needs_review", "/p0")]


def test_same_fields_sent_to_different_places_are_different_forms() -> None:
    to_news = form(field("email", "email"), action=f"{ORIGIN}/newsletter")
    to_login = form(field("email", "email"), action=f"{ORIGIN}/login")
    assert len(check.run(site(page("/", forms=[to_news]), page("/a", forms=[to_login])))) == 2


def test_group_identity_is_the_form_not_the_page() -> None:
    """The finding shows the first page, but its identity (and fingerprint) never names it."""
    newsletter = form(field("email", "email"), action=f"{ORIGIN}/news")
    one = check.run(site(page("/a", forms=[newsletter]), page("/b", forms=[newsletter])))
    two = check.run(site(page("/b", forms=[newsletter])))

    assert one[0].identity == two[0].identity == ("/news", "email")
    assert fingerprint(one[0]) == fingerprint(two[0])


def test_summary_names_fields_by_label_but_evidence_keeps_the_name() -> None:
    """QA B17: Gravity Forms names fields `input_9.3`; the visitor reads "First name"."""
    gravity = form(
        field("input_9.3", label="First name"),
        field("input_2", "email", placeholder="Your email"),
        action=f"{ORIGIN}/enquiry",
    )
    findings = check.run(site(page("/", forms=[gravity])))

    assert "(First name, Your email)" in findings[0].summary
    assert "input_9.3" not in findings[0].summary
    assert findings[0].evidence["personal_fields"] == ["input_2", "input_9.3"]


def test_pass_counts_each_form_once() -> None:
    newsletter = form(field("email", "email"), links=[PRIVACY])
    findings = check.run(site(*[page(f"/p{n}", forms=[newsletter]) for n in range(5)]))
    assert findings[0].evidence == {"forms_checked": 1}
