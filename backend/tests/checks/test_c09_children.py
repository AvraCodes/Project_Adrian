"""C09: children's data needs a parent step (checks/c09_children.py)."""

from adrian.checks.c09_children import ChildrensData

from .evidence_builders import ORIGIN, field, form, page, results, site

check = ChildrensData()


def test_age_form_without_parent_step_needs_review() -> None:
    kids = form(field("age", "number", label="Child's age"), field("email", "email"))
    assert results(check.run(site(page("/kids-club", forms=[kids])))) == [
        ("needs_review", "/kids-club")
    ]


def test_parent_step_passes() -> None:
    kids = form(field("age", "number"), field("parent_email", "email", required=True))
    assert results(check.run(site(page("/kids-club", forms=[kids])))) == [("pass", None)]


def test_message_field_is_not_mistaken_for_age() -> None:
    contact = form(field("message", label="Message"), field("email", "email"))
    assert results(check.run(site(page("/contact", forms=[contact])))) == [("pass", None)]


def test_parent_company_is_not_a_parental_step() -> None:
    kids = form(field("dob", "date", label="Date of birth"))
    text = "Kids Club. Our parent company is Example Ltd."
    findings = check.run(site(page("/kids-club", forms=[kids], text=text)))
    assert results(findings) == [("needs_review", "/kids-club")]


def test_a_newspaper_called_the_guardian_is_not_a_parental_step() -> None:
    kids = form(field("dob", "date", label="Date of birth"))
    text = "Kids Club. As featured in The Guardian."
    findings = check.run(site(page("/kids-club", forms=[kids], text=text)))
    assert results(findings) == [("needs_review", "/kids-club")]


def test_an_optional_parent_box_is_not_a_consent_step() -> None:
    kids = form(
        field("dob", "date", label="Date of birth"),
        field("parent_ok", "checkbox", label="My parent agrees", required=False),
    )
    assert results(check.run(site(page("/kids-club", forms=[kids])))) == [
        ("needs_review", "/kids-club")
    ]


def test_a_required_parent_box_is_a_consent_step() -> None:
    kids = form(
        field("dob", "date", label="Date of birth"),
        field("parent_ok", "checkbox", label="My parent agrees", required=True),
    )
    assert results(check.run(site(page("/kids-club", forms=[kids])))) == [("pass", None)]


def test_parent_wording_on_the_page_alone_is_not_a_step() -> None:
    kids = form(field("dob", "date", label="Date of birth"))
    text = "Kids Club. Please ask your parent's permission before joining."
    assert results(check.run(site(page("/kids-club", forms=[kids], text=text)))) == [
        ("needs_review", "/kids-club")
    ]


def test_an_optional_parent_email_is_not_a_consent_step() -> None:
    kids = form(
        field("dob", "date"), field("parent_email", "email", label="Parent's email (optional)")
    )
    assert results(check.run(site(page("/kids-club", forms=[kids])))) == [
        ("needs_review", "/kids-club")
    ]


def test_a_required_parent_mobile_number_is_a_consent_step() -> None:
    kids = form(
        field("dob", "date"), field("pm", "tel", label="Parent's mobile number", required=True)
    )
    assert results(check.run(site(page("/kids-club", forms=[kids])))) == [("pass", None)]


def test_site_wide_form_on_a_pre_teen_product_page_is_not_a_childrens_form() -> None:
    """QA B12: the footer newsletter on /products/food-drink-pre-teen is for everyone."""
    newsletter = form(field("email", "email"), action="https://shop.example.in/newsletter")
    pages = [
        page("/", forms=[newsletter]),
        page("/about", forms=[newsletter]),
        page("/products/food-drink-pre-teen", forms=[newsletter], title="Food drink pre-teen"),
    ]
    assert results(check.run(site(*pages))) == [("pass", None)]


def test_a_form_only_on_a_kids_page_is_still_checked() -> None:
    signup = form(field("email", "email"), action="https://shop.example.in/kids-signup")
    pages = [page("/"), page("/about"), page("/kids-club", forms=[signup])]
    assert results(check.run(site(*pages))) == [("needs_review", "/kids-club")]


def test_age_on_a_franchise_form_is_an_adult() -> None:
    """QA B12: wowmomo's franchise form asks for age next to the investment range."""
    franchise = form(
        field("age", "number", label="Age"),
        field("investment", label="Investment Range"),
        field("email", "email"),
    )
    assert results(check.run(site(page("/franchise-form/", forms=[franchise])))) == [("pass", None)]


def test_the_same_childrens_form_on_many_pages_is_one_finding() -> None:
    """QA B8 / plan E1: one row per form (listing its pages), not one row per page."""
    kids = form(field("age", "number", label="Child's age"), field("email", "email"))
    pages = [page(f"/kids/{n}", forms=[kids]) for n in range(4)]
    findings = check.run(site(*pages))

    assert results(findings) == [("needs_review", "/kids/0")]
    assert findings[0].evidence["pages"] == [f"{ORIGIN}/kids/{n}" for n in range(4)]
    assert findings[0].summary.startswith("The same form on 4 pages")


def test_a_site_wide_form_without_an_action_is_recognised_on_every_page() -> None:
    """A footer form with no action posts back to each page; it is still one site-wide form.

    Before E1 its signature used the page URL as the action, so it never counted as
    site-wide and a "pre-teen" product title turned it into a children's form.
    """
    pages = [
        page(path, forms=[form(field("email", "email"), action=f"{ORIGIN}{path}")], title=title)
        for path, title in (("/", "Home"), ("/about", "About"), ("/p/pre-teen", "Pre-teen"))
    ]
    assert results(check.run(site(*pages))) == [("pass", None)]
