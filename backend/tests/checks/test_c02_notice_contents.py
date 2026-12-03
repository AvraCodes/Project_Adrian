"""C02: the notice covers the required items (checks/c02_notice_contents.py)."""

from adrian.checks.c02_notice_contents import NoticeContents
from adrian.scanner.evidence import NoticeAnnotation

from .evidence_builders import page, results, site

check = NoticeContents()
COMPLETE = (
    "We collect your name and email when you sign up. We use each item to run your account. "
    "You can withdraw consent at any time. You can exercise your rights of access and "
    "correction, or complain to the Data Protection Board of India."
)


def test_complete_notice_passes() -> None:
    assert results(check.run(site(page("/"), page("/privacy", text=COMPLETE)))) == [
        ("pass", "/privacy")
    ]


def test_vague_notice_needs_review_and_lists_what_is_missing() -> None:
    vague = "We collect information to provide and improve our services."
    findings = check.run(site(page("/"), page("/privacy", text=vague)))

    assert results(findings) == [("needs_review", "/privacy")]
    assert "how to complain to the Data Protection Board" in findings[0].evidence["missing_items"]
    assert "needs a human to confirm" in findings[0].summary


def test_ai_annotation_is_preferred_when_present() -> None:
    graded = site(page("/"), page("/privacy", text=COMPLETE))
    graded = graded.model_copy(
        update={
            "notice_annotation": NoticeAnnotation(
                complete=False, missing_items=["purpose for each item"], reasoning="AI said so"
            )
        }
    )
    findings = check.run(graded)
    assert findings[0].evidence["missing_items"] == ["purpose for each item"]


def test_no_notice_page_needs_review() -> None:
    assert results(check.run(site(page("/", footer=[])))) == [("needs_review", None)]


def test_incomplete_ai_verdict_without_items_still_needs_review() -> None:
    graded = site(page("/"), page("/privacy", text=COMPLETE)).model_copy(
        update={"notice_annotation": NoticeAnnotation(complete=False, reasoning="Vague.")}
    )
    findings = check.run(graded)
    assert results(findings) == [("needs_review", "/privacy")]
    assert findings[0].evidence["reasoning"] == "Vague."
