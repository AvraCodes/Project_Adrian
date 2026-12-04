"""
Which form fields ask for personal data: the shared rule several checks build on.

Big picture: C03 (notice where data is collected), C10 (only asks for what it needs) and C11
(sent securely) all start from the same question: "does this form collect personal data?"
We answer it with plain rules first (docs/03-compliance/DPDP_CHECKS.md, "C03 / C10 field
classification"): email and phone inputs always count, and so does any field whose name,
label, placeholder or id mentions a name, phone, email, birth date, address, PIN code,
Aadhaar, PAN, GST or bank details. From M4, fields no rule recognises can be classified by
the AI; until then they simply don't count.

Input:  FormEvidence / FieldEvidence from scanner/evidence.py
Output: the personal-data fields of a form, whether a field is a government or bank ID, how
        to name a field in a summary, and a form's signature (to spot one form on many pages)
"""

import re

from adrian.rules.links import form_action_key
from adrian.scanner.evidence import FieldEvidence, FormEvidence

# Inputs that never carry data typed by the visitor.
NOT_DATA_INPUT_TYPES = {"hidden", "submit", "button", "reset", "image", "checkbox", "radio"}

# Inputs whose type alone says "personal data".
PERSONAL_INPUT_TYPES = {"email", "tel"}

# Words that mark a personal-data field. Long words may appear inside others ("firstname",
# "mobile_no"); the short ones (PAN, GST, DOB) must stand alone, or "company" would match.
PERSONAL_WORDS = re.compile(
    r"name|mobile|phone|e-?mail|birth|address|pin\s?code|aadhaa?r|ifsc|account|passport"
    r"|(?<![a-z])(dob|pan|gst|gstin)(?![a-z])",
    re.IGNORECASE,
)

# A pincode on its own is a delivery check ("Is my area served?"), not a person's data. It
# counts only next to other personal data, where it completes an address (QA B11).
PINCODE = re.compile(r"pin\s?code|post\s?code|zip", re.IGNORECASE)
OTHER_PERSONAL_WORDS = re.compile(r"name|mobile|phone|e-?mail|address", re.IGNORECASE)

# "Product name", "company_name", "file name"...: a name, but not a person's.
NOT_A_PERSONS_NAME = re.compile(
    r"(product|company|business|brand|store|shop|file|item|organi[sz]ation|org|domain|site"
    r"|project|team|event|coupon|promo|user)[\s_-]?name",
    re.IGNORECASE,
)

# Government and bank identifiers: the most sensitive things a form can ask for (C10).
SENSITIVE_ID_WORDS = re.compile(
    r"aadhaa?r|ifsc|account\s?(no|number)|bank|(?<![a-z])(pan|gstin|passport)(?![a-z])",
    re.IGNORECASE,
)


def describe(field: FieldEvidence) -> str:
    """Everything a visitor would read about the field, in one string."""
    parts = (field.name, field.label, field.placeholder, field.element_id)
    return " ".join(part for part in parts if part)


def is_personal(field: FieldEvidence) -> bool:
    """True when the field asks the visitor for personal data (rules only, no AI)."""
    input_type = (field.input_type or "").lower()
    if input_type in NOT_DATA_INPUT_TYPES:
        return False
    if input_type in PERSONAL_INPUT_TYPES:
        return True
    # "username" is a login handle, and "product name" isn't about a person: drop those
    # phrases before looking for personal-data words.
    text = NOT_A_PERSONS_NAME.sub(" ", describe(field))
    return bool(PERSONAL_WORDS.search(text))


def is_sensitive_id(field: FieldEvidence) -> bool:
    """True for government or bank identifiers (Aadhaar, PAN, bank account, IFSC, passport)."""
    return is_personal(field) and bool(SENSITIVE_ID_WORDS.search(describe(field)))


def personal_fields(form: FormEvidence) -> list[FieldEvidence]:
    """The fields of `form` that collect personal data.

    A form whose only personal-looking field is a pincode (a delivery checker) collects
    none: the pincode alone doesn't identify anyone.
    """
    fields = [field for field in form.fields if is_personal(field)]
    if fields and all(_is_pincode_only(field) for field in fields):
        return []
    return fields


def _is_pincode_only(field: FieldEvidence) -> bool:
    """True for a pincode / postcode field that asks for nothing else."""
    text = describe(field)
    return bool(PINCODE.search(text)) and not OTHER_PERSONAL_WORDS.search(text)


def field_key(field: FieldEvidence) -> str:
    """A stable short name for a field, used in fingerprints and evidence."""
    return field.name or field.element_id or field.label or field.placeholder or field.tag


def field_label(field: FieldEvidence) -> str:
    """What a visitor would call the field, for finding summaries.

    The label first, then the placeholder, then the code name. Form builders name fields
    `input_9.3` (Gravity Forms) or reuse `fname` for a phone number (QA B17), so the code
    name can mislead; it stays in evidence through `field_key`.
    """
    return field.label or field.placeholder or field_key(field)


def form_signature(
    form: FormEvidence, fields: list[FieldEvidence], page_url: str
) -> tuple[str, ...]:
    """Which form this is, the same on every page it sits on: its action path + field keys.

    An action that is just the page itself (or empty, or a script) is left out, so a footer
    form with no action of its own matches across pages (QA B8). C03 passes the personal
    fields, C09 all fields; the result is also the finding's identity (its fingerprint).
    """
    return (form_action_key(form.action, page_url), *sorted(field_key(field) for field in fields))
