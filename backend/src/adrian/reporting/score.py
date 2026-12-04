"""
The scan score, out of 100, and the maths behind it (ADR-0006).

Big picture: start at 100 and subtract for each problem by severity: critical 15, high 8,
medium 4, low 1. A "needs review" problem counts half, because a human may decide it's
fine; a "tip" (good practice, not a legal gap) costs nothing. When one check fails on
many pages, it counts once at full weight plus 1 point per extra distinct page, capped at
double its weight, so one site-wide template problem doesn't sink the score 30 times over.
The score never goes below 0. Every deduction is kept with a plain-language reason so the
report can show the maths.

Input:  the findings of one scan
Output: Score (the number and its deductions)
"""

from collections import defaultdict

from pydantic import BaseModel

from adrian.checks.base import Finding, Result, Severity

WEIGHTS = {Severity.CRITICAL: 15, Severity.HIGH: 8, Severity.MEDIUM: 4, Severity.LOW: 1}
NEEDS_REVIEW_FACTOR = 0.5


class Deduction(BaseModel):
    """One line of the maths, e.g. −15 for "Consent boxes are not pre-ticked" on 1 page."""

    check_id: str
    title: str
    result: Result
    points: float
    pages: int


class Score(BaseModel):
    value: int
    deductions: list[Deduction]


def _group_points(findings: list[Finding]) -> float:
    """Points for one check's findings with the same result (full weight once, +1 per extra page).

    Extra pages are distinct pages: two trackers found on the same page are one page.
    """
    factor = NEEDS_REVIEW_FACTOR if findings[0].result == Result.NEEDS_REVIEW else 1.0
    top = max(WEIGHTS[finding.severity] for finding in findings) * factor
    extra_pages = (_distinct_pages(findings) - 1) * factor
    return min(top + extra_pages, 2 * top)


def _distinct_pages(findings: list[Finding]) -> int:
    """How many different pages (site-wide counts as one) these findings are about."""
    return len({finding.page_url for finding in findings})


def score(findings: list[Finding]) -> Score:
    """The score for a scan, with one deduction per (check, result) group."""
    groups: dict[tuple[str, Result], list[Finding]] = defaultdict(list)
    for finding in findings:
        if finding.result not in (Result.PASS, Result.TIP):
            groups[(finding.check_id, finding.result)].append(finding)

    deductions = [
        Deduction(
            check_id=check_id,
            title=group[0].title,
            result=result,
            points=_group_points(group),
            pages=_distinct_pages(group),
        )
        for (check_id, result), group in sorted(groups.items())
    ]
    total = sum(deduction.points for deduction in deductions)
    return Score(value=max(0, round(100 - total)), deductions=deductions)
