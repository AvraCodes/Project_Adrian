"""Which fields count as personal data (checks/personal_data.py)."""

import pytest

from adrian.checks.consent_request import is_consent_box
from adrian.rules.personal_data import is_personal, is_sensitive_id, personal_fields

from .evidence_builders import field, form


@pytest.mark.parametrize("name", ["product_name", "company_name", "username", "file name"])
def test_names_of_things_are_not_personal(name: str) -> None:
    assert not is_personal(field(name))


@pytest.mark.parametrize("name", ["name", "first_name", "full name", "mobile", "pincode"])
def test_personal_fields(name: str) -> None:
    assert is_personal(field(name))


def test_passport_is_a_sensitive_identifier() -> None:
    assert is_sensitive_id(field("passport", label="Passport number"))


def test_a_pincode_checker_alone_collects_no_personal_data() -> None:
    """QA B11: the delivery box on every wakefit product page is not a personal-data form."""
    assert personal_fields(form(field("pincode", "tel", placeholder="Enter pincode"))) == []
    assert personal_fields(form(field("zip", label="Postcode"))) == []


def test_a_pincode_next_to_a_name_is_part_of_an_address() -> None:
    address = form(field("full_name"), field("pincode", "tel"))
    assert [f.name for f in personal_fields(address)] == ["full_name", "pincode"]


@pytest.mark.parametrize("label", ["Microsoft SharePoint", "Shareholder letters", "Sharma"])
def test_words_containing_share_are_not_consent(label: str) -> None:
    """QA B4: a CMS choice named "SharePoint" gave rtcamp a wrong critical C03 fail."""
    assert not is_consent_box(field("cms", "checkbox", label=label))


def test_sharing_data_is_still_consent() -> None:
    assert is_consent_box(field("ok", "checkbox", label="Share my details with partners"))
    assert is_consent_box(field("ok", "checkbox", label="I agree to sharing my data"))
