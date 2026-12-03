"""
C08: a contact for privacy questions is published.

Big picture: visitors need someone to write to about their data: a privacy or grievance
email, a phone number or a form. We search the text of every page we read for an email
address or phone number that sits close to words like "privacy", "grievance" or "data
protection", and we also accept a form whose page or address is about privacy or
grievances (e.g. /privacy-request). Finding one anywhere on the site is enough. This
checks that a contact is *published*, not that anyone answers it.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C08.

Input:  EnrichedSiteEvidence (visible text of each page)
Output: one site-wide Finding (fail or pass)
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
from adrian.checks.links import path_of
from adrian.checks.personal_data import personal_fields
from adrian.scanner.evidence import EnrichedSiteEvidence, PageEvidence

PRIVACY_WORDS = re.compile(
    r"privacy|grievance|data protection|(?<![a-z])dpo(?![a-z])|nodal officer|personal data",
    re.IGNORECASE,
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PHONE = re.compile(r"(\+91[\s-]?)?(?<!\d)[6-9]\d{4}[\s-]?\d{5}(?!\d)")

# A form whose page or address is about privacy requests or grievances.
PRIVACY_ROUTE = re.compile(r"privacy|grievance|data-?(request|rights)|dsar|(?<![a-z])dpo", re.I)

# Wording around a form that makes it a privacy contact ("Privacy or grievance enquiry"),
# not just a general form that links to the notice ("Privacy notice").
PRIVACY_FORM_WORDING = re.compile(
    r"(privacy|grievance|data protection)(\s+(or|and|/)\s+\w+)?\s+"
    r"(enquir|inquir|request|question|complaint|officer|team|contact)",
    re.IGNORECASE,
)

# How close (in characters) a contact must be to the privacy words to count as theirs.
NEARBY_CHARS = 200


@register
class PrivacyContact:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C08",
        title="Contact for privacy questions is published",
        problem_title="No contact for privacy questions",
        what_we_check="A privacy or grievance contact (email, phone or form) is published.",
        certainty="deterministic",
        severity=Severity.HIGH,  # L11 (ADR-0020): the clearest website duty in the law
        legal_basis="Act s.8(9), s.8(10), s.13(1)–(2); Rules r.9",
        fix_group="privacy_notice",
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        for page in checked_pages(site):
            contact = privacy_contact_in(page.visible_text) or _privacy_form_on(page)
            if contact:
                return [
                    finding_for(
                        self.meta,
                        Result.PASS,
                        summary="You publish a contact for privacy questions.",
                        fix="",
                        page_url=page.url,
                        evidence={"contact": contact},
                    )
                ]
        return [
            finding_for(
                self.meta,
                Result.FAIL,
                summary="We couldn't find an email, phone number or form for privacy or "
                "grievance questions on any page we scanned.",
                fix="Publish a privacy contact (for example privacy@yourdomain) on your "
                "privacy notice and contact page, and say it handles grievances too.",
                identity=("no-privacy-contact",),
            )
        ]


def _privacy_form_on(page: PageEvidence) -> str | None:
    """'form at <url>' when the page has a personal-data form for privacy questions."""
    for form in page.forms:
        route = f"{path_of(page.url)} {path_of(form.action)}"
        labelled = PRIVACY_FORM_WORDING.search(form.context_text)
        if personal_fields(form) and (PRIVACY_ROUTE.search(route) or labelled):
            return f"form at {page.url}"
    return None


def privacy_contact_in(text: str) -> str | None:
    """The first email or phone number within NEARBY_CHARS of a privacy word, if any."""
    for word in PRIVACY_WORDS.finditer(text):
        start = max(0, word.start() - NEARBY_CHARS)
        window = text[start : word.end() + NEARBY_CHARS]
        contact = EMAIL.search(window) or PHONE.search(window)
        if contact:
            return contact.group(0)
    return None
