"""
C12: the privacy notice explains tracking.

Big picture: when trackers run on the site, the notice should tell visitors that tracking
happens, what it collects and why. Naming each company isn't required (ADR-0020, L7). From
M4 the AI reads the notice; until then a keyword check looks for wording about cookies,
tracking, pixels, analytics or advertising. Missing wording is reported, at low severity,
for a human to confirm.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C12.

Input:  EnrichedSiteEvidence (requests before consent; notice text)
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
from adrian.checks.notice_text import notice_not_found
from adrian.rules.notice import notice_of
from adrian.scanner.evidence import EnrichedSiteEvidence
from adrian.scanner.trackers import match_tracker

# Wording that is specifically about tracking. Not bare "track" ("track your order") or
# "measure" ("security measures").
TRACKING_WORDS = re.compile(
    r"cookie|tracking|tracker|pixel|analytic|advertis|remarketing|retargeting"
    r"|third[- ]party (cookie|tool|service|script)",
    re.IGNORECASE,
)


@register
class TrackingExplained:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C12",
        title="Notice explains tracking",
        problem_title="Privacy notice doesn't explain tracking",
        what_we_check="When trackers run, the notice says what they collect and why.",
        certainty="interpretive",
        severity=Severity.LOW,  # L7 (ADR-0020): naming companies isn't required
        legal_basis="Act s.5(1)(i); Rules r.3(b)",
        fix_group="privacy_notice",
        review_question=(
            "Does your privacy notice explain what your tracking tools collect and why?"
        ),
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        pages = checked_pages(site)
        companies = sorted(
            {
                tracker.company
                for page in pages
                for request in page.requests
                # Same requests as C05: made while the page loaded, not after our scroll.
                if request.phase == "load" and (tracker := match_tracker(request.url))
            }
        )
        if not companies:
            return [
                finding_for(
                    self.meta,
                    Result.PASS,
                    summary="We didn't detect trackers, so there was no tracking to explain.",
                    fix="",
                )
            ]

        notice = notice_of(pages)
        if notice is None:
            return [notice_not_found(self.meta)]
        url, text = notice
        # From M4 the AI reads the notice; its verdict wins over keywords (pass or review only).
        annotation = site.notice_annotation
        if annotation is not None and annotation.explains_tracking is not None:
            explained = annotation.explains_tracking
            evidence = {
                "trackers": companies,
                # Its own point; the AI's overall reading of the notice is on C02.
                "reasoning": "The AI notice reader found the notice "
                + ("explains" if annotation.explains_tracking else "doesn't clearly explain")
                + " what the tracking tools collect and why.",
                "quotes": annotation.quotes,
            }
        else:
            explained = bool(TRACKING_WORDS.search(text))
            evidence = {"trackers": companies}
        if explained:
            return [
                finding_for(
                    self.meta,
                    Result.PASS,
                    summary="Your privacy notice explains the tracking on your site.",
                    fix="",
                    page_url=url,
                    evidence=evidence,
                )
            ]
        return [
            finding_for(
                self.meta,
                Result.NEEDS_REVIEW,
                summary=f"Trackers run on your site ({', '.join(companies)}), but your privacy "
                + (
                    "notice doesn't clearly explain what they collect and why. "
                    if "reasoning" in evidence
                    else "notice doesn't seem to mention tracking. "
                )
                + HUMAN_CONFIRM,
                fix="Add a short section on cookies and tracking: what these tools collect, "
                "what you use it for, and how to refuse it.",
                page_url=url,
                evidence=evidence
                | {
                    "reasoning": evidence.get("reasoning")
                    or (
                        "The AI notice reader judged the tracking explanation inadequate."
                        if "reasoning" in evidence
                        else "Keyword check (AI off): no wording about cookies, tracking, "
                        "pixels, analytics or advertising in the notice."
                    )
                },
                identity=("tracking-not-explained",),
            )
        ]
