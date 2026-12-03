"""
Grade the privacy notice and draft a better one (M4 task 4.4).

Big picture: the keyword rules for C02, C07 and C12 can only spot words. Here the main model
reads the notice itself and says which required items are covered, whether it explains how
to withdraw consent and what tracking tools do, with quotes copied from the notice so a
person can check the judgement. Separately, it drafts a notice in Markdown from a summary of
the scan (field labels, trackers, contact found). Only the notice text and that summary are
sent, never other page text (ARCHITECTURE §11).

Input:  the notice text / a scan summary
Output: NoticeAnnotation / Markdown text, or None when AI couldn't help
"""

from pydantic import BaseModel

from adrian.ai.client import AiClient
from adrian.ai.prompts import load
from adrian.scanner.evidence import NoticeAnnotation

# A long notice is a few thousand words; this keeps one scan's input bounded.
MAX_NOTICE_CHARS = 30_000
GRADE_MAX_TOKENS = 8000
DRAFT_MAX_TOKENS = 16000


class _Grade(BaseModel):
    complete: bool
    missing_items: list[str]
    explains_withdrawal: bool
    explains_tracking: bool
    quotes: list[str]
    reasoning: str


class _Draft(BaseModel):
    markdown: str


def grade_notice(ai: AiClient, model: str, notice_text: str) -> NoticeAnnotation | None:
    """The AI's reading of the notice, keeping only quotes that really appear in it."""
    text = notice_text[:MAX_NOTICE_CHARS]
    answer = ai.ask(load("grade_notice"), model, text, _Grade, GRADE_MAX_TOKENS)
    if answer is None:
        return None
    # A "quote" that isn't in the notice would be an invented passage: drop it.
    normalised = " ".join(text.split()).lower()
    quotes = [q for q in answer.quotes if " ".join(q.split()).lower() in normalised]
    return NoticeAnnotation(
        complete=answer.complete,
        missing_items=answer.missing_items,
        explains_withdrawal=answer.explains_withdrawal,
        explains_tracking=answer.explains_tracking,
        quotes=quotes,
        reasoning=answer.reasoning,
    )


def draft_notice(ai: AiClient, model: str, scan_summary: str) -> str | None:
    """A Markdown privacy notice drafted from the scan summary, or None."""
    answer = ai.ask(load("draft_notice"), model, scan_summary, _Draft, DRAFT_MAX_TOKENS)
    return answer.markdown if answer is not None else None
