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
from adrian.checks.consent_request import is_consent_box
from adrian.rules.personal_data import field_key, field_label
from adrian.scanner.evidence import EnrichedSiteEvidence


@register
class NoPretickedConsent:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C04",
        title="Consent boxes are not pre-ticked",
        problem_title="A consent box is pre-ticked",
        what_we_check="No consent or marketing checkbox is already ticked when the page loads.",
        certainty="deterministic",
        severity=Severity.CRITICAL,
        legal_basis="Act s.6(1)",
        fix_group="forms",
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        findings = []
        for page in checked_pages(site):
            for form in page.forms:
                for field in form.fields:
                    if not (field.default_checked and is_consent_box(field)):
                        continue
                    label = field_label(field)  # label, then placeholder, then name (QA B17)
                    findings.append(
                        finding_for(
                            self.meta,
                            Result.FAIL,
                            summary=f"The box “{label}” is already ticked when the "
                            "page loads, so the visitor never actively agrees. The Act asks "
                            "for consent by a clear action, and a box ticked in advance is "
                            "unlikely to count.",
                            fix="Leave this box unticked by default and let visitors tick it "
                            "themselves.",
                            page_url=page.url,
                            evidence={"field": field_key(field), "label": field.label},
                            # name + label: two "marketing[]" boxes with different
                            # labels are two different problems.
                            identity=(field_key(field), field.label or ""),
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
