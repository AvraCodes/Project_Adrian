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
