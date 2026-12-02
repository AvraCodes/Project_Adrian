"""
C10: the site only asks for the data it needs.

Big picture: government and bank identifiers (Aadhaar, PAN, bank account, IFSC, passport)
are the most sensitive things a form can ask for. When a form asks for one, the page
should say why it's needed. We flag such fields unless a sentence on the page mentions
the identifier together with a reason ("to verify", "for KYC", "required for invoices").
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
from adrian.checks.personal_data import SENSITIVE_ID_WORDS, field_key, is_sensitive_id
from adrian.scanner.evidence import EnrichedSiteEvidence

PURPOSE_WORDS = re.compile(
    r"because|so that|in order to|purpose|required (for|by)|to verify|verification|kyc"
    r"|for (invoic|billing|tax|payment|refund|delivery)|we (need|use)",
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r"[.!?]\s")


def _reason_given(text: str) -> bool:
    """True when one sentence names a sensitive identifier and gives a reason for it."""
    return any(
        SENSITIVE_ID_WORDS.search(sentence) and PURPOSE_WORDS.search(sentence)
        for sentence in SENTENCE_END.split(text)
    )


@register
class DataMinimisation:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C10",
        title="Only asks for data it needs",
        what_we_check="Forms asking for Aadhaar, PAN or bank details say why they need them.",
        certainty="interpretive",
        severity=Severity.MEDIUM,
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        findings = []
        for page in checked_pages(site):
            if _reason_given(page.visible_text):
                continue
            for form in page.forms:
                for field in form.fields:
                    if not is_sensitive_id(field):
                        continue
                    label = field.label or field_key(field)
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
                                "reasoning": "A government or bank identifier is collected and "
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
