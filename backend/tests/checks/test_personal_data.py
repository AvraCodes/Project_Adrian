"""Which fields count as personal data (checks/personal_data.py)."""

import pytest

from adrian.checks.personal_data import is_personal, is_sensitive_id

from .evidence_builders import field


@pytest.mark.parametrize("name", ["product_name", "company_name", "username", "file name"])
def test_names_of_things_are_not_personal(name: str) -> None:
    assert not is_personal(field(name))


@pytest.mark.parametrize("name", ["name", "first_name", "full name", "mobile", "pincode"])
def test_personal_fields(name: str) -> None:
    assert is_personal(field(name))


def test_passport_is_a_sensitive_identifier() -> None:
    assert is_sensitive_id(field("passport", label="Passport number"))
