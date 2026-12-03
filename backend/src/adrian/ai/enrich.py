"""
Stage 2 of a scan: add AI notes to the captured evidence (M4 task 4.5, ADR-0011).

Big picture: capture gives us `SiteEvidence`; checks read `EnrichedSiteEvidence`. In between,
if AI is available, we:
1. label the form fields our keyword rules couldn't place (fast model);
2. grade the privacy notice for C02, C07 and C12 (main model);
3. draft a privacy notice from a short summary of what the scan found (fast model; the
   choice of model and effort per task comes from backend/evals/notice_ai.py).
Each step is independent and guarded: if one fails, it's logged and its notes stay None, and
the checks use their keyword rules for that part. Enrich never fails a scan.

What leaves the machine: the notice text, field labels/placeholders/names, and a summary of
field labels, tracker companies and the privacy contact we found. Never other page text,
cookies, headers or anything a visitor typed (ARCHITECTURE §11).

Input:  SiteEvidence, an AiClient (or None when AI is off), the two model names
Output: Enrichment (the enriched evidence, the drafted notice, whether AI was used)
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass

from adrian.ai.classify_fields import classify_fields
from adrian.ai.client import AiClient
from adrian.ai.notice import draft_notice, grade_notice
from adrian.rules.contact import privacy_contact_in
from adrian.rules.notice import notice_of
from adrian.rules.personal_data import (
    NOT_DATA_INPUT_TYPES,
    field_key,
    is_personal,
    personal_fields,
)
from adrian.scanner.evidence import (
    EnrichedSiteEvidence,
    FieldAnnotation,
    FieldEvidence,
    PageEvidence,
    SiteEvidence,
)
from adrian.scanner.trackers import match_tracker

logger = logging.getLogger("adrian.ai")


@dataclass(frozen=True)
class Enrichment:
    site: EnrichedSiteEvidence
    notice_draft: str | None
    ai_used: bool


def enrich(evidence: SiteEvidence, ai: AiClient | None, model: str, fast_model: str) -> Enrichment:
    """Evidence plus whatever AI notes we could get (none at all when AI is off)."""
    plain = EnrichedSiteEvidence(evidence=evidence)
    pages = [page for page in evidence.pages if page.capture_error is None]
    if ai is None or not ai.enabled or not pages:
        return Enrichment(site=plain, notice_draft=None, ai_used=False)

    fields = _guarded(
        "classify fields", lambda: classify_fields(ai, fast_model, _unclassified(pages))
    )
    notice = notice_of(pages)
    grade = _guarded("grade notice", lambda: grade_notice(ai, model, notice[1])) if notice else None
    draft = _guarded(
        # Drafts run on the fast model: as good on every eval check, ~1/15th the cost.
        "draft notice",
        lambda: draft_notice(ai, fast_model, _scan_summary(evidence, pages, fields)),
    )

    site = EnrichedSiteEvidence(
        evidence=evidence, field_annotations=fields, notice_annotation=grade
    )
    used = any(part is not None for part in (fields, grade, draft))
    return Enrichment(site=site, notice_draft=draft, ai_used=used)


def _guarded[T](step: str, run: Callable[[], T | None]) -> T | None:
    """Run one enrich step; any unexpected error is logged and treated as 'no AI note'."""
    try:
        return run()
    except Exception:
        logger.exception("AI enrich step %r failed; keyword rules will be used", step)
        return None


def _unclassified(pages: list[PageEvidence]) -> list[FieldEvidence]:
    """Data-entry fields the keyword rules couldn't classify, each listed once."""
    seen: set[tuple[str | None, ...]] = set()
    fields = []
    for page in pages:
        for form in page.forms:
            for field in form.fields:
                if (field.input_type or "").lower() in NOT_DATA_INPUT_TYPES or is_personal(field):
                    continue
                identity = (field.name, field.label, field.placeholder, field.input_type)
                if identity not in seen:
                    seen.add(identity)
                    fields.append(field)
    return fields


def _scan_summary(
    evidence: SiteEvidence, pages: list[PageEvidence], ai_fields: list[FieldAnnotation] | None
) -> str:
    """The facts a notice draft needs, as short plain text (no page text).

    Fields the keyword rules recognise are listed, plus any the AI labelled personal data.
    """
    ai_personal = {note.field_name for note in ai_fields or [] if note.is_personal_data}
    labels = sorted(
        {
            field.label or field.placeholder or field.name or field.tag
            for page in pages
            for form in page.forms
            for field in form.fields
            if field in personal_fields(form) or field_key(field) in ai_personal
        }
    )
    trackers = sorted(
        {
            f"{tracker.company} ({tracker.category.replace('_', ' ')})"
            for page in pages
            for request in page.requests
            if (tracker := match_tracker(request.url))
        }
    )
    contact = next((c for page in pages if (c := privacy_contact_in(page.visible_text))), None)
    return "\n".join(
        [
            f"Website: {evidence.origin}",
            f"Personal data collected through forms: {', '.join(labels) or 'none found'}",
            f"Tracking tools seen: {', '.join(trackers) or 'none found'}",
            f"Privacy contact found: {contact or 'none found'}",
        ]
    )
