"""
The report of one finished scan.

Big picture: once the worker has marked a scan `done`, the web app's report page asks for
everything at once: the scan, every finding (problems, things to review, passes), the pages
with their screenshots, and the score maths. Until then there is no report yet (409), and
the web app keeps polling `GET /api/scans/{id}` instead. Every check that runs leaves at
least one finding (a pass included), so a check with no finding at all didn't run (it
crashed, or no page could be read): the report lists those in `checks_not_run`.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from adrian.api.routes.scans import to_scan_out
from adrian.api.schemas import DeductionOut, FindingOut, PageOut, ReportOut
from adrian.checks import REGISTRY
from adrian.checks.base import Finding as CheckFinding
from adrian.checks.base import Result, Severity
from adrian.db.models import Finding, Page, Scan, ScanStatus, Site
from adrian.db.session import get_session
from adrian.reporting.score import score

router = APIRouter(prefix="/api/scans", tags=["reports"])

DbSession = Annotated[Session, Depends(get_session)]

# Most duties start 18 months after the Rules were published (ADR-0020, L9/L10). We say the
# month only until the exact day is confirmed from the official notifications.
DUTIES_APPLY_FROM = "May 2027"

DISCLAIMER = (
    "Adrian finds likely gaps against India's DPDP Act 2023 and DPDP Rules 2025 from what is "
    "visible on your public pages. It is not legal advice. Items marked 'needs review' need "
    "a person to confirm."
)

# The order a report lists results in: problems first, passes last.
RESULT_ORDER = {"fail": 0, "needs_review": 1, "pass": 2}
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


@router.get(
    "/{scan_id}/report",
    response_model=ReportOut,
    responses={
        404: {"description": "No such scan."},
        409: {"description": "The scan hasn't finished, so there is no report yet."},
    },
)
def get_report(scan_id: uuid.UUID, session: DbSession) -> ReportOut:
    """The full report of a finished scan."""
    row = session.execute(
        select(Scan, Site.origin).join(Site, Site.id == Scan.site_id).where(Scan.id == scan_id)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scan not found.")
    scan, origin = row
    if scan.status != ScanStatus.DONE:
        raise HTTPException(status.HTTP_409_CONFLICT, "The report isn't ready yet.")

    findings = session.scalars(select(Finding).where(Finding.scan_id == scan_id)).all()
    pages = session.scalars(select(Page).where(Page.scan_id == scan_id).order_by(Page.id)).all()
    return ReportOut(
        scan=to_scan_out(scan, origin),
        findings=[_finding_out(finding) for finding in _report_order(findings)],
        pages=[_page_out(page) for page in pages],
        score_deductions=_deductions(findings),
        checks_not_run=sorted(set(REGISTRY) - {finding.check_id for finding in findings}),
        notice_draft=scan.notice_draft,
        duties_apply_from=DUTIES_APPLY_FROM,
        disclaimer=DISCLAIMER,
    )


def _report_order(findings: list[Finding]) -> list[Finding]:
    """Problems first (most severe first), then things to review, then passes."""
    return sorted(
        findings,
        key=lambda f: (RESULT_ORDER[f.result], SEVERITY_ORDER[f.severity], f.check_id, f.id),
    )


def _finding_out(finding: Finding) -> FindingOut:
    return FindingOut(
        id=finding.id,
        check_id=finding.check_id,
        result=finding.result,
        severity=finding.severity,
        title=finding.title,
        summary=finding.summary,
        fix=finding.fix,
        page_url=finding.page_url,
        evidence=finding.evidence,
        fingerprint=finding.fingerprint,
    )


def _page_out(page: Page) -> PageOut:
    return PageOut(
        url=page.url,
        http_status=page.http_status,
        title=page.title,
        screenshot_url=f"/media/{page.screenshot_key}" if page.screenshot_key else None,
        capture_error=(page.evidence or {}).get("capture_error"),
    )


def _deductions(findings: list[Finding]) -> list[DeductionOut]:
    """The score maths, recomputed from the stored findings (same rules as the worker)."""
    as_check_findings = [
        CheckFinding(
            check_id=f.check_id,
            result=Result(f.result),
            severity=Severity(f.severity),
            title=f.title,
            summary=f.summary,
            fix=f.fix,
            page_url=f.page_url,
        )
        for f in findings
    ]
    return [
        DeductionOut(**deduction.model_dump(mode="json"))
        for deduction in score(as_check_findings).deductions
    ]
