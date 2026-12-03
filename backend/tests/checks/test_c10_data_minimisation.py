"""C10: sensitive IDs need a stated reason (checks/c10_data_minimisation.py)."""

from adrian.checks.c10_data_minimisation import DataMinimisation

from .evidence_builders import field, form, page, results, site

check = DataMinimisation()
AADHAAR_FORM = form(field("name"), field("aadhaar", label="Aadhaar number"))


def test_aadhaar_without_reason_needs_review() -> None:
    findings = check.run(site(page("/contact", forms=[AADHAAR_FORM], text="Contact us.")))
    assert results(findings) == [("needs_review", "/contact")]


def test_aadhaar_with_a_reason_passes() -> None:
    text = "We need your Aadhaar number to verify your identity for KYC. Fill in the form."
    findings = check.run(site(page("/kyc", forms=[AADHAAR_FORM], text=text)))
    assert results(findings) == [("pass", None)]


def test_company_name_is_not_mistaken_for_pan() -> None:
    business = form(field("company", label="Company name"))
    assert results(check.run(site(page("/b2b", forms=[business])))) == [("pass", None)]


def test_a_reason_for_aadhaar_does_not_cover_a_bank_account_field() -> None:
    kyc = form(
        field("aadhaar", label="Aadhaar number"),
        field("account_number", label="Bank account number"),
    )
    text = "We need your Aadhaar number to verify your identity for KYC. Fill in the form."
    findings = check.run(site(page("/kyc", forms=[kyc], text=text)))

    assert results(findings) == [("needs_review", "/kyc")]
    assert findings[0].evidence["field"] == "account_number"


def test_passport_field_is_checked() -> None:
    travel = form(field("passport", label="Passport number"))
    assert results(check.run(site(page("/visa", forms=[travel], text="Apply.")))) == [
        ("needs_review", "/visa")
    ]


def test_an_identifier_only_the_ai_recognises_needs_review() -> None:
    from adrian.scanner.evidence import FieldAnnotation

    voter = form(field("epic", label="EPIC number"))
    annotated = site(page("/vote", forms=[voter], text="Register.")).model_copy(
        update={
            "field_annotations": [
                FieldAnnotation(field_name="epic", is_sensitive_id=True, reasoning="Voter ID.")
            ]
        }
    )
    findings = check.run(annotated)
    assert results(findings) == [("needs_review", "/vote")]
    assert findings[0].evidence["reasoning"] == "Voter ID."
    # Without the AI note the same form passes (the keyword rules don't know "EPIC").
    assert results(check.run(site(page("/vote", forms=[voter], text="Register.")))) == [
        ("pass", None)
    ]


def test_a_reason_given_for_an_ai_only_identifier_counts() -> None:
    from adrian.scanner.evidence import FieldAnnotation

    voter = form(field("epic", label="EPIC number"))
    text = "We need your EPIC number to verify your registration. Fill in the form."
    annotated = site(page("/vote", forms=[voter], text=text)).model_copy(
        update={"field_annotations": [FieldAnnotation(field_name="epic", is_sensitive_id=True)]}
    )
    assert results(check.run(annotated)) == [("pass", None)]
