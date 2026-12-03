"""
C07: there is a way to withdraw consent.

Big picture: people who said yes must be able to change their mind, and be told how. This
only applies where the site asks for consent (a consent box, a newsletter or subscription,
or a consent banner). We then read every page we captured for wording about withdrawing
consent, unsubscribing or opting out, ignoring negations ("you cannot withdraw"). If we
find none, a human should confirm, because the instructions might sit somewhere we
didn't scan.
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
from adrian.checks.consent_request import asks_for_consent
from adrian.rules.notice import notice_of
from adrian.scanner.evidence import EnrichedSiteEvidence, NoticeAnnotation, PageEvidence

WITHDRAWAL_WORDS = re.compile(
    r"withdraw|revoke|opt[- ]?out|unsubscribe|change your (mind|consent|choices)", re.IGNORECASE
)
# "You cannot withdraw", "not possible to opt out": the opposite of instructions.
NEGATION_BEFORE = re.compile(
    r"(cannot|can't|can not|unable to|not|no|never)\W+(\w+\W+){0,2}$", re.IGNORECASE
)
# A way to actually do it, near the wording: an email, a link, settings, a form or contact.
ROUTE = re.compile(
    r"@|settings|account|unsubscribe link|link|form|contact|email|write to|click|preferences",
    re.IGNORECASE,
)
ROUTE_WINDOW_CHARS = 150


def _withdrawal_wording(text: str) -> str | None:
    """The first withdrawal wording that isn't negated, if any."""
    for match in WITHDRAWAL_WORDS.finditer(text):
        if NEGATION_BEFORE.search(text[max(0, match.start() - 40) : match.start()]):
            continue
        # "You can withdraw consent" alone isn't instructions: it must say how.
        nearby = text[max(0, match.start() - ROUTE_WINDOW_CHARS) : match.end() + ROUTE_WINDOW_CHARS]
        route = ROUTE.search(nearby.replace(match.group(0), " "))
        if route:
            return match.group(0)
    return None


@register
class WithdrawConsent:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C07",
        title="A way to withdraw consent",
        problem_title="No clear way to withdraw consent",
        what_we_check="The site explains how to withdraw consent, with a link, email or form.",
        certainty="interpretive",
        severity=Severity.HIGH,
        legal_basis="Act s.6(4), s.5(1)(ii); Rules r.3(c)(i)",
        fix_group="privacy_notice",
        review_question=(
            "Does your site tell people how to withdraw consent, and is it as easy as giving it?"
        ),
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        pages = checked_pages(site)
        asks = any(page.banner.detected for page in pages) or any(
            asks_for_consent(form) for page in pages for form in page.forms
        )
        if not asks:
            return [
                finding_for(
                    self.meta,
                    Result.PASS,
                    summary="We didn't see the site ask for consent, so there was nothing to "
                    "withdraw.",
                    fix="",
                )
            ]
        notice = notice_of(pages)
        # From M4 the AI reads the notice itself; its verdict wins over keywords, but only
        # ever as a pass or a "needs review" (ADR-0005).
        annotation = site.notice_annotation
        if notice and annotation is not None and annotation.explains_withdrawal is not None:
            # The AI only read the notice: a route published elsewhere (a settings or
            # newsletter page) still counts, so look there before agreeing with a "no".
            elsewhere = [page for page in pages if page.url != notice[0]]
            if annotation.explains_withdrawal or not _route_on(elsewhere):
                return [self._from_ai(notice[0], annotation)]
        for page in pages:
            wording = _withdrawal_wording(page.visible_text)
            if wording:
                return [
                    finding_for(
                        self.meta,
                        Result.PASS,
                        summary="Your site explains how to withdraw consent.",
                        fix="",
                        page_url=page.url,
                        evidence={"wording_found": wording},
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

    def _from_ai(self, notice_url: str, annotation: NoticeAnnotation) -> Finding:
        """The AI notice reader's verdict on withdrawal, with its quotes as evidence."""
        # Each notice check states its own point; the AI's overall reading is on C02.
        evidence = {
            "reasoning": "The AI notice reader found the notice "
            + ("explains" if annotation.explains_withdrawal else "doesn't explain")
            + " how to withdraw consent.",
            "quotes": annotation.quotes,
        }
        if annotation.explains_withdrawal:
            return finding_for(
                self.meta,
                Result.PASS,
                summary="Your privacy notice explains how to withdraw consent.",
                fix="",
                page_url=notice_url,
                evidence=evidence,
            )
        return finding_for(
            self.meta,
            Result.NEEDS_REVIEW,
            summary="Your privacy notice doesn't seem to say how to withdraw consent. "
            f"{HUMAN_CONFIRM}",
            fix="In your privacy notice, say how people withdraw consent (for example a settings "
            "page, an unsubscribe link or an email address) and make it as easy as giving it.",
            page_url=notice_url,
            evidence=evidence,
            identity=("no-withdrawal-route",),
        )


def _route_on(pages: list[PageEvidence]) -> bool:
    """True when one of these pages explains how to withdraw consent (keyword rule)."""
    return any(_withdrawal_wording(page.visible_text) for page in pages)
