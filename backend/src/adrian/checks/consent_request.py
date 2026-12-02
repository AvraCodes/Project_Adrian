"""
Does a form ask for consent? The shared rule behind C03 and C04.

Big picture: the notice duty in the Act (s.5(1)) is tied to a request for consent, and
"clear affirmative action" (s.6(1)) is about consent boxes (ADR-0020). So two checks need
to recognise consent: C04 (pre-ticked consent boxes) and C03 (which forms must carry a
notice). A form asks for consent when it has a checkbox worded like a consent choice
("I agree", "send me offers"), or when the form itself is a sign-up for marketing (a
newsletter or subscription).
"""

import re

from adrian.checks.personal_data import describe
from adrian.scanner.evidence import FieldEvidence, FormEvidence

# Wording that makes a checkbox a consent choice.
CONSENT_WORDS = re.compile(
    r"consent|agree|accept|marketing|newsletter|offer|update|promot|subscri|communicat"
    r"|whatsapp|sms|notif|partner|shar(e|ing)|terms|personali[sz]|advert",
    re.IGNORECASE,
)

# A form whose purpose is a marketing sign-up, judged from its address or field names.
MARKETING_SIGNUP = re.compile(r"newsletter|subscri|opt-?in|marketing|mailing-?list", re.I)


def is_consent_box(field: FieldEvidence) -> bool:
    """True for a checkbox whose wording is about consent, marketing or sharing data."""
    return field.input_type == "checkbox" and bool(CONSENT_WORDS.search(describe(field)))


def asks_for_consent(form: FormEvidence) -> bool:
    """True when the form requests consent: a consent checkbox, or a marketing sign-up."""
    if any(is_consent_box(field) for field in form.fields):
        return True
    names = " ".join(field.name or "" for field in form.fields)
    return bool(MARKETING_SIGNUP.search(f"{form.action} {names}"))
