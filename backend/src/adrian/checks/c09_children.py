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
Output: one Finding per such form (needs review; the same form on many pages is one finding
        listing its pages), or one site-wide pass
"""

import re
from collections import Counter
from typing import ClassVar

from adrian.checks.base import (
    HUMAN_CONFIRM,
    CheckMeta,
    Finding,
    Result,
    Severity,
    checked_pages,
    finding_for,
    pages_evidence,
    register,
)
from adrian.rules.links import path_of
from adrian.rules.personal_data import describe, field_key, form_signature, personal_fields
from adrian.scanner.evidence import EnrichedSiteEvidence, FormEvidence, PageEvidence

AGE_FIELD = re.compile(r"(?<![a-z])age(?![a-z])|date of birth|birth|(?<![a-z])dob(?![a-z])", re.I)
CHILD_PAGE = re.compile(r"kid|child|junior|school|student|teen|minor", re.I)
# Fields or pages that show a form is for adults: business, investment, jobs. An "Age" field
# on a franchise form is not a child's age (QA B12).
ADULT_CONTEXT = re.compile(
    r"franchise|invest|business|company|gst|salary|experience|resume|(?<![a-z])cv(?![a-z])"
    r"|career|job|vendor|dealer|distributor",
    re.IGNORECASE,
)
# A form field about a parent or guardian (in a children's form, any such field is one).
PARENT_FIELD = re.compile(r"(?<![a-z])(parent|guardian)", re.IGNORECASE)


def _is_child_form(page: PageEvidence, form: FormEvidence, site_wide: bool) -> bool:
    """A form asking for age, or a personal-data form on a page aimed at children.

    `site_wide` marks a form repeated on most pages (a newsletter in the footer). Such a form
    isn't aimed at the page it happens to sit on, so a "pre-teen" product title doesn't make
    it a children's form (QA B12).
    """
    form_text = " ".join(describe(field) for field in form.fields)
    if ADULT_CONTEXT.search(f"{form_text} {path_of(page.url)} {path_of(form.action)}"):
        return False
    if AGE_FIELD.search(form_text):
        return True
    if site_wide:
        return False
    child_page = CHILD_PAGE.search(f"{path_of(page.url)} {page.title or ''}")
    return bool(child_page and personal_fields(form))


def _signature(form: FormEvidence, page_url: str) -> tuple[str, ...]:
    """Where a form sends data and every field it has: the same form on many pages matches."""
    return form_signature(form, form.fields, page_url)


def _site_wide_forms(pages: list[PageEvidence]) -> set[tuple[str, ...]]:
    """Signatures of forms that appear on more than half of the pages (with 3+ pages)."""
    if len(pages) < 3:
        return set()
    counts: Counter[tuple[str, ...]] = Counter()
    for page in pages:
        counts.update({_signature(form, page.url) for form in page.forms})
    return {signature for signature, seen_on in counts.items() if seen_on * 2 > len(pages)}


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
        pages = checked_pages(site)
        site_wide = _site_wide_forms(pages)
        # Group the forms to report by signature, keeping every page each one sits on, so
        # one form repeated across the site gives one finding that lists its pages (QA B8).
        groups: dict[tuple[str, ...], tuple[FormEvidence, list[str]]] = {}
        for page in pages:
            for form in page.forms:
                signature = _signature(form, page.url)
                if not _is_child_form(page, form, signature in site_wide):
                    continue
                if _has_parent_step(form):
                    continue
                groups.setdefault(signature, (form, []))[1].append(page.url)
        return [self._finding(signature, *group) for signature, group in groups.items()] or [
            finding_for(
                self.meta,
                Result.PASS,
                summary="We didn't find forms that collect children's data without a parent step.",
                fix="",
            )
        ]

    def _finding(
        self, signature: tuple[str, ...], form: FormEvidence, page_urls: list[str]
    ) -> Finding:
        """One needs-review finding for a form, listing the pages it sits on."""
        pages = pages_evidence(page_urls)
        page_count = len(pages["pages"]) + pages["more_pages"]
        where = "This form" if page_count == 1 else f"The same form on {page_count} pages"
        return finding_for(
            self.meta,
            Result.NEEDS_REVIEW,
            summary=f"{where} may collect a child's data, and we saw no step for a parent or "
            f"guardian to give consent. {HUMAN_CONFIRM}",
            fix="If children can use this form, get verifiable consent from a parent "
            "or guardian before collecting the child's data, including a check that "
            "the person is an adult, and say so on the form. The rules don't name "
            "one method; ask a privacy lawyer which fits your site.",
            page_url=pages["pages"][0],
            evidence={
                "form_action": form.action,
                "fields": sorted(field_key(field) for field in form.fields),
                **pages,
                "reasoning": "The form asks for an age or birth date, or sits on a "
                "page aimed at children, and the form has no required parent or "
                "guardian step.",
            },
            identity=signature,
        )
