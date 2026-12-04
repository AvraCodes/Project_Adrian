"""
What counts as a published privacy contact: an email or phone number near privacy words.

Big picture: C08 reports whether a privacy or grievance contact is published, C01 counts it
as published privacy information, and the AI notice draft mentions the contact we found.
All three use this one rule.
"""

import re

PRIVACY_WORDS = re.compile(
    r"privacy|grievance|data protection|(?<![a-z])dpo(?![a-z])|nodal officer|personal data",
    re.IGNORECASE,
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PHONE = re.compile(r"(\+91[\s-]?)?(?<!\d)[6-9]\d{4}[\s-]?\d{5}(?!\d)")

# How close (in characters) a contact must be to the privacy words to count as theirs.
NEARBY_CHARS = 200


def privacy_contact_in(text: str) -> str | None:
    """The first email or phone number within NEARBY_CHARS of a privacy word, if any."""
    for word in PRIVACY_WORDS.finditer(text):
        start = max(0, word.start() - NEARBY_CHARS)
        window = text[start : word.end() + NEARBY_CHARS]
        contact = EMAIL.search(window) or PHONE.search(window)
        if contact:
            return contact.group(0)
    return None
