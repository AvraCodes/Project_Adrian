"""
C13: the notice is offered in Indian languages.

Big picture: the Act gives people the option to read the notice in English or a language
of the Eighth Schedule. It's unclear whether English alone is enough (ADR-0020, L8), so a
notice with no other language is reported at low severity for a human to confirm. We
count a notice as multilingual when its page shows text in an Indian script (a Hindi
version, or a language switcher such as "हिन्दी").
Legal reasoning: docs/03-compliance/DPDP_CHECKS.md, row C13.

Input:  EnrichedSiteEvidence (notice text)
Output: one Finding (needs review, or pass)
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

# Letters of the Indian scripts used by Eighth Schedule languages: Devanagari, Bengali,
# Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada, Malayalam (U+0900-U+0D7F, minus the
# Devanagari dandas and digits), Ol Chiki, and Arabic letters (Urdu, Kashmiri, Sindhi). We
# need a run of three, i.e. a word: a stray Arabic comma or a danda is not a language.
INDIAN_SCRIPT = re.compile("[\u0900-\u0963\u0971-\u0d7f\u1c50-\u1c7f\u0621-\u064a]{3,}")
# Each Indian script keeps its digits at the same offsets (U+0966-096F in Devanagari,
# U+09E6-09EF in Bengali ...), plus Ol Chiki digits. Digits alone ("১২৩") aren't language.
SCRIPT_DIGITS = re.compile(
    "[\u0966-\u096f\u09e6-\u09ef\u0a66-\u0a6f\u0ae6-\u0aef\u0b66-\u0b6f"
    "\u0be6-\u0bef\u0c66-\u0c6f\u0ce6-\u0cef\u0d66-\u0d6f\u1c50-\u1c59]"
)


@register
class IndianLanguages:
    meta: ClassVar[CheckMeta] = CheckMeta(
        id="C13",
        title="Notice offered in Indian languages",
        problem_title="Privacy notice is in English only",
        what_we_check="The notice is available in at least one scheduled Indian language.",
        certainty="interpretive",
        severity=Severity.LOW,
        legal_basis="Act s.5(3), s.6(3)",
        fix_group="privacy_notice",
        review_question=(
            "Do many of your visitors prefer an Indian language? If yes, offer your notice in it."
        ),
    )

    def run(self, site: EnrichedSiteEvidence) -> list[Finding]:
        notice = notice_of(checked_pages(site))
        if notice is None:
            return [notice_not_found(self.meta)]
        url, text = notice
        if INDIAN_SCRIPT.search(SCRIPT_DIGITS.sub(" ", text)):
            return [
                finding_for(
                    self.meta,
                    Result.PASS,
                    summary="Your privacy notice is offered in an Indian language as well.",
                    fix="",
                    page_url=url,
                )
            ]
        return [
            finding_for(
                self.meta,
                Result.NEEDS_REVIEW,
                summary="Your privacy notice seems to be in English only. The law may expect you "
                f"to offer it in an Indian language too. {HUMAN_CONFIRM}",
                fix="Offer the notice in at least one Indian language your customers use (for "
                "example Hindi), with a link to switch.",
                page_url=url,
                evidence={
                    "reasoning": "No Indian-script text on the notice page. The Act's wording "
                    "('English or any language specified in the Eighth Schedule') can be read "
                    "as requiring a choice, or as allowing English alone."
                },
                identity=("english-only",),
            )
        ]
