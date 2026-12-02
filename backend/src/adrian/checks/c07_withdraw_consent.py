"""
C07: there is a way to withdraw consent.

Big picture: people who said yes must be able to change their mind, and be told how. We
read the privacy notice (and, if needed, every other page we captured) for wording about
withdrawing consent, unsubscribing or opting out. If we find none, a human should confirm,
because the instructions might sit somewhere we didn't scan.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C07.

Input:  EnrichedSiteEvidence (notice text and the text of every page)
Output: one Finding (needs review, or pass)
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
from adrian.checks.notice_text import notice_of
from adrian.scanner.evidence import EnrichedSiteEvidence

WITHDRAWAL_WORDS = re.compile(
    r"withdraw|revoke|opt[- ]?out|unsubscribe|change your (mind|consent|choices)", re.IGNORECASE
)


@register
class WithdrawConsent:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C07",
        title="A way to withdraw consent",
        what_we_check="The site explains how to withdraw consent, with a link, email or form.",
        certainty="interpretive",
        severity=Severity.HIGH,
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        pages = checked_pages(site)
        notice = notice_of(pages)
        for page in pages:
            match = WITHDRAWAL_WORDS.search(page.visible_text)
            if match:
                return [
                    finding_for(
                        self.meta,
                        Result.PASS,
                        summary="Your site explains how to withdraw consent.",
                        fix="",
                        page_url=page.url,
                        evidence={"wording_found": match.group(0)},
                    )
                ]
        return [
            finding_for(
                self.meta,
                Result.NEEDS_REVIEW,
                summary="We couldn't find any explanation of how to withdraw consent "
                f"(unsubscribe, opt out, withdraw). {HUMAN_CONFIRM}",
                fix="In your privacy notice, say how people withdraw consent (for example a "
                "settings page, an unsubscribe link or an email address) and make it as easy "
                "as giving it.",
                page_url=notice[0] if notice else None,
                evidence={
                    "reasoning": "Keyword check (AI off): no withdrawal wording on any "
                    "page we read."
                },
                identity=("no-withdrawal-route",),
            )
        ]
