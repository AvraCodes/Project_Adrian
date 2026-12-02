"""
C01: a privacy notice is published.

Big picture: the law asks for privacy information to be published on the website; it does
not require a link on every page (ADR-0020, L2). So:
- no page links to a privacy notice at all: fail (high), once for the site;
- the notice link leads to an error page: fail (high);
- some pages have no link to it: a low-severity tip (needs review), because a footer link on
  every page is good practice and makes the notice easy to find.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C01.

Input:  EnrichedSiteEvidence (pages, their footer and form links, their HTTP status)
Output: site-wide fail, a broken-link fail, per-page tips, or one site-wide pass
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
from adrian.checks.links import is_notice_link, page_links, path_of, same_page
from adrian.scanner.evidence import EnrichedSiteEvidence


@register
class NoticeFindable:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C01",
        title="Privacy notice is published",
        what_we_check="The site publishes a privacy notice that opens, linked from its pages.",
        certainty="deterministic",
        severity=Severity.HIGH,
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        pages = checked_pages(site)
        notice_urls = sorted(
            {href for page in pages for href in page_links(page) if is_notice_link(href)}
        )

        # No page links to anything that looks like a privacy notice.
        if pages and not notice_urls:
            return [
                finding_for(
                    self.meta,
                    Result.FAIL,
                    summary="We couldn't find a link to a privacy notice on any page we scanned.",
                    fix="Publish a privacy notice and link to it from the footer of every page.",
                    evidence={"pages_scanned": [page.url for page in pages]},
                    identity=("no-notice-anywhere",),
                )
            ]

        findings = self._broken_notice_links(site, notice_urls)
        for page in pages:
            # The notice page itself doesn't need to link to itself.
            if any(same_page(page.url, notice) for notice in notice_urls):
                continue
            if not any(is_notice_link(href) for href in page_links(page)):
                findings.append(
                    finding_for(
                        self.meta,
                        Result.NEEDS_REVIEW,
                        severity=Severity.LOW,
                        summary="Good practice: this page has no link to your privacy notice. "
                        "The law doesn't require one on every page, but visitors look for it "
                        "in the footer.",
                        fix="Add a 'Privacy notice' link to this page, ideally in a footer "
                        "shared by every page.",
                        page_url=page.url,
                        evidence={"links_on_page": page_links(page)},
                        identity=("missing-link",),
                    )
                )

        if findings:
            return findings
        return [
            finding_for(
                self.meta,
                Result.PASS,
                summary="Your privacy notice is published and every page we scanned links to it.",
                fix="",
                evidence={"notice_links": notice_urls},
            )
        ]

    def _broken_notice_links(
        self, site: EnrichedSiteEvidence, notice_urls: list[str]
    ) -> list[Finding]:
        """Notice links whose page we captured and that answered with an error."""
        broken_pages = [
            page
            for page in site.evidence.pages
            if page.http_status is not None
            and page.http_status >= 400
            and any(same_page(page.url, notice) for notice in notice_urls)
        ]
        return [
            finding_for(
                self.meta,
                Result.FAIL,
                summary=f"Your privacy notice link leads to an error page "
                f"(HTTP {page.http_status}).",
                fix="Fix the link, or restore the privacy notice page.",
                page_url=page.url,
                evidence={"http_status": page.http_status},
                identity=("broken-notice", path_of(page.url)),
            )
            for page in broken_pages
        ]
