"""
What changed between two scans of a site: new problems, fixed ones, ones still open (M6).

Big picture: every finding carries a fingerprint that stays the same across scans for the
same problem (ADR-0013). Comparing the fingerprints of two scans' problems (fail, needs
review and tips; passes aren't problems) gives three lists. When the two scans ran different
versions of our rules, a "new" or "fixed" item may just be a change in our checks, so the
result says so (`ruleset_changed`) and the UI explains it.

Input:  the findings of an older and a newer scan, and their ruleset versions
Output: Diff
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol


class FindingLike(Protocol):
    fingerprint: str
    result: str


@dataclass(frozen=True)
class Diff[F: FindingLike]:
    new: list[F]  # in the newer scan only
    fixed: list[F]  # in the older scan only (shown as they were then)
    unchanged: list[F]  # in both (shown as they are now)
    ruleset_changed: bool


def _problems[F: FindingLike](findings: Iterable[F]) -> dict[str, F]:
    """Problems keyed by fingerprint; passes are left out."""
    return {f.fingerprint: f for f in findings if f.result != "pass"}


def diff_findings[F: FindingLike](
    older: Iterable[F], newer: Iterable[F], older_ruleset: str, newer_ruleset: str
) -> Diff[F]:
    """Compare two scans' problems by fingerprint."""
    before, after = _problems(older), _problems(newer)
    return Diff(
        new=[f for key, f in after.items() if key not in before],
        fixed=[f for key, f in before.items() if key not in after],
        unchanged=[f for key, f in after.items() if key in before],
        ruleset_changed=older_ruleset != newer_ruleset,
    )
