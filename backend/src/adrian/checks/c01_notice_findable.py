"""
C01: the privacy notice is easy to find.

Big picture: a visitor should be able to reach the privacy notice from every page, usually
through a footer link. We look at the links recorded on each page we managed to read. A
page with no link to the notice fails; if no page links to a notice at all, that's one
site-wide failure; and a notice link that leads to an error page fails too.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C01.

Input:  EnrichedSiteEvidence (pages, their footer and form links, their HTTP status)
Output: one Finding per page without a notice link, or one site-wide pass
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
        title="Privacy notice is easy to find",
        what_we_check="Every page links to a privacy notice that actually opens.",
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
                        Result.FAIL,
                        summary="This page has no link to your privacy notice.",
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
                summary="Every page we scanned links to your privacy notice.",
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
