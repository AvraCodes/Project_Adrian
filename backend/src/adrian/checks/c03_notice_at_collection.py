"""
C03: a notice is shown where personal data is collected.

Big picture: when a form asks for personal data (an email, a phone number, a name...), the
visitor should be able to read what happens to it right there: a privacy-notice link
inside the form. The law ties the notice to a request for consent (ADR-0020, L1), so:
- a form that asks for consent (a consent box, a newsletter or subscription) with no notice
  link is a certain gap: fail, critical;
- any other personal-data form without one (an enquiry form) may be covered by a
  "legitimate use" exception, so it is reported for a human to confirm: needs review, high.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C03 (and "C03 'next to the form'").

A notice counts as present when there is a notice link inside the form or in its nearest
container, or that container's text mentions the privacy notice or personal data
(DPDP_CHECKS.md, "C03 'next to the form'").

Input:  EnrichedSiteEvidence (forms, their fields and the links inside them)
Output: one Finding per personal-data form without a notice link (the same form repeated on
        many pages is one finding listing its pages), or one site-wide pass
"""

import re
from dataclasses import dataclass
from typing import ClassVar

from adrian.checks.base import (
    HUMAN_CONFIRM,
    CheckMeta,
    Finding,
    Result,
    Severity,
    checked_pages,
    finding_for,
    pages_evidence,
    register,
)
from adrian.checks.consent_request import asks_for_consent
from adrian.rules.links import is_notice_link
from adrian.rules.personal_data import field_key, field_label, form_signature, personal_fields
from adrian.scanner.evidence import EnrichedSiteEvidence, FieldEvidence, FormEvidence

# Wording next to a form that explains or points to the notice.
NOTICE_WORDING = re.compile(r"privacy (notice|policy)|personal data|data protection", re.I)


def has_notice_nearby(form: FormEvidence) -> bool:
    """A notice link in or next to the form, or explanatory wording around it."""
    links = form.notice_links + form.context_links
    return any(is_notice_link(href) for href in links) or bool(
        NOTICE_WORDING.search(form.context_text)
    )


@dataclass
class _FormGroup:
    """One form (by signature) without a notice, and every page we saw it on."""

    form: FormEvidence
    fields: list[FieldEvidence]
    page_urls: list[str]
    asks_for_consent: bool = False


@register
class NoticeAtCollection:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C03",
        title="Notice shown where data is collected",
        problem_title="No privacy notice where personal data is collected",
        what_we_check="Every form that asks for personal data links to the privacy notice.",
        certainty="deterministic",
        severity=Severity.CRITICAL,
        legal_basis="Act s.5(1)",
        fix_group="forms",
        review_question=(
            "Is this form only used to reply to the person who fills it in? If yes, it can "
            "likely stay as it is; if you also use the data for anything else, add a notice "
            "next to it."
        ),
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        # The same footer form sits on every page. We group forms by signature (where they
        # send data + which personal fields they ask for) and report each group once,
        # listing its pages, so 30 copies of one newsletter box give one finding (QA B8).
        groups: dict[tuple[str, ...], _FormGroup] = {}
        signatures_checked: set[tuple[str, ...]] = set()
        for page in checked_pages(site):
            for form in page.forms:
                fields = personal_fields(form)
                if not fields:
                    continue
                signature = form_signature(form, fields, page.url)
                signatures_checked.add(signature)
                if has_notice_nearby(form):
                    continue
                group = groups.setdefault(signature, _FormGroup(form, fields, []))
                group.page_urls.append(page.url)
                group.asks_for_consent = group.asks_for_consent or asks_for_consent(form)
        if groups:
            return [self._finding(signature, group) for signature, group in groups.items()]
        forms_checked = len(signatures_checked)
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

    def _finding(self, signature: tuple[str, ...], group: _FormGroup) -> Finding:
        """Fail for a consent form; needs review for any other personal-data form."""
        # Summaries name fields as a visitor reads them (label, placeholder, then code name);
        # the evidence keeps the code names, which is what the fingerprint is built from.
        names = sorted(field_key(field) for field in group.fields)
        fields_text = ", ".join(sorted(field_label(field) for field in group.fields))
        pages = pages_evidence(group.page_urls)
        page_count = len(pages["pages"]) + pages["more_pages"]
        where = "A form on this page" if page_count == 1 else f"The same form on {page_count} pages"
        fix = (
            "Inside the form, near the submit button, add one sentence on what you'll use the "
            "data for and a link to your privacy notice."
        )
        evidence = {
            "form_action": group.form.action,
            "personal_fields": names,
            "asks_for_consent": group.asks_for_consent,
            **pages,
        }
        if group.asks_for_consent:
            return finding_for(
                self.meta,
                Result.FAIL,
                summary=f"{where} asks for consent and personal data ({fields_text}) "
                "without a privacy notice next to it.",
                fix=fix,
                page_url=pages["pages"][0],
                evidence=evidence,
                identity=signature,
            )
        return finding_for(
            self.meta,
            Result.NEEDS_REVIEW,
            severity=Severity.HIGH,
            summary=f"{where} asks for personal data ({fields_text}) without a "
            f"privacy notice next to it. If the form is only used to reply to the visitor, "
            f"this may be fine. {HUMAN_CONFIRM}",
            fix=fix,
            page_url=pages["pages"][0],
            evidence={
                **evidence,
                "reasoning": "The notice duty is tied to a consent request (Act s.5(1)); a form "
                "used only to reply to the visitor may rely on s.7(a) instead.",
            },
            identity=signature,
        )
