"""
C02: the privacy notice covers the key points s.5(1) lists for a consent notice.

Big picture: a notice should list the personal data collected, the purpose for each item,
how to withdraw consent, how to exercise rights, and how to complain to the Data
Protection Board. From M4 the AI grades the notice (`notice_annotation`); until then, and
whenever the AI is off, a keyword check looks for each item. Missing items are reported
for a human to confirm, never as a certain breach.
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C02.

Input:  EnrichedSiteEvidence (notice text; optional AI notice_annotation)
Output: one Finding on the notice page (needs review, or pass)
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
from adrian.checks.notice_text import notice_not_found
from adrian.rules.notice import notice_of
from adrian.scanner.evidence import EnrichedSiteEvidence

# Keyword fallback: one pattern per required item, in plain words.
REQUIRED_ITEMS: dict[str, re.Pattern[str]] = {
    "the personal data you collect, item by item": re.compile(
        r"(name|e-?mail|phone|mobile|address|date of birth)[^.]{0,80}"
        r"(name|e-?mail|phone|mobile|address|date of birth|message)",
        re.I,
    ),
    "what each item is used for": re.compile(
        r"\b(we use|used (to|for)|purpose|in order to)\b", re.I
    ),
    "how to withdraw consent": re.compile(r"withdraw|revoke|opt[- ]?out", re.I),
    "how to exercise rights (access, correction, erasure)": re.compile(
        r"\brights?\b|access|correct|eras|delete your", re.I
    ),
    "how to complain to the Data Protection Board": re.compile(r"data protection board", re.I),
}


@register
class NoticeContents:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C02",
        title="Privacy notice covers the key points",
        problem_title="Privacy notice may be missing required items",
        what_we_check="The notice lists the data, each purpose, withdrawal, rights and how to "
        "complain.",
        certainty="interpretive",
        severity=Severity.HIGH,
        legal_basis="Act s.5(1)(i)–(iii); Rules r.3(a)–(c)",
        fix_group="privacy_notice",
        review_question=(
            "Does your notice list each piece of data you collect, what you use it for, how "
            "to withdraw consent, how to use their rights, and how to complain to the Data "
            "Protection Board?"
        ),
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        notice = notice_of(checked_pages(site))
        if notice is None:
            return [notice_not_found(self.meta)]
        url, text = notice

        # Prefer the AI's reading when M4 provided one; otherwise use the keyword rules.
        annotation = site.notice_annotation
        if annotation is not None and annotation.complete is not None:
            # An "incomplete" verdict is never a pass, even if the AI named no item.
            missing = (
                []
                if annotation.complete
                else annotation.missing_items or ["items the AI reader could not name"]
            )
            reasoning = annotation.reasoning or "Graded by the AI notice reader."
            quotes = annotation.quotes
        else:
            missing = [item for item, pattern in REQUIRED_ITEMS.items() if not pattern.search(text)]
            reasoning = "Keyword check (AI off): looked for wording that covers each item."
            quotes = []

        if not missing:
            return [
                finding_for(
                    self.meta,
                    Result.PASS,
                    summary="Your privacy notice appears to cover every required item.",
                    fix="",
                    page_url=url,
                    evidence={"reasoning": reasoning, "quotes": quotes},
                )
            ]
        return [
            finding_for(
                self.meta,
                Result.NEEDS_REVIEW,
                summary=f"Your privacy notice seems to be missing: {'; '.join(missing)}. "
                f"{HUMAN_CONFIRM}",
                fix="Add a short section for each missing item, in plain language. Adrian can "
                "draft a notice for you to adapt.",
                page_url=url,
                evidence={"missing_items": missing, "reasoning": reasoning, "quotes": quotes},
                identity=("notice-incomplete",),
            )
        ]
