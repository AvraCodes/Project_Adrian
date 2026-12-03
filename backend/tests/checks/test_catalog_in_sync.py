"""
The checks in code and the catalogue in docs/03-compliance/DPDP_CHECKS.md must agree.

Big picture: the product shows each check's title and severity from its `CheckMeta`, while
the catalogue holds the legal reasoning. If someone renames a check or changes its severity
in one place only, the report and the legal record drift apart. This test reads the
catalogue's table and compares id, title and default severity with the registry.
"""

import re
from pathlib import Path

from adrian.checks import REGISTRY

CATALOGUE = Path(__file__).resolve().parents[3] / "docs/03-compliance/DPDP_CHECKS.md"
ROW = re.compile(r"^\| (C\d\d) \| ([^|]+) \|[^|]*\|[^|]*\| ([^|]+) \|", re.MULTILINE)
SEVERITY_WORD = re.compile(r"critical|high|medium|low")


def catalogue_rows() -> dict[str, tuple[str, str]]:
    """id -> (title, first severity word) from the table in DPDP_CHECKS.md."""
    rows = {}
    for check_id, title, severity_text in ROW.findall(CATALOGUE.read_text()):
        severity = SEVERITY_WORD.search(severity_text)
        rows[check_id] = (title.strip(), severity.group(0) if severity else "")
    return rows


def test_same_check_ids_in_code_and_catalogue() -> None:
    assert sorted(REGISTRY) == sorted(catalogue_rows())


def test_titles_and_default_severities_match() -> None:
    rows = catalogue_rows()
    for check_id, check in REGISTRY.items():
        assert rows[check_id] == (check.meta.title, check.meta.severity.value), check_id
