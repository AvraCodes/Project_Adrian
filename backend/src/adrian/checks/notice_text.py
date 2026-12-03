"""
The privacy notice's text, and the "we couldn't read it" finding, shared by notice checks.

Big picture: C02 (notice contents), C07 (how to withdraw), C12 (trackers disclosed) and C13
(Indian languages) all read the privacy notice. This finds the notice among the pages we
captured and gives back its text. When there's no notice page to read, each of those
checks reports the same honest "we couldn't check" result instead of guessing.
"""

from adrian.checks.base import HUMAN_CONFIRM, CheckMeta, Finding, Result, finding_for


def notice_not_found(meta: CheckMeta) -> Finding:
    """The result when there was no notice page to read (C01 reports the missing link)."""
    return finding_for(
        meta,
        Result.NEEDS_REVIEW,
        summary=f"We couldn't find a privacy notice page to read, so we couldn't check this. "
        f"{HUMAN_CONFIRM}",
        fix="Publish a privacy notice and link to it from every page, then scan again.",
        evidence={"reasoning": "No captured page was linked as, or named like, a privacy notice."},
        identity=("notice-not-found",),
    )
