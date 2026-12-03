"""
Tests for the check interface (`checks/base.py`).

Big picture: throwaway checks built inside each test prove the registry and the runner
behave: duplicate ids are refused, a crashing check doesn't stop the others, and pages that
failed to capture are never handed to checks as if they were clean.
"""

from typing import ClassVar

import pytest

from adrian.checks import base
from adrian.checks.base import CheckMeta, Finding, Result, Severity, finding_for
from adrian.db import models
from adrian.scanner.evidence import EnrichedSiteEvidence, PageEvidence, SiteEvidence

META = CheckMeta(
    id="T01",
    title="Test check",
    problem_title="Test problem",
    what_we_check="Nothing real.",
    certainty="deterministic",
    severity=Severity.MEDIUM,
    legal_basis="Act s.1",
    fix_group="forms",
)


def site(*pages: PageEvidence) -> EnrichedSiteEvidence:
    return EnrichedSiteEvidence(
        evidence=SiteEvidence(origin="https://shop.example.in", pages=list(pages))
    )


class AlwaysFails:
    meta: ClassVar[CheckMeta] = META

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        return [finding_for(META, Result.FAIL, summary="s", fix="f", identity=("x",))]


class Crashes:
    meta: ClassVar[CheckMeta] = META.model_copy(update={"id": "T02"})

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        raise RuntimeError("bug in a check")


def test_enums_match_the_database_values() -> None:
    # Checks don't import the DB layer, so this keeps the two copies of the values equal.
    assert {s.value for s in Severity} == {s.value for s in models.Severity}
    assert {r.value for r in Result} == {r.value for r in models.FindingResult}


def test_register_adds_one_instance_and_refuses_duplicates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(base, "REGISTRY", {})

    base.register(AlwaysFails)
    assert list(base.REGISTRY) == ["T01"]
    with pytest.raises(ValueError, match="registered twice"):
        base.register(AlwaysFails)


def test_a_crashing_check_is_listed_and_the_others_still_run() -> None:
    run = base.run_all(site(), checks={"T02": Crashes(), "T01": AlwaysFails()})

    assert run.crashed_checks == ["T02"]
    assert [finding.check_id for finding in run.findings] == ["T01"]


def test_finding_for_fills_in_title_and_default_severity() -> None:
    finding = finding_for(META, Result.FAIL, summary="s", fix="f")

    # A problem gets the problem title; a pass gets the requirement title.
    assert finding.title == "Test problem"
    assert finding_for(META, Result.PASS, summary="s", fix="").title == "Test check"
    assert finding.severity == Severity.MEDIUM
    assert finding_for(
        META, Result.FAIL, summary="s", fix="f", severity=Severity.HIGH
    ).severity == (Severity.HIGH)


def test_pages_that_failed_to_capture_are_not_checked() -> None:
    good = PageEvidence(url="https://shop.example.in/")
    broken = PageEvidence(url="https://shop.example.in/hang", capture_error="page froze")

    assert base.checked_pages(site(good, broken)) == [good]
