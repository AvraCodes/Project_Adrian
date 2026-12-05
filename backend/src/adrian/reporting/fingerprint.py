"""
A finding's fingerprint: the same problem gets the same id on every scan.

Big picture: monitoring (M6) shows "what changed since last scan": new problems, fixed
problems, ones still open. That only works if a problem keeps one stable identity across
scans. The fingerprint is a hash of the check id, the page's path (not its host, so
www → apex doesn't make everything "new") and the check's `identity` facts (a tracker
company, a form field name). Nothing that changes between scans goes in.

Input:  checks.base.Finding
Output: a 32-character hex string stored in findings.fingerprint
"""

import hashlib

from adrian.checks.base import Finding
from adrian.rules.links import path_of

# A separator that never appears in URLs or field names, so ("a", "bc") ≠ ("ab", "c").
SEPARATOR = "\x1f"


def fingerprint(finding: Finding) -> str:
    """Stable identity of a finding: check id + page path + its identity facts."""
    page_path = path_of(finding.page_url) if finding.page_url else ""
    # A finding about one form repeated on many pages (it lists them in `evidence["pages"]`)
    # shows the first page we happened to crawl, which can change between scans. Its
    # identity facts already name the form, so the page is left out.
    if "pages" in finding.evidence:
        page_path = ""
    parts = (finding.check_id, page_path, *finding.identity)
    return hashlib.sha256(SEPARATOR.join(parts).encode()).hexdigest()[:32]
