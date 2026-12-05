"""
Is this page really the site, or something standing in front of it?

Big picture: real sites often answer an automated visitor with something other than the
page: "403 Forbidden", "429 slow down", a Cloudflare "Just a moment..." check, an empty
shell, or Chromium's own error page when the connection broke. If we read such a page as
the site, every check would report false gaps ("no privacy notice!") about a page the
owner never wrote. So page capture asks this module about every page it opens. A page
that is not the real site gets a plain `capture_error`, and every check skips it
(`checks/base.checked_pages`).

We never try to get past these walls (CLAUDE.md rule 9). We only notice them and say so.

Input:  the main document's HTTP status, where the browser ended up, the title, the
        visible text and how many links the page has (all from scanner/page_capture.py)
Output: a PageBlock (reason + plain message), or None when the page looks real
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Literal
from urllib.parse import urlsplit

BlockReason = Literal[
    "refused",
    "rate_limited",
    "challenge",
    "not_found",
    "client_error",
    "server_error",
    "load_failed",
    "empty",
]

# Reasons that mean "the site keeps automated visitors out". When the home page, or most
# pages, end like this, the scan gives no score and tells the owner how to let Adrian in.
BOT_WALL_REASONS: frozenset[str] = frozenset({"refused", "rate_limited", "challenge"})

# When a site answers 429 ("slow down"), the crawler and page capture wait as long as it
# asks, but at most RETRY_AFTER_MAX_SECONDS, then try once more. A second 429 ends the
# scan's visits (CLAUDE.md rule 9).
RETRY_AFTER_DEFAULT_SECONDS = 10.0
RETRY_AFTER_MAX_SECONDS = 20.0
# After a site has said "slow down" once, every later request waits at least this long.
SLOWED_DOWN_DELAY_SECONDS = 3.0

# A real page has words or things to use. Below this many visible characters, with no
# links, forms, buttons or inputs at all, the page is an empty shell (e.g. Zepto's
# "202 Accepted" with no body).
EMPTY_TEXT_CHARS = 10

# Bot-check pages are short. Text markers only count on a short page, so an article that
# happens to say "access denied" or "verify you are human" is never mistaken for a wall.
SHORT_PAGE_CHARS = 1_500

# Titles used by common bot-protection services for their check pages.
CHALLENGE_TITLES = re.compile(
    r"^just a moment"  # Cloudflare
    r"|attention required.*cloudflare"  # Cloudflare block page
    r"|pardon our interruption"  # PerimeterX / Distil
    r"|request unsuccessful"  # Imperva / Incapsula
    r"|^access denied$"  # Akamai (also checked for shortness below)
    r"|^are you a (human|robot)",
    re.IGNORECASE,
)

# Sentences those pages show; only trusted on a short page.
CHALLENGE_TEXT = re.compile(
    r"checking (if the site connection is secure|your browser)"
    r"|verify(ing)? (that )?you are (a )?human"
    r"|enable javascript and cookies to continue"
    r"|incapsula incident id"
    r"|you don't have permission to access .* on this server",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class PageBlock:
    """Why a page is not the real site, with a short message for the report."""

    reason: BlockReason
    message: str


def classify_page(
    status: int | None,
    final_url: str,
    title: str | None,
    visible_text: str,
    element_count: int,
) -> PageBlock | None:
    """Return why this page is not the real site, or None when it looks like a real page."""
    # Chromium shows its own page (chrome-error://) when the connection broke, e.g. the
    # HTTP/2 protocol errors some bot shields cause. That page says nothing about the site.
    if not final_url.startswith(("http://", "https://")):
        return PageBlock("load_failed", "The page could not be loaded.")

    # A bot check is looked for first: Cloudflare's arrives as 403 or 503, and a 503 would
    # otherwise read as "the site is broken" rather than "the site keeps bots out".
    text = visible_text.strip()
    short = len(text) <= SHORT_PAGE_CHARS
    title_is_check = bool(CHALLENGE_TITLES.search((title or "").strip()))
    if short and (title_is_check or CHALLENGE_TEXT.search(text)):
        return PageBlock("challenge", "The site showed a bot check instead of the page.")

    by_status = _classify_status(status)
    if by_status is not None:
        return by_status

    if len(text) < EMPTY_TEXT_CHARS and element_count == 0:
        # "202 Accepted" with nothing in it is how some firewalls (AWS WAF, Zepto) hold back
        # a visitor they want to check: a bot check, not a broken page.
        if status == 202:
            return PageBlock("challenge", "The site showed a bot check instead of the page.")
        return PageBlock("empty", "The page showed no content.")
    return None


def classify_unreadable_page(status: int | None, final_url: str) -> PageBlock | None:
    """For a page that froze before we could read it: only its status and address can say
    it was a wall or a broken load rather than a slow page."""
    if not final_url.startswith(("http://", "https://")):
        return PageBlock("load_failed", "The page could not be loaded.")
    return _classify_status(status)


def _classify_status(status: int | None) -> PageBlock | None:
    """Turn an error status into a reason; 2xx and 3xx (and no status at all) pass."""
    if status is None or status < 400:
        return None
    if status in (401, 403, 407):
        return PageBlock("refused", f"The site refused automated visits (HTTP {status}).")
    if status == 429:
        return PageBlock("rate_limited", "The site asked us to slow down (HTTP 429).")
    if status >= 500:
        return PageBlock("server_error", f"The site answered with an error (HTTP {status}).")
    # Only 404 and 410 say "this page doesn't exist"; 408, 451 and the rest are other errors.
    if status in (404, 410):
        return PageBlock("not_found", f"This page doesn't exist (HTTP {status}).")
    return PageBlock("client_error", f"The site answered with an error (HTTP {status}).")


def parse_retry_after(value: str | None, now: datetime | None = None) -> float | None:
    """Read a Retry-After header: seconds ("18") or a date ("Wed, 21 Oct 2026 07:28:00 GMT").

    A date becomes the seconds left until then (0 if it has passed). Junk counts as "not
    given", and the caller then waits its default. Callers cap the wait.
    """
    if value is None:
        return None
    text = value.strip()
    try:
        seconds = float(text)
    except ValueError:
        try:
            when = parsedate_to_datetime(text)
        except (TypeError, ValueError):
            return None
        if when.tzinfo is None:
            return None
        return max(0.0, (when - (now or datetime.now(UTC))).total_seconds())
    return seconds if seconds >= 0 else None


SlowDownAction = Literal["retry", "skip_section", "stop"]


class SlowDownTracker:
    """Decides what to do each time the site answers 429 ("slow down"), per scan.

    - The first 429 anywhere: wait as long as the site asks, retry the page, and keep a
      slower pace from then on.
    - A later 429 on an ordinary section (Shopify throttles `/collections/*` for good):
      skip the rest of that section, but keep visiting the others.
    - A later 429 on an important page (home, legal, contact) or in a second section: the
      site wants us gone, so stop visiting pages altogether.

    Used by both the crawler and page capture, so the whole scan follows one rule.
    """

    def __init__(self) -> None:
        self.waited = False
        self.skipped_sections: set[str] = set()

    def is_skipped(self, url: str) -> bool:
        """True for a URL in a section that kept answering 429."""
        return _section_of(url) in self.skipped_sections

    def on_rate_limited(self, url: str, important: bool) -> SlowDownAction:
        """Record a 429 for `url` and say whether to retry, skip its section, or stop."""
        if not self.waited:
            self.waited = True
            return "retry"
        section = _section_of(url)
        if important or not section or self.skipped_sections:
            return "stop"
        self.skipped_sections.add(section)
        return "skip_section"


def _section_of(url: str) -> str:
    """The first path segment ("collections" for /collections/bags); "" for the home page."""
    path = urlsplit(url).path.strip("/")
    return path.split("/", maxsplit=1)[0].lower() if path else ""
