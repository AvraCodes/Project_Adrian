"""
C01: a privacy notice is published.

Big picture: the law asks for privacy information to be published on the website; it does
not require a link on every page (ADR-0020, L2). So:
- no privacy information is published at all (no notice link, no privacy contact, no
  wording about people's rights): fail (high), once for the site;
- privacy information is published but there is no notice page: a low-severity tip;
- the notice link leads to a "not found" page (404/410): fail (high). Other errors (403,
  429, 5xx) are how bot shields answer us, so they never count as a broken link;
- some pages have no link to it: a tip (costs no points, ADR-0021), because a footer link on
  every page is good practice and makes the notice easy to find.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C01.

Input:  EnrichedSiteEvidence (pages, their footer and form links, their HTTP status)
Output: site-wide fail, a broken-link fail, per-page tips, or one site-wide pass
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
from adrian.rules.contact import privacy_contact_in
from adrian.rules.links import is_notice_link, page_links, path_of, same_page
from adrian.scanner.evidence import EnrichedSiteEvidence, PageEvidence

# Answers that prove a page is gone, rather than "we were kept out" (bot shields, limits).
NOT_FOUND_STATUSES = frozenset({404, 410})

# Wording about people's rights over their data, counted as published privacy information.
RIGHTS_WORDING = re.compile(
    r"your rights|right to (access|correct|eras|delete|withdraw)|grievance|data protection board",
    re.IGNORECASE,
)


def _rights_wording(page: PageEvidence) -> str | None:
    match = RIGHTS_WORDING.search(page.visible_text)
    return f"rights wording on {page.url}" if match else None


@register
class NoticeFindable:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C01",
        title="Privacy notice is published",
        problem_title="Privacy notice is missing or hard to find",
        what_we_check="The site publishes a privacy notice that opens, linked from its pages.",
        certainty="deterministic",
        severity=Severity.HIGH,
        legal_basis="Rules r.9, r.14(1) (closest; no rule requires a link on every page)",
        fix_group="privacy_notice",
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        pages = checked_pages(site)
        # Notice links on any page, plus captured pages that are named like a notice (the
        # crawler may have reached /privacy through a link we don't record).
        notice_urls = sorted(
            {href for page in pages for href in page_links(page) if is_notice_link(href)}
            | {page.url for page in pages if is_notice_link(page.url)}
        )

        # No page links to anything that looks like a privacy notice.
        if pages and not notice_urls:
            return [self._no_notice_page(pages)]

        findings = self._broken_notice_links(site, notice_urls)
        findings += self._unopened_notice(site, notice_urls, pages)
        for page in pages:
            # The notice page itself doesn't need to link to itself.
            if any(same_page(page.url, notice) for notice in notice_urls):
                continue
            if not any(is_notice_link(href) for href in page_links(page)):
                findings.append(
                    finding_for(
                        self.meta,
                        Result.TIP,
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

    def _no_notice_page(self, pages: list[PageEvidence]) -> Finding:
        """No notice link: a fail, unless privacy contact or rights wording is published."""
        published = next(
            (
                found
                for page in pages
                if (found := privacy_contact_in(page.visible_text) or _rights_wording(page))
            ),
            None,
        )
        if published:
            return finding_for(
                self.meta,
                Result.TIP,
                severity=Severity.LOW,
                summary="You publish some privacy information, but we found no privacy notice "
                "page to link to.",
                fix="Gather your privacy information in one notice page and link to it from "
                "the footer of every page.",
                evidence={"privacy_information": published},
                identity=("no-notice-page",),
            )
        return finding_for(
            self.meta,
            Result.FAIL,
            summary="We couldn't find a privacy notice, a privacy contact or any information "
            "about people's rights on the pages we scanned.",
            fix="Publish a privacy notice and link to it from the footer of every page.",
            evidence={"pages_scanned": [page.url for page in pages]},
            identity=("no-notice-anywhere",),
        )

    def _broken_notice_links(
        self, site: EnrichedSiteEvidence, notice_urls: list[str]
    ) -> list[Finding]:
        """Notice links whose page answered "not found" (404 or 410).

        Only those prove the link is broken. A 401/403/429 or 5xx is how bot shields and rate
        limits answer automated visitors: the page may be fine for people, so reporting it
        as broken would be a false finding (M9 plan, A1).
        """
        statuses = dict(site.evidence.error_pages)
        statuses.update(
            {page.url: page.http_status for page in site.evidence.pages if page.http_status}
        )
        broken = [
            (url, status)
            for url, status in statuses.items()
            if status in NOT_FOUND_STATUSES
            and any(same_page(url, notice) for notice in notice_urls)
        ]
        return [
            finding_for(
                self.meta,
                Result.FAIL,
                summary=f"Your privacy notice link leads to a 'page not found' page "
                f"(error {status}).",
                fix="Fix the link, or restore the privacy notice page.",
                page_url=url,
                evidence={"http_status": status},
                identity=("broken-notice", path_of(url)),
            )
            for url, status in broken
        ]

    def _unopened_notice(
        self, site: EnrichedSiteEvidence, notice_urls: list[str], pages: list[PageEvidence]
    ) -> list[Finding]:
        """A tip when every notice link we tried answered with a wall or an error.

        A 403, 429 or 5xx doesn't prove the link is broken for people, so it is not a fail;
        but we couldn't open the notice, so the check must not pass either.
        """
        if any(same_page(page.url, notice) for page in pages for notice in notice_urls):
            return []
        statuses = dict(site.evidence.error_pages)
        statuses.update(
            {page.url: page.http_status for page in site.evidence.pages if page.http_status}
        )
        # A notice page we captured but couldn't read (a bot check answers 200) counts too.
        unreadable = {
            page.url: page.http_status or 0
            for page in site.evidence.pages
            if page.capture_error is not None
        }
        unopened = sorted(
            (url, status)
            for url, status in {**statuses, **unreadable}.items()
            if (url in unreadable or status >= 400)
            and status not in NOT_FOUND_STATUSES
            and any(same_page(url, notice) for notice in notice_urls)
        )
        if not unopened:
            return []
        url, status = unopened[0]
        why = f"error {status}" if status >= 400 else "it showed a bot check or didn't load"
        return [
            finding_for(
                self.meta,
                Result.TIP,
                severity=Severity.LOW,
                summary=f"We found a link to your privacy notice, but the page didn't open for "
                f"us ({why}), so we couldn't confirm it works.",
                fix="Open the link yourself. If visitors see the notice, nothing to fix; if "
                "not, restore the page.",
                page_url=url,
                evidence={"http_status": status},
                identity=("notice-not-opened", path_of(url)),
            )
        ]
