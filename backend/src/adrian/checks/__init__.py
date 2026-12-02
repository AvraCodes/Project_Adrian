"""
The checks pillar: enriched evidence in, findings out (ADR-0011).

Importing this package registers every check, so `base.REGISTRY` is complete. Each check
lives in its own module (`c01_….py` … `c13_….py`); add the import below when you add one
(see the add-check skill).
"""

from adrian.checks import (  # noqa: F401 (imported to register the checks)
    c01_notice_findable,
    c03_notice_at_collection,
    c04_no_preticked_consent,
    c06_reject_as_easy,
    c08_privacy_contact,
    c11_sent_securely,
)
from adrian.checks.base import REGISTRY, run_all

__all__ = ["REGISTRY", "run_all"]
