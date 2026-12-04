"""
C06: saying no is as easy as saying yes.

Big picture: if the site shows a cookie or consent banner, its first screen should offer a
way to refuse next to the "Accept" button. The scanner records each banner's accept-like
and reject-like buttons. A banner with no reject option is reported for a human to
confirm, not as a certain breach: this check stays "interpretive" until the legal basis
for refusing on the first screen is confirmed (DPDP_CHECKS.md, row C06).

Input:  EnrichedSiteEvidence (BannerEvidence on each page)
Output: one site-wide Finding (needs review, or pass)
"""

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
from adrian.scanner.evidence import EnrichedSiteEvidence


@register
class RejectAsEasy:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C06",
        title="Saying no is as easy as saying yes",
        problem_title="No reject option on the cookie banner",
        what_we_check="A consent banner offers a reject option alongside accept.",
        certainty="interpretive",
        severity=Severity.MEDIUM,  # L5 (ADR-0020): no provision covers refusing up front
        legal_basis="Act s.6(1) (by inference)",
        fix_group="consent_banner",
        review_question=(
            "Can a visitor refuse on the banner's first screen as easily as they can accept?"
        ),
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        banner_pages = [page for page in checked_pages(site) if page.banner.detected]
        if not banner_pages:
            return [
                finding_for(
                    self.meta,
                    Result.PASS,
                    summary="We didn't see a consent banner, so there was no reject option to "
                    "compare.",
                    fix="",
                )
            ]

        # The same banner usually appears on every page: report it once, for the whole site.
        without_reject = [page for page in banner_pages if not page.banner.reject_buttons]
        if not without_reject:
            return [
                finding_for(
                    self.meta,
                    Result.PASS,
                    summary="Your consent banner offers a reject option next to accept.",
                    fix="",
                    evidence={"reject_buttons": banner_pages[0].banner.reject_buttons},
                )
            ]
        first = without_reject[0]
        return [
            finding_for(
                self.meta,
                Result.NEEDS_REVIEW,
                summary="Your consent banner offers "
                f"{', '.join(repr(label) for label in first.banner.accept_buttons)} but no "
                f"way to refuse on the same screen. {HUMAN_CONFIRM}",
                fix="Good practice: add a 'Reject all' (or 'Only necessary') button to the first "
                "screen of the banner, as easy to see and click as 'Accept'. The Act doesn't "
                "mention cookie banners, but it says consent must be 'free' and 'unambiguous' "
                "(s.6(1)), and regulators may read a banner with no way to refuse as falling "
                "short of that.",
                evidence={
                    "seen_on": first.url,
                    "accept_buttons": first.banner.accept_buttons,
                    "reasoning": "A consent banner was detected with accept-like buttons and "
                    "no reject-like button in the same container.",
                },
                identity=("no-first-layer-reject",),
            )
        ]
