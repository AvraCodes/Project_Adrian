"""
Ask the fast model about form fields our keyword rules couldn't classify (M4 task 4.3).

Big picture: checks/personal_data.py recognises most fields by their name or label ("email",
"Aadhaar"). Fields it can't place ("UID", "Voter card no.") are sent here in one batch, with
only their label, placeholder, name and type, and come back labelled: personal data or not,
sensitive identifier or not. C10 reads those labels; a field the AI flags only ever produces
"needs review" (ADR-0005).

Input:  the unclassified fields of a scan
Output: one FieldAnnotation per field, or None when AI couldn't help
"""

import json

from pydantic import BaseModel

from adrian.ai.client import AiClient
from adrian.ai.prompts import load
from adrian.checks.personal_data import field_key
from adrian.scanner.evidence import FieldAnnotation, FieldEvidence

# Enough for any real site's forms, and a cap on what one scan can send.
MAX_FIELDS = 60
MAX_TOKENS = 4000


class _FieldLabel(BaseModel):
    index: int
    is_personal_data: bool
    is_sensitive_id: bool
    reasoning: str


class _Labels(BaseModel):
    fields: list[_FieldLabel]


def classify_fields(
    ai: AiClient, model: str, fields: list[FieldEvidence]
) -> list[FieldAnnotation] | None:
    """Label up to MAX_FIELDS fields; None when there are none or AI can't help."""
    batch = fields[:MAX_FIELDS]
    if not batch:
        return None
    # Only what describes a field, never a value; sorted keys so the cache key is stable.
    described = [
        {
            "index": index,
            "type": field.input_type,
            "name": field.name,
            "label": field.label,
            "placeholder": field.placeholder,
        }
        for index, field in enumerate(batch)
    ]
    answer = ai.ask(
        load("classify_fields"), model, json.dumps(described, sort_keys=True), _Labels, MAX_TOKENS
    )
    if answer is None:
        return None
    by_index = {label.index: label for label in answer.fields}
    return [
        FieldAnnotation(
            field_name=field_key(field),
            is_personal_data=by_index[index].is_personal_data,
            is_sensitive_id=by_index[index].is_sensitive_id,
            reasoning=by_index[index].reasoning,
        )
        for index, field in enumerate(batch)
        if index in by_index
    ]
