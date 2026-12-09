"""
API request/response shapes (the contract).

Big picture: these Pydantic models are the single source of truth for what the API sends
and accepts. FastAPI turns them into the OpenAPI schema, and `make types` turns that into
TypeScript types for the web app (ARCHITECTURE §6). Change a shape here, and the frontend
types follow.
"""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthOut(BaseModel):
    """Answer of `GET /api/health`: is the API up, and can it reach the database?"""

    status: Literal["ok", "degraded"]
    db: Literal["ok", "unreachable"]


# --- Scans and sites ------------------------------------------------------------------------
# The enumerated fields are Literals (not plain strings) so the generated TypeScript types
# are exact, e.g. status: "queued" | "running" | "done" | "failed".

ScanStatusValue = Literal["queued", "running", "done", "failed"]
ScanTriggerValue = Literal["manual", "scheduled"]


class ScanCreate(BaseModel):
    """Body of `POST /api/scans`: the address a visitor typed, as typed."""

    url: str = Field(min_length=1, max_length=2048, examples=["example.com"])


class PageNote(BaseModel):
    """What we saw on one page while the scan runs (observations, not verdicts)."""

    path: str  # short path, masked exactly like recent_pages
    title: str | None  # the page's <title>, masked and trimmed to 80 chars; None if empty
    forms: int  # forms that ask for something (at least one input field)
    fields: int  # input fields across those forms
    trackers: list[str]  # distinct tracking companies loaded before any click, at most 5
    cookies: int  # cookies present before any click
    cookie_banner: bool  # a cookie/consent banner was detected
    notice_link: bool  # the page links to something that looks like a privacy notice
    blocked: bool  # the page was walled or unreadable


class ScanOut(BaseModel):
    """One scan: where it stands (status, progress) and, once done, its score."""

    id: uuid.UUID
    site_id: uuid.UUID
    origin: str
    status: ScanStatusValue
    trigger: ScanTriggerValue
    ruleset_version: str
    pages_found: int
    pages_scanned: int
    score: int | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    # True when POST /api/scans handed back an existing scan (recent or already running)
    # instead of starting a new one.
    reused: bool = False
    # While the scan runs: the last pages it read, newest first, as short paths with
    # anything personal masked (e.g. ["/privacy", "/contact"]). Empty at any other time.
    recent_pages: list[str] = []
    # While the scan runs: one note per page read so far, oldest first, at most 30. Empty at
    # any other time.
    page_notes: list[PageNote] = []


class SiteOut(BaseModel):
    """A scanned website, identified by its canonical origin."""

    id: uuid.UUID
    origin: str
    created_at: datetime


# --- Checks and reports ---------------------------------------------------------------------
# Shapes of the M3 report (ARCHITECTURE §6). Titles and severities come from each check's
# CheckMeta in code; the legal reasoning lives in docs/03-compliance/DPDP_CHECKS.md.

SeverityValue = Literal["critical", "high", "medium", "low"]
ResultValue = Literal["fail", "needs_review", "pass", "tip"]
FixGroupValue = Literal["privacy_notice", "consent_banner", "forms", "security"]


class CheckMetaOut(BaseModel):
    """One DPDP check, as listed on the home page."""

    id: str
    title: str  # the requirement, e.g. "No trackers before consent"
    problem_title: str  # the problem, e.g. "Trackers load before consent"
    what_we_check: str
    certainty: Literal["deterministic", "interpretive"]
    severity: SeverityValue
    legal_basis: str
    fix_group: FixGroupValue


class FindingOut(BaseModel):
    """One check result in a report: a problem, something to review, or a pass."""

    id: int
    check_id: str
    result: ResultValue
    severity: SeverityValue
    title: str
    summary: str
    fix: str
    page_url: str | None
    evidence: dict[str, Any]
    fingerprint: str
    # Added so an owner can act on a finding (ADR-0021): the yes/no question that settles a
    # "needs review", the law it rests on, a screenshot of the page, and which fix sorts it.
    review_question: str | None
    legal_basis: str | None  # None only for a finding from a check no longer in the code
    fix_group: FixGroupValue | None
    screenshot_url: str | None


class PageOut(BaseModel):
    """A page we scanned, with a link to its screenshot when we have one."""

    url: str
    http_status: int | None
    title: str | None
    screenshot_url: str | None
    capture_error: str | None


class DeductionOut(BaseModel):
    """One line of the score maths, e.g. −15 for one check on one page (ADR-0006)."""

    check_id: str
    title: str
    result: ResultValue
    points: float
    pages: int


class ReportOut(BaseModel):
    """Everything the report page shows for one finished scan."""

    scan: ScanOut
    findings: list[FindingOut]
    pages: list[PageOut]
    score_deductions: list[DeductionOut]
    # Checks with no result in this scan (one crashed, or no page could be read). The score
    # leaves them out, so the report must say so rather than look complete.
    checks_not_run: list[str]
    notice_draft: str | None
    # When the duties apply (ADR-0020, L9/L10): month only until the exact day is confirmed.
    duties_apply_from: str
    disclaimer: str


# --- Monitoring (M6) ----------------------------------------------------------------------


class VerificationSteps(BaseModel):
    """The two ways an owner can prove control of the site (either is enough)."""

    meta_tag: str  # exactly what to paste into the home page's <head>
    dns_txt_name: str  # the domain to add the TXT record to
    dns_txt_value: str


class MonitorOut(BaseModel):
    """Someone watching a site: verification state, schedule, recent scans."""

    id: uuid.UUID
    site_id: uuid.UUID
    origin: str
    verified: bool
    verified_at: datetime | None
    # Set when re-checks failed twice in a row and re-scans were paused (ADR-0024); cleared
    # when the owner verifies again.
    verification_lost_at: datetime | None = None
    rescan_every_hours: int
    verification: VerificationSteps
    # Set only on the reply to a verify request: what we found, in plain words.
    verification_message: str | None = None
    recent_scans: list[ScanOut]


class DiffOut(BaseModel):
    """What changed between two scans of the monitored site."""

    from_scan: ScanOut
    to_scan: ScanOut
    new: list[FindingOut]
    fixed: list[FindingOut]
    # Problems in the older scan that the newer scan couldn't look at again (the page failed
    # to load, or the check didn't run): neither fixed nor still open.
    not_rechecked: list[FindingOut]
    unchanged: list[FindingOut]
    # True when the two scans used different versions of our checks (ADR-0013): some "new"
    # or "fixed" items may come from our changes, not the site's.
    ruleset_changed: bool
