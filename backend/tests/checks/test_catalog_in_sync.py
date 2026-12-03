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


LEGAL_ROW = re.compile(r"^\| (C\d\d) \|(?:[^|]*\|){4}([^|]*)\|", re.MULTILINE)
CITATION = re.compile(r"(?:s|r)\.\d+(?:\([^)]*\))*")


def test_every_cited_section_and_rule_is_in_the_catalogue_row() -> None:
    # The short legal_basis shown on findings must not cite anything the verified catalogue
    # row doesn't (never invent law, CLAUDE.md rule 5).
    legal_cells = dict(LEGAL_ROW.findall(CATALOGUE.read_text()))
    for check_id, check in REGISTRY.items():
        for citation in CITATION.findall(check.meta.legal_basis):
            assert citation in legal_cells[check_id], (check_id, citation)


def test_titles_and_default_severities_match() -> None:
    rows = catalogue_rows()
    for check_id, check in REGISTRY.items():
        assert rows[check_id] == (check.meta.title, check.meta.severity.value), check_id
