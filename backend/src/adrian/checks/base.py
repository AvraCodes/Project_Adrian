"""
The check interface: what every DPDP check looks like, and the registry that lists them.

Big picture: stage 3 of a scan (ADR-0011). The worker has captured the site (`SiteEvidence`)
and, from M4, added AI notes to it (`EnrichedSiteEvidence`). Every check is a small class
with a `meta` (its id, title and default severity) and a pure `run` method: evidence in,
findings out. Checks never touch the database, the network or the AI, so they're fast,
repeatable and easy to test with hand-made evidence.

Each check registers itself here with `@register`. `run_all` runs every registered check;
stage 4 (reporting/) turns the findings into fingerprints and a score.

The legal reasoning for each check lives in docs/03-compliance/DPDP_CHECKS.md, and
`tests/checks/test_catalog_in_sync.py` fails if the ids here and there ever differ.
"""

import logging
from enum import StrEnum
from typing import Any, ClassVar, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from adrian.scanner.evidence import EnrichedSiteEvidence, PageEvidence

logger = logging.getLogger("adrian.checks")


class Severity(StrEnum):
    """How serious a finding is (score weights in ADR-0006). Same values as the DB enum."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Result(StrEnum):
    """A check's verdict.

    `needs_review`: we can't be sure without a human (interpretive). `tip`: not a legal gap,
    just good practice worth doing; it costs no points (ADR-0021).
    """

    FAIL = "fail"
    NEEDS_REVIEW = "needs_review"
    PASS = "pass"
    TIP = "tip"


# Every interpretive finding says this in its summary (DPDP_CHECKS.md, "Interpretive
# results"): Adrian is a gap finder, and judgement calls stay with a person.
HUMAN_CONFIRM = "This needs a human to confirm."


class CheckMeta(BaseModel):
    """What a check is, in the words the product shows (ARCHITECTURE §7)."""

    model_config = ConfigDict(frozen=True)

    id: str  # "C05": must match a row in DPDP_CHECKS.md
    # Two user-facing titles, like Lighthouse audits: `title` states the requirement ("No
    # trackers before consent", shown for a pass and on the home page); `problem_title`
    # states the problem ("Trackers load before consent", shown on a fail or a review).
    title: str
    problem_title: str
    what_we_check: str  # one plain sentence for the home page
    certainty: Literal["deterministic", "interpretive"]
    severity: Severity  # default; a single finding may override it
    # Short citation copied from the catalogue's legal-basis column (DPDP_CHECKS.md); a test
    # keeps every section/rule cited here present in that row.
    legal_basis: str
    # Which fix sorts this out, so a report can group work ("one new notice fixes four").
    fix_group: Literal["privacy_notice", "consent_banner", "forms", "security"]
    # For "needs review" results: the yes/no question the site owner answers to decide.
    review_question: str | None = None


class Finding(BaseModel):
    """One problem (or one explicit pass) that a check found."""

    model_config = ConfigDict(frozen=True)

    check_id: str
    result: Result
    severity: Severity
    title: str
    summary: str  # plain language: what we saw
    fix: str  # plain language: what to do about it
    page_url: str | None = None  # None = about the whole site
    evidence: dict[str, Any] = Field(default_factory=dict)  # what we saw, for the report
    # The few facts that make this problem *this* problem (a tracker domain, a form field
    # name). The fingerprint is built from them, so the same problem keeps the same identity
    # across scans and "what changed" stays honest. Never put changing values (times,
    # counts) here.
    identity: tuple[str, ...] = ()


class Check(Protocol):
    """Every check: a `meta` and a pure `run` (no DB, network or AI calls; ADR-0011)."""

    meta: ClassVar[CheckMeta]

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]: ...


# Every registered check, by id, in the order they were registered.
REGISTRY: dict[str, Check] = {}


def register[CheckClass: type](check_class: CheckClass) -> CheckClass:
    """Class decorator: add one instance of the check to REGISTRY. Duplicate ids are a bug."""
    check: Check = check_class()
    if check.meta.id in REGISTRY:
        raise ValueError(f"check {check.meta.id} is registered twice")
    REGISTRY[check.meta.id] = check
    return check_class


class CheckRun(BaseModel):
    """Everything stage 3 produced: the findings, and any check that crashed."""

    findings: list[Finding]
    crashed_checks: list[str] = Field(default_factory=list)


def run_all(site: EnrichedSiteEvidence, checks: dict[str, Check] | None = None) -> CheckRun:
    """Run every check. A check that crashes is logged and listed, and the rest still run.

    One buggy check must not throw away a whole scan's report; the crash is logged with its
    traceback so we notice it, and the report can say that check didn't run.
    """
    findings: list[Finding] = []
    crashed: list[str] = []
    for check_id, check in (REGISTRY if checks is None else checks).items():
        try:
            findings.extend(check.run(site))
        except Exception:
            logger.exception("check %s crashed", check_id)
            crashed.append(check_id)
    return CheckRun(findings=findings, crashed_checks=crashed)


def checked_pages(site: EnrichedSiteEvidence) -> list[PageEvidence]:
    """The pages we actually managed to read.

    A page with `capture_error` hung or broke during capture. We know nothing about it, so
    checks must skip it rather than conclude "no forms, no trackers" (a false pass).
    """
    return [page for page in site.evidence.pages if page.capture_error is None]


# A finding about one form repeated on many pages lists this many pages, then a count.
MAX_LISTED_PAGES = 10


def pages_evidence(page_urls: list[str]) -> dict[str, Any]:
    """`pages` (up to 10, in crawl order, no repeats) and `more_pages` (how many we left out).

    Used by checks that report one finding for a form repeated across the site (C03, C09),
    so the report shows one row listing where the form sits instead of one row per page.
    `reporting/` reads these two keys for the score and the fingerprint.
    """
    unique = list(dict.fromkeys(page_urls))
    return {"pages": unique[:MAX_LISTED_PAGES], "more_pages": len(unique[MAX_LISTED_PAGES:])}


def finding_for(meta: CheckMeta, result: Result, **fields: Any) -> Finding:
    """A Finding pre-filled from a check's meta (id, title, default severity).

    A pass gets the requirement title; anything else gets the problem title, so a report
    never shows "Data is sent securely" above a finding that says it isn't.
    """
    fields.setdefault("severity", meta.severity)
    fields.setdefault("title", meta.title if result == Result.PASS else meta.problem_title)
    return Finding(check_id=meta.id, result=result, **fields)
