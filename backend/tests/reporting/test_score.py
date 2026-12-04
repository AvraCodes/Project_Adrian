"""The score maths of ADR-0006 (reporting/score.py)."""

from adrian.checks.base import Finding, Result, Severity
from adrian.reporting.score import score


def finding(check_id: str, severity: Severity, result=Result.FAIL, page="/") -> Finding:
    return Finding(
        check_id=check_id,
        result=result,
        severity=severity,
        title=check_id,
        summary="s",
        fix="f",
        page_url=f"https://shop.example.in{page}",
    )


def test_no_problems_is_100_and_passes_cost_nothing() -> None:
    assert score([finding("C04", Severity.CRITICAL, Result.PASS)]).value == 100


def test_weights_by_severity() -> None:
    findings = [
        finding("C04", Severity.CRITICAL),
        finding("C08", Severity.HIGH),
        finding("C10", Severity.MEDIUM),
        finding("C13", Severity.LOW),
    ]
    assert score(findings).value == 100 - 15 - 8 - 4 - 1


def test_needs_review_counts_half() -> None:
    assert score([finding("C05", Severity.HIGH, Result.NEEDS_REVIEW)]).value == 96


def test_same_check_on_many_pages_is_capped_at_double() -> None:
    three_pages = [finding("C11", Severity.CRITICAL, page=f"/{n}") for n in range(3)]
    assert score(three_pages).value == 100 - (15 + 2)
    thirty_pages = [finding("C11", Severity.CRITICAL, page=f"/{n}") for n in range(30)]
    assert score(thirty_pages).value == 100 - 30


def test_score_never_goes_below_zero() -> None:
    many = [finding(f"C{n:02d}", Severity.CRITICAL) for n in range(1, 14)]
    assert score(many).value == 0


def test_deductions_show_the_maths() -> None:
    result = score([finding("C04", Severity.CRITICAL)])
    assert [(d.check_id, d.points, d.pages) for d in result.deductions] == [("C04", 15, 1)]


def test_two_problems_on_the_same_page_count_one_page() -> None:
    same_page = [
        finding("C05", Severity.HIGH, Result.NEEDS_REVIEW, page="/"),
        finding("C05", Severity.HIGH, Result.NEEDS_REVIEW, page="/"),
    ]
    result = score(same_page)
    assert [(d.points, d.pages) for d in result.deductions] == [(4, 1)]


def test_tips_cost_nothing() -> None:
    assert score([finding("C01", Severity.LOW, Result.TIP)]).value == 100


def test_one_grouped_form_finding_costs_the_same_as_one_finding_per_page() -> None:
    """Plan E1: C03 now reports a repeated form once, listing its pages in evidence.

    The score must not change: the pages listed (and the `more_pages` count) still count
    as extra distinct pages.
    """
    urls = [f"https://shop.example.in/{n}" for n in range(12)]
    per_page = [finding("C03", Severity.HIGH, Result.NEEDS_REVIEW, page=f"/{n}") for n in range(5)]
    grouped = finding("C03", Severity.HIGH, Result.NEEDS_REVIEW).model_copy(
        update={"evidence": {"pages": urls[:5], "more_pages": 0}}
    )
    assert score([grouped]).value == score(per_page).value == 100 - (4 + 2)

    many = grouped.model_copy(update={"evidence": {"pages": urls[:10], "more_pages": 2}})
    assert score([many]).deductions[0].pages == 12
