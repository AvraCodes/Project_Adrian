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
Output: the personal-data fields of a form, and whether a field is a government or bank ID
"""

import re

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
    """The fields of `form` that collect personal data."""
    return [field for field in form.fields if is_personal(field)]


def field_key(field: FieldEvidence) -> str:
    """A stable short name for a field, used in fingerprints and reports."""
    return field.name or field.element_id or field.label or field.placeholder or field.tag
