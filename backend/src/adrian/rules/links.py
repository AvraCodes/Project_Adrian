"""
Small helpers about links and addresses that several checks share.

Big picture: C01 asks "can a visitor reach the privacy notice from this page?", C03 asks
"is there a notice link next to this form?" and C11 asks "is this address encrypted?". The
answers rest on the same few rules, kept here so every check applies them identically.
"""

import ipaddress
import re
from urllib.parse import urlsplit

from adrian.scanner.evidence import PageEvidence

# A link counts as "the privacy notice" when its address says so. We only see link
# addresses (not their text), so these words are matched against the URL.
NOTICE_LINK = re.compile(r"privacy|data-?protection|personal-?data|(?<![a-z])dpdp", re.I)

# An address that is the notice itself: /privacy, /privacy-policy.html, /legal/privacy-notice,
# /data-protection/ (but not /blog/privacy-tips).
NOTICE_PAGE = re.compile(
    r"/(privacy([-_]?(policy|notice|statement))?|data[-_]?protection|dpdp)(\.html?|\.php)?/?$",
    re.IGNORECASE,
)

LOOPBACK_HOSTS = {"localhost"}


def is_notice_link(href: str) -> bool:
    """True when `href` looks like a link to a privacy notice or policy."""
    return bool(NOTICE_LINK.search(urlsplit(href).path + "?" + urlsplit(href).query))


def page_links(page: PageEvidence) -> list[str]:
    """Every link we recorded on a page: footer and header links, plus links in its forms."""
    form_links = [href for form in page.forms for href in form.notice_links]
    return page.footer_links + page.header_links + form_links


def same_page(first: str, second: str) -> bool:
    """True when two URLs point at the same page (ignoring #fragments and a trailing /)."""

    def key(url: str) -> tuple[str, str, str]:
        parts = urlsplit(url)
        return parts.netloc.lower(), parts.path.rstrip("/") or "/", parts.query

    return key(first) == key(second)


def is_insecure(url: str) -> bool:
    """True when data sent to `url` would travel unencrypted.

    Plain `http://` is insecure, except to this machine itself (localhost / 127.0.0.1),
    which browsers also treat as secure. That exception only matters for our own test
    sites: real scans can never reach a loopback address (the network guard refuses it).
    """
    parts = urlsplit(url)
    if parts.scheme.lower() != "http":
        return False
    host = (parts.hostname or "").lower()
    if host in LOOPBACK_HOSTS or host.endswith(".localhost"):
        return False
    try:
        return not ipaddress.ip_address(host).is_loopback
    except ValueError:
        return True


def path_of(url: str) -> str:
    """The path part of a URL ("/signup.html"), used in fingerprints so they survive a
    change of host such as www → apex."""
    return urlsplit(url).path or "/"


def form_action_key(action: str, page_url: str) -> str:
    """Where a form sends its data, as a path that is the same on every page it sits on.

    A form with no action of its own posts back to the page it is on (capture records the
    page URL), and a `javascript:` action is handled by a script. Neither says anything about
    *which* form this is, so both give "" and the same footer form matches on every page.
    """
    if not action or action.lower().startswith("javascript:") or same_page(action, page_url):
        return ""
    return path_of(action)


def notice_pages(pages: list[PageEvidence]) -> list[PageEvidence]:
    """The captured pages that are the privacy notice itself.

    Best evidence first: pages linked as a notice from a footer or header (the site's own "Privacy"
    link); else pages linked as one anywhere; else pages whose address merely says
    "privacy". So a blog post at /blog/privacy-tips is never read as the notice when the
    real one was captured.
    """
    footer = [
        href
        for page in pages
        for href in page.footer_links + page.header_links
        if is_notice_link(href)
    ]
    anywhere = [href for page in pages for href in page_links(page) if is_notice_link(href)]
    for links in (footer, anywhere):
        linked = [page for page in pages if any(same_page(page.url, url) for url in links)]
        # When a footer links to both /privacy and /blog/privacy-tips, keep only the page
        # whose address *is* a notice, so an article's text never stands in for the notice.
        exact = [page for page in linked if NOTICE_PAGE.search(urlsplit(page.url).path)]
        if exact or linked:
            return exact or linked
    return [page for page in pages if is_notice_link(page.url)]
