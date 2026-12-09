"""
C05: trackers load before consent.

Big picture: the scanner records every request a page made before anyone clicked
anything. We compare each one with our list of known tracking companies
(scanner/tracker_domains.toml). A tracker that loaded before consent is reported once per
company, for a human to confirm, because some tools may fall under a legitimate-use
exception and the regulator's position isn't settled. Advertising and session-replay
trackers are high severity; analytics and tag managers medium.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C05.

Input:  EnrichedSiteEvidence (requests made before consent, per page)
Output: one Finding per tracking company (needs review), or one site-wide pass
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
from adrian.scanner.trackers import TrackerInfo, match_tracker

HIGH_RISK_CATEGORIES = {"advertising", "session_replay"}


@register
class TrackersBeforeConsent:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C05",
        title="No trackers before consent",
        problem_title="Trackers load before consent",
        what_we_check="Known advertising and analytics trackers don't run before the visitor "
        "chooses.",
        certainty="interpretive",
        severity=Severity.HIGH,
        legal_basis="Act s.4(1), s.6(1), s.7, s.2(t)",
        fix_group="consent_banner",
        review_question=(
            "Is this tool needed just to make your site work (not for ads or analytics)? If "
            "not, load it only after the visitor agrees."
        ),
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        # First page and request URL where each company's tracker was seen.
        seen: dict[str, tuple[TrackerInfo, str, str]] = {}
        for page in checked_pages(site):
            for request in page.requests:
                # Only requests made while the page loaded: one fired by our scrolling is
                # not "before consent" in the sense this check reports (M9 C1).
                if request.phase != "load":
                    continue
                tracker = match_tracker(request.url)
                if tracker and tracker.company not in seen:
                    seen[tracker.company] = (tracker, page.url, request.url)

        if not seen:
            return [
                finding_for(
                    self.meta,
                    Result.PASS,
                    summary="No known trackers loaded before the visitor made a choice.",
                    fix="",
                )
            ]
        return [
            finding_for(
                self.meta,
                Result.NEEDS_REVIEW,
                severity=Severity.HIGH
                if tracker.category in HIGH_RISK_CATEGORIES
                else Severity.MEDIUM,
                summary=f"{tracker.company} ({tracker.category.replace('_', ' ')}) loaded before "
                f"the visitor agreed to anything. {HUMAN_CONFIRM}",
                fix=f"Load {tracker.company} only after the visitor clicks Accept in your cookie "
                "banner. Most cookie-banner apps can hold it back until then.",
                page_url=page_url,
                evidence={
                    "company": tracker.company,
                    "category": tracker.category,
                    "request_url": request_url,
                    "reasoning": f"A request to {tracker.domain}, a known {tracker.category} "
                    "domain, was made before any click on the page.",
                },
                identity=(tracker.company,),
            )
            for tracker, page_url, request_url in seen.values()
        ]
