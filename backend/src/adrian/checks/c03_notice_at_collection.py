"""
C03: a notice is shown where personal data is collected.

Big picture: when a form asks for personal data (an email, a phone number, a name...), the
visitor should be able to read what happens to it right there: a privacy-notice link
inside the form. We check every form we captured that collects personal data.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C03 (and "C03 'next to the form'").

Limitation: we see the links inside a form, not the text around it, so a form explained
only in nearby prose (without a link) is reported. The fix (add a link) is cheap and right
either way.

Input:  EnrichedSiteEvidence (forms, their fields and the links inside them)
Output: one Finding per personal-data form without a notice link, or one site-wide pass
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
from adrian.checks.links import is_notice_link, path_of
from adrian.checks.personal_data import field_key, personal_fields
from adrian.scanner.evidence import EnrichedSiteEvidence


@register
class NoticeAtCollection:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C03",
        title="Notice shown where data is collected",
        what_we_check="Every form that asks for personal data links to the privacy notice.",
        certainty="deterministic",
        severity=Severity.CRITICAL,
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        findings = []
        forms_checked = 0
        for page in checked_pages(site):
            for form in page.forms:
                fields = personal_fields(form)
                if not fields:
                    continue
                forms_checked += 1
                if any(is_notice_link(href) for href in form.notice_links):
                    continue
                names = sorted(field_key(field) for field in fields)
                findings.append(
                    finding_for(
                        self.meta,
                        Result.FAIL,
                        summary=f"A form on this page asks for personal data "
                        f"({', '.join(names)}) without a privacy notice next to it.",
                        fix="Inside the form, near the submit button, add one sentence on what "
                        "you'll use the data for and a link to your privacy notice.",
                        page_url=page.url,
                        evidence={"form_action": form.action, "personal_fields": names},
                        identity=(path_of(form.action), *names),
                    )
                )
        if findings:
            return findings
        return [
            finding_for(
                self.meta,
                Result.PASS,
                summary=f"All {forms_checked} forms that ask for personal data link to the "
                "privacy notice."
                if forms_checked
                else "We didn't find any forms asking for personal data.",
                fix="",
                evidence={"forms_checked": forms_checked},
            )
        ]
