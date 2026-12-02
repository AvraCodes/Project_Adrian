"""
C04: consent boxes are not pre-ticked.

Big picture: consent has to be something the visitor actively gives. A "send me offers"
or "I agree" box that is already ticked when the page loads means the site decided for
them. We look at every checkbox's state as the page arrived (before anyone touched it),
and flag the ticked ones whose wording is about consent, marketing or sharing data.
Pre-ticked boxes about something else ("remember me") are left alone.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C04.

Input:  EnrichedSiteEvidence (form fields with `default_checked`)
Output: one Finding per pre-ticked consent box, or one site-wide pass
"""

import re
from typing import ClassVar

from adrian.checks.base import (
    CheckMeta,
    Finding,
    Result,
    Severity,
    checked_pages,
    finding_for,
    register,
)
from adrian.checks.personal_data import describe, field_key
from adrian.scanner.evidence import EnrichedSiteEvidence

# Wording that makes a checkbox a consent choice.
CONSENT_WORDS = re.compile(
    r"consent|agree|accept|marketing|newsletter|offer|update|promot|subscri|communicat"
    r"|whatsapp|sms|notif|partner|shar(e|ing)|terms|personali[sz]|advert",
    re.IGNORECASE,
)


@register
class NoPretickedConsent:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C04",
        title="Consent boxes are not pre-ticked",
        what_we_check="No consent or marketing checkbox is already ticked when the page loads.",
        certainty="deterministic",
        severity=Severity.CRITICAL,
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        findings = []
        for page in checked_pages(site):
            for form in page.forms:
                for field in form.fields:
                    if field.input_type != "checkbox" or not field.default_checked:
                        continue
                    if not CONSENT_WORDS.search(describe(field)):
                        continue
                    label = field.label or field_key(field)
                    findings.append(
                        finding_for(
                            self.meta,
                            Result.FAIL,
                            summary=f"The box “{label}” is already ticked when the "
                            "page loads, so the visitor never actively agrees.",
                            fix="Leave this box unticked by default and let visitors tick it "
                            "themselves.",
                            page_url=page.url,
                            evidence={"field": field_key(field), "label": field.label},
                            identity=(field_key(field),),
                        )
                    )
        return findings or [
            finding_for(
                self.meta,
                Result.PASS,
                summary="No consent or marketing box was ticked in advance.",
                fix="",
            )
        ]
