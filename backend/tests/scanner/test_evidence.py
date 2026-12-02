"""
Evidence model tests.

Big picture: the evidence contract must capture useful public page facts while rejecting
typed form values and cookie values. It also leaves room for optional AI annotations.
"""

import pytest
from pydantic import ValidationError

from adrian.scanner.evidence import (
    CookieRecord,
    EnrichedSiteEvidence,
    FieldEvidence,
    PageEvidence,
    SiteEvidence,
)


def test_page_evidence_defaults_to_no_consent_and_round_trips() -> None:
    page = PageEvidence(url="https://shop.example/", title="Shop")
    site = SiteEvidence(origin="https://shop.example", pages=[page])
    enriched = EnrichedSiteEvidence(evidence=site)

    assert enriched.evidence.pages[0].consent_state == "none"
    assert enriched.field_annotations is None
    assert enriched.notice_annotation is None
    assert EnrichedSiteEvidence.model_validate(enriched.model_dump()) == enriched


def test_field_values_and_cookie_values_are_not_allowed() -> None:
    with pytest.raises(ValidationError):
        FieldEvidence(tag="input", name="email", value="person@example.test")
    with pytest.raises(ValidationError):
        CookieRecord(name="session", domain="shop.example", value="secret")
