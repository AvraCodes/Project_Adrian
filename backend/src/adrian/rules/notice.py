"""
Finding the privacy notice among the captured pages, and its text.

Big picture: C02, C07, C12 and C13 read the privacy notice, and the AI enrich stage sends
that same text to be graded. Both use this one function, so they always read the same pages.
"""

from adrian.rules.links import notice_pages
from adrian.scanner.evidence import PageEvidence


def notice_of(pages: list[PageEvidence]) -> tuple[str, str] | None:
    """(url, text) of the privacy notice, or None if we didn't capture one."""
    found = notice_pages(pages)
    if not found:
        return None
    text = " ".join(page.visible_text for page in found)
    return found[0].url, text
