"""
Production startup checks (config.py): settings only fit for a laptop are refused.
"""

import pytest

from adrian.config import Settings

SAFE = {
    "environment": "production",
    "database_url": "postgresql+psycopg://adrian:s3cret@db:5432/adrian",
    "web_origin": "https://adrian.example.in",
    "allow_private_targets": False,
}


def test_safe_production_settings_start() -> None:
    assert Settings(**SAFE).environment == "production"


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("database_url", "postgresql+psycopg://adrian:adrian@db:5432/adrian", "password"),
        ("allow_private_targets", True, "ALLOW_PRIVATE_TARGETS"),
        ("web_origin", "http://adrian.example.in", "https://"),
    ],
)
def test_unsafe_production_settings_are_refused(field: str, value: object, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        Settings(**(SAFE | {field: value}))


def test_development_allows_laptop_defaults() -> None:
    assert Settings(environment="development", allow_private_targets=True).allow_private_targets
