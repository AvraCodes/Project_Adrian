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

from adrian.rules.personal_data import describe
from adrian.scanner.evidence import FieldEvidence, FormEvidence

# Wording that makes a checkbox a consent choice: about marketing, sharing or using data.
CONSENT_WORDS = re.compile(
    r"consent|marketing|newsletter|offer|(?<![a-z])updates(?![a-z])|product update|promot"
    r"|subscri|communicat|whatsapp|sms"
    # "share" must stand alone: "Microsoft SharePoint" or "shareholder" is not about
    # sharing data (QA B4: it gave rtcamp a wrong critical fail).
    r"|notif|partner|(?<![a-z])shar(e|ing)(?![a-z])|personali[sz]|advert|privacy|personal data",
    re.IGNORECASE,
)
# "I agree" / "I accept" is consent only when it isn't just about the terms of a sale
# ("I accept the terms and conditions" is a contract, not consent to use data).
AGREEMENT_WORDS = re.compile(r"agree|accept", re.IGNORECASE)
SALES_TERMS = re.compile(r"terms|conditions|t\s?&\s?c|sale|purchase|order|refund", re.I)

# A form whose purpose is a marketing sign-up, judged from its address or field names.
MARKETING_SIGNUP = re.compile(r"newsletter|subscri|opt-?in|marketing|mailing-?list", re.I)


def is_consent_box(field: FieldEvidence) -> bool:
    """True for a checkbox whose wording is about consent, marketing or sharing data."""
    if field.input_type != "checkbox":
        return False
    text = describe(field)
    if CONSENT_WORDS.search(text):
        return True
    return bool(AGREEMENT_WORDS.search(text)) and not SALES_TERMS.search(text)


def asks_for_consent(form: FormEvidence) -> bool:
    """True when the form requests consent: a consent checkbox, or a marketing sign-up."""
    if any(is_consent_box(field) for field in form.fields):
        return True
    names = " ".join(field.name or "" for field in form.fields)
    return bool(MARKETING_SIGNUP.search(f"{form.action} {names}"))
