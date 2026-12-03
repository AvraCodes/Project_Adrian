"""
What changed between two scans of a site: new problems, fixed ones, ones still open (M6).

Big picture: every finding carries a fingerprint that stays the same across scans for the
same problem (ADR-0013). Comparing the fingerprints of two scans' problems (fail, needs
review and tips; passes aren't problems) gives three lists. When the two scans ran different
versions of our rules, a "new" or "fixed" item may just be a change in our checks, so the
result says so (`ruleset_changed`) and the UI explains it.

An old problem missing from the newer scan is only "fixed" if the newer scan actually looked
again: its check ran (not in `checks_not_run`) and, for a page problem, that page was read
without a capture error. Otherwise it goes in `not_rechecked`, so a page that timed out
never shows up as a fix.

Input:  the findings of an older and a newer scan, their ruleset versions, and what the
        newer scan could not check (checks not run, pages it read)
Output: Diff
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol


class FindingLike(Protocol):
    fingerprint: str
    result: str
    check_id: str
    page_url: str | None


@dataclass(frozen=True)
class Diff[F: FindingLike]:
    new: list[F]  # in the newer scan only
    fixed: list[F]  # in the older scan only, and re-checked (shown as they were then)
    not_rechecked: list[F]  # in the older scan only, but the newer scan couldn't look again
    unchanged: list[F]  # in both (shown as they are now)
    ruleset_changed: bool


def _problems[F: FindingLike](findings: Iterable[F]) -> dict[str, F]:
    """Problems keyed by fingerprint; passes are left out."""
    return {f.fingerprint: f for f in findings if f.result != "pass"}


def diff_findings[F: FindingLike](
    older: Iterable[F],
    newer: Iterable[F],
    older_ruleset: str,
    newer_ruleset: str,
    newer_checks_not_run: Iterable[str] = (),
    newer_pages_read: Iterable[str] | None = None,
) -> Diff[F]:
    """Compare two scans' problems by fingerprint.

    `newer_pages_read` lists the pages the newer scan read without error; None means
    "don't check pages" (every page counts as read).
    """
    before, after = _problems(older), _problems(newer)
    not_run = set(newer_checks_not_run)
    pages_read = None if newer_pages_read is None else set(newer_pages_read)

    # We only call a missing problem fixed when the newer scan really looked for it again.
    def rechecked(finding: F) -> bool:
        if finding.check_id in not_run:
            return False
        return pages_read is None or finding.page_url is None or finding.page_url in pages_read

    gone = [f for key, f in before.items() if key not in after]
    return Diff(
        new=[f for key, f in after.items() if key not in before],
        fixed=[f for f in gone if rechecked(f)],
        not_rechecked=[f for f in gone if not rechecked(f)],
        unchanged=[f for key, f in after.items() if key in before],
        ruleset_changed=older_ruleset != newer_ruleset,
    )
