"""
The checks pillar: enriched evidence in, findings out (ADR-0011).

Importing this package registers every check, so `base.REGISTRY` is complete. Each check
lives in its own module (`c01_….py` … `c13_….py`); add the import below when you add one
(see the add-check skill).
"""

from adrian.checks import (  # noqa: F401 (imported to register the checks)
    c01_notice_findable,
    c02_notice_contents,
    c03_notice_at_collection,
    c04_no_preticked_consent,
    c05_trackers_before_consent,
    c06_reject_as_easy,
    c07_withdraw_consent,
    c08_privacy_contact,
    c09_children,
    c10_data_minimisation,
    c11_sent_securely,
    c12_tracking_explained,
    c13_indian_languages,
)
from adrian.checks.base import REGISTRY, run_all

__all__ = ["REGISTRY", "run_all"]
