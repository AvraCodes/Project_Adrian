"""C03: forms collecting personal data link to the notice (checks/c03_notice_at_collection.py)."""

from adrian.checks.c03_notice_at_collection import NoticeAtCollection

from .evidence_builders import PRIVACY, field, form, page, results, site

check = NoticeAtCollection()


def test_personal_data_form_without_notice_fails() -> None:
    newsletter = form(field("email", "email"))
    findings = check.run(site(page("/", forms=[newsletter])))

    assert results(findings) == [("fail", "/")]
    assert findings[0].evidence["personal_fields"] == ["email"]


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
