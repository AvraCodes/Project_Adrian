"""
A page at a glance: what we saw on one page, for the live scan view.

Big picture: while a scan runs, the web app polls every 2 seconds and shows one short note
per page read so far ("2 forms, 7 fields, Meta loaded before any click"). The worker
computes the note once, when it saves the page, and stores it in `pages.glance`, so the API
never has to read the large evidence column during a run. These are observations, not
verdicts: whether something is a problem is decided later by the checks.

Input:  PageEvidence (scanner/evidence.py), as captured before any click
Output: a small dict stored in pages.glance; the API adds the masked path and title
"""

from typing import Any

from adrian.rules.links import is_notice_link, page_links
from adrian.scanner.evidence import FieldEvidence, PageEvidence
from adrian.scanner.trackers import match_tracker

# Buttons and hidden inputs are part of a form but ask the visitor nothing.
NOT_A_QUESTION_TYPES = {"hidden", "submit", "button", "reset", "image"}

# The note stays one line on screen: at most this many tracker names per page.
TRACKERS_SHOWN = 5


def page_glance(page: PageEvidence) -> dict[str, Any]:
    """Counts and flags describing one captured page, safe to show while the scan runs."""
    # A walled or broken page tells us nothing reliable, so we only say it was blocked.
    if page.capture_error:
        return {
            "forms": 0,
            "fields": 0,
            "trackers": [],
            "cookies": 0,
            "cookie_banner": False,
            "notice_link": False,
            "blocked": True,
        }

    # Only forms that ask for something count ("Search" with a lone button does not).
    question_counts = [len(_questions(form.fields)) for form in page.forms]
    asking = [count for count in question_counts if count]

    # Every recorded request happened before any click; one name per tracking company.
    trackers: list[str] = []
    for request in page.requests:
        tracker = match_tracker(request.url)
        if tracker and tracker.company not in trackers:
            trackers.append(tracker.company)

    return {
        "forms": len(asking),
        "fields": sum(asking),
        "trackers": trackers[:TRACKERS_SHOWN],
        "cookies": len(page.cookies),
        "cookie_banner": page.banner.detected,
        "notice_link": any(is_notice_link(href) for href in page_links(page)),
        "blocked": False,
    }


def _questions(fields: list[FieldEvidence]) -> list[FieldEvidence]:
    """The fields a visitor can fill in or tick, leaving out buttons and hidden inputs."""
    return [
        field for field in fields if (field.input_type or "").lower() not in NOT_A_QUESTION_TYPES
    ]
