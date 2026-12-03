"""
C09: children's data is handled carefully.

Big picture: collecting a child's data needs verifiable consent from a parent or guardian.
We look for forms that ask for an age or date of birth, and for personal-data forms on
pages aimed at children (the address or title mentions kids, children, school...). Unless
the form itself has a required parent or guardian step (a parent's email or phone, or a
required "my parent agrees" box), a human should confirm how parental consent is handled.
Wording alone ("ask a parent first") is not a step.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C09.

Input:  EnrichedSiteEvidence (forms, page addresses, titles and text)
Output: one Finding per such form (needs review), or one site-wide pass
"""

import re
from typing import ClassVar

from adrian.checks.base import (
    HUMAN_CONFIRM,
    CheckMeta,
    Finding,
    Result,
    Severity,
    checked_pages,
    finding_for,
    register,
)
from adrian.rules.links import path_of
from adrian.rules.personal_data import describe, field_key, personal_fields
from adrian.scanner.evidence import EnrichedSiteEvidence, FormEvidence, PageEvidence

AGE_FIELD = re.compile(r"(?<![a-z])age(?![a-z])|date of birth|birth|(?<![a-z])dob(?![a-z])", re.I)
CHILD_PAGE = re.compile(r"kid|child|junior|school|student|teen|minor", re.I)
# A parent or guardian step: "parent's / guardian's consent, permission, approval, email"
# or a parent_* / guardian_* field. Not "our parent company", not "Read The Guardian".
PARENT_WORDS = re.compile(
    r"(parent|guardian)(al|s|'s)?\W+(\w+\W+){0,3}?"
    r"(consent|permission|approv|agree|email|phone|verif|sign)"
    r"|(parent|guardian)[\s_-]?(email|consent|approval|phone|name)",
    re.IGNORECASE,
)


def _is_child_form(page: PageEvidence, form: FormEvidence) -> bool:
    """A form asking for age, or a personal-data form on a page aimed at children."""
    if any(AGE_FIELD.search(describe(field)) for field in form.fields):
        return True
    child_page = CHILD_PAGE.search(f"{path_of(page.url)} {page.title or ''}")
    return bool(child_page and personal_fields(form))


def _has_parent_step(form: FormEvidence) -> bool:
    """True when the form itself has a required parent/guardian step.

    Wording on the page ("ask a parent") or an optional, unticked "my parent agrees" box is
    not a consent step. We look for a parent/guardian field the visitor must fill in: a
    required consent box, or a parent's email or phone (a way to reach the parent at all).
    """
    for field in form.fields:
        if not PARENT_WORDS.search(describe(field)):
            continue
        if field.input_type in ("email", "tel") or field.required:
            return True
    return False


@register
class ChildrensData:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C09",
        title="Children's data handled carefully",
        problem_title="Children's data may lack a parent's consent",
        what_we_check="Forms that may collect children's data include a parental consent step.",
        certainty="interpretive",
        severity=Severity.HIGH,
        legal_basis="Act s.9(1), s.9(3); Rules r.10",
        fix_group="forms",
        review_question=(
            "Can under-18s use this form? If yes, add a step where a parent or guardian "
            "gives consent."
        ),
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        findings = []
        for page in checked_pages(site):
            for form in page.forms:
                if not _is_child_form(page, form) or _has_parent_step(form):
                    continue
                names = sorted(field_key(field) for field in form.fields)
                findings.append(
                    finding_for(
                        self.meta,
                        Result.NEEDS_REVIEW,
                        summary="This form may collect a child's data, and we saw no step "
                        f"for a parent or guardian to give consent. {HUMAN_CONFIRM}",
                        fix="If children can use this form, get consent from a parent or guardian "
                        "that you can confirm (for example, an OTP sent to the parent's phone) "
                        "before collecting the child's data, and say so on the form.",
                        page_url=page.url,
                        evidence={
                            "form_action": form.action,
                            "fields": names,
                            "reasoning": "The form asks for an age or birth date, or sits on a "
                            "page aimed at children, and the form has no required parent or "
                            "guardian step.",
                        },
                        identity=(path_of(form.action), *names),
                    )
                )
        return findings or [
            finding_for(
                self.meta,
                Result.PASS,
                summary="We didn't find forms that collect children's data without a parent step.",
                fix="",
            )
        ]
