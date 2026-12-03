"""C04: consent boxes are not pre-ticked (checks/c04_no_preticked_consent.py)."""

from adrian.checks.c04_no_preticked_consent import NoPretickedConsent

from .evidence_builders import field, form, page, results, site

check = NoPretickedConsent()


def box(name: str, label: str, ticked: bool):
    return field(name, "checkbox", label=label, default_checked=ticked)


def test_preticked_marketing_box_fails() -> None:
    signup = form(box("marketing", "Send me product updates", ticked=True))
    findings = check.run(site(page("/signup", forms=[signup])))

    assert results(findings) == [("fail", "/signup")]
    assert "Send me product updates" in findings[0].summary


def test_unticked_box_passes() -> None:
    signup = form(box("marketing", "Send me product updates", ticked=False))
    assert results(check.run(site(page("/signup", forms=[signup])))) == [("pass", None)]


def test_preticked_box_that_is_not_about_consent_is_left_alone() -> None:
    login = form(box("remember", "Remember me", ticked=True))
    assert results(check.run(site(page("/login", forms=[login])))) == [("pass", None)]


def test_preticked_sales_terms_box_is_not_consent() -> None:
    checkout = form(box("terms", "I accept the terms and conditions of sale", ticked=True))
    assert results(check.run(site(page("/checkout", forms=[checkout])))) == [("pass", None)]


def test_preticked_agree_to_data_sharing_box_fails() -> None:
    share = form(box("share", "I agree to share my data with partners", ticked=True))
    assert results(check.run(site(page("/signup", forms=[share])))) == [("fail", "/signup")]


def test_preticked_profile_update_box_is_not_consent() -> None:
    profile = form(box("addr", "Update my delivery address", ticked=True))
    assert results(check.run(site(page("/account", forms=[profile])))) == [("pass", None)]


def test_two_same_name_boxes_with_different_labels_are_two_problems() -> None:
    boxes = form(
        box("marketing[]", "Email me offers", ticked=True),
        box("marketing[]", "SMS me offers", ticked=True),
    )
    findings = check.run(site(page("/signup", forms=[boxes])))
    assert len({finding.identity for finding in findings}) == 2
