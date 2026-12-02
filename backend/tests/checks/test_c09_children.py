"""C09: children's data needs a parent step (checks/c09_children.py)."""

from adrian.checks.c09_children import ChildrensData

from .evidence_builders import field, form, page, results, site

check = ChildrensData()


def test_age_form_without_parent_step_needs_review() -> None:
    kids = form(field("age", "number", label="Child's age"), field("email", "email"))
    assert results(check.run(site(page("/kids-club", forms=[kids])))) == [
        ("needs_review", "/kids-club")
    ]


def test_parent_step_passes() -> None:
    kids = form(field("age", "number"), field("parent_email", "email"))
    assert results(check.run(site(page("/kids-club", forms=[kids])))) == [("pass", None)]


def test_message_field_is_not_mistaken_for_age() -> None:
    contact = form(field("message", label="Message"), field("email", "email"))
    assert results(check.run(site(page("/contact", forms=[contact])))) == [("pass", None)]
