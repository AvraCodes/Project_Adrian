"""
C10: the site only asks for the data it needs.

Big picture: government and bank identifiers (Aadhaar, PAN, bank account, IFSC, passport)
are the most sensitive things a form can ask for. When a form asks for one, the page
should say why it's needed. We flag each such field unless a sentence on the page names
that same identifier together with a reason ("to verify", "for KYC", "required for
invoices"); a reason given for Aadhaar doesn't cover a bank-account field. From M4, an
identifier the keyword rules don't know but the AI flags (e.g. "Voter ID") is checked too.
Whether the data is truly necessary is a judgement, so this is always for a human to confirm.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C10.

Input:  EnrichedSiteEvidence (form fields and page text)
Output: one Finding per sensitive field without a stated reason (needs review), or a pass
"""

import re
from typing import ClassVar

from adrian.checks.base import (
    HUMAN_CONFIRM,
    CheckMeta,
    Finding,
    Result,
    Severity,
    checked_pages,
    finding_for,
    register,
)
from adrian.rules.personal_data import describe, field_key, field_label, is_sensitive_id
from adrian.scanner.evidence import EnrichedSiteEvidence

PURPOSE_WORDS = re.compile(
    r"because|so that|in order to|purpose|required (for|by)|to verify|verification|kyc"
    r"|for (invoic|billing|tax|payment|refund|delivery)|we (need|use)",
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r"[.!?]\s")


# Kinds of identifier. A reason must name the same kind as the field it explains.
ID_KINDS = {
    "Aadhaar": re.compile(r"aadhaa?r", re.I),
    "PAN": re.compile(r"(?<![a-z])pan(?![a-z])", re.I),
    "bank details": re.compile(r"bank|ifsc|account", re.I),
    "GSTIN": re.compile(r"gstin|(?<![a-z])gst(?![a-z])", re.I),
    "passport": re.compile(r"passport", re.I),
}


def _kind_of(text: str) -> re.Pattern[str] | None:
    """The identifier kind a field asks for (by its name, label, placeholder or id)."""
    return next((pattern for pattern in ID_KINDS.values() if pattern.search(text)), None)


def _reason_given(text: str, kind: re.Pattern[str]) -> bool:
    """True when one sentence names this kind of identifier and gives a reason for it."""
    return any(
        kind.search(sentence) and PURPOSE_WORDS.search(sentence)
        for sentence in SENTENCE_END.split(text)
    )


@register
class DataMinimisation:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C10",
        title="Only asks for data it needs",
        problem_title="Asks for sensitive IDs without saying why",
        what_we_check="Forms asking for Aadhaar, PAN or bank details say why they need them.",
        certainty="interpretive",
        severity=Severity.MEDIUM,
        legal_basis="Act s.6(1), s.5(1)(i); Rules r.3(b)",
        fix_group="forms",
        review_question=(
            "Do you really need this ID for this form? If yes, say why next to the field; "
            "if not, remove it."
        ),
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        findings = []
        # Fields the AI (M4) flagged as identifiers our keyword rules don't know, by field key.
        ai_flagged = {
            note.field_name: note for note in site.field_annotations or [] if note.is_sensitive_id
        }
        for page in checked_pages(site):
            for form in page.forms:
                for field in form.fields:
                    note = None if is_sensitive_id(field) else ai_flagged.get(field_key(field))
                    if not is_sensitive_id(field) and note is None:
                        continue
                    kind = _kind_of(describe(field))
                    if kind is None and note is not None and field.label:
                        # Unknown to our rules ("EPIC number"): a reason must name its label.
                        kind = re.compile(re.escape(field.label), re.IGNORECASE)
                    if kind is not None and _reason_given(page.visible_text, kind):
                        continue
                    label = field_label(field)  # label, then placeholder, then name (QA B17)
                    findings.append(
                        finding_for(
                            self.meta,
                            Result.NEEDS_REVIEW,
                            summary=f"This form asks for “{label}” without saying why "
                            f"it's needed. {HUMAN_CONFIRM}",
                            fix="Ask for this only if you truly need it, and say why right next "
                            "to the field (for example, 'We need your PAN for GST invoices').",
                            page_url=page.url,
                            evidence={
                                "field": field_key(field),
                                "label": field.label,
                                "reasoning": (note.reasoning if note else None)
                                or "A government or bank identifier is collected and "
                                "no sentence on the page gives a reason for it.",
                            },
                            identity=(field_key(field),),
                        )
                    )
        return findings or [
            finding_for(
                self.meta,
                Result.PASS,
                summary="No form asks for Aadhaar, PAN or bank details without a reason.",
                fix="",
            )
        ]
