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
# A form field about a parent or guardian (in a children's form, any such field is one).
PARENT_FIELD = re.compile(r"(?<![a-z])(parent|guardian)", re.IGNORECASE)


def _is_child_form(page: PageEvidence, form: FormEvidence) -> bool:
    """A form asking for age, or a personal-data form on a page aimed at children."""
    if any(AGE_FIELD.search(describe(field)) for field in form.fields):
        return True
    child_page = CHILD_PAGE.search(f"{path_of(page.url)} {page.title or ''}")
    return bool(child_page and personal_fields(form))


def _has_parent_step(form: FormEvidence) -> bool:
    """True when the form itself has a required parent/guardian step.

    Wording on the page ("ask a parent") or an optional field is not a consent step. We look
    for a field the visitor *must* fill in whose label is about a parent or guardian: a
    required "my parent agrees" box, a parent's email, phone or mobile number, or "I am the
    child's parent or guardian".
    """
    return any(field.required and PARENT_FIELD.search(describe(field)) for field in form.fields)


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
                        fix="If children can use this form, get verifiable consent from a parent "
                        "or guardian before collecting the child's data, including a check that "
                        "the person is an adult, and say so on the form. The rules don't name "
                        "one method; ask a privacy lawyer which fits your site.",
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
