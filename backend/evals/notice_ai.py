"""
Eval: which model and effort setting grades and drafts privacy notices well enough, cheapest?

Big picture: M4 sends two kinds of questions to Claude per scan: "grade this notice" and
"draft a notice". This script asks both, in several model x effort settings, on notices whose
right answers we know (written and checked by hand below), and prints accuracy and cost per
setting. We keep the cheapest setting whose accuracy matches the current baseline. Re-run it
whenever a model or a prompt changes.

It spends real money (well under $3 for a full run) and stops at BUDGET_USD.
Run:  cd backend && uv run python evals/notice_ai.py [--trials 2]
Needs ANTHROPIC_API_KEY in the repository's .env.
"""

import argparse
import re
import sys
from dataclasses import dataclass, field

import anthropic

from adrian.ai.client import call_cost_usd
from adrian.ai.notice import _Draft, _Grade, with_disclaimer
from adrian.ai.prompts import load
from adrian.config import Settings

BUDGET_USD = 3.0
ITEMS = [
    "the personal data you collect, item by item",
    "what each item is used for",
    "how to withdraw consent",
    "how to exercise rights (access, correction, erasure)",
    "how to complain to the Data Protection Board",
]


@dataclass(frozen=True)
class NoticeCase:
    name: str
    text: str
    missing: frozenset[str]  # which ITEMS are missing
    explains_withdrawal: bool
    explains_tracking: bool


def items(*numbers: int) -> frozenset[str]:
    return frozenset(ITEMS[n - 1] for n in numbers)


# Expected answers were decided by reading each notice against the item list in
# ai/prompts/grade_notice.md, strictly: an item counts only if the notice says *how* (how to
# use a right, how to complain) or *what and why* (tracking). Each case is unambiguous.
CASES = [
    NoticeCase(
        "vague (bad-shop)",
        "Privacy notice. We collect information to provide and improve our services.",
        items(1, 2, 3, 4, 5),
        explains_withdrawal=False,
        explains_tracking=False,
    ),
    NoticeCase(
        "compliant (good-shop)",
        "Privacy notice. We collect your name and email when you create an account, and your "
        "message when you contact us. We use your name and email to run your account, and your "
        "message only to reply to you. You can withdraw consent from your account settings at "
        "any time. To see, correct or erase your data, or to raise a grievance, email "
        "privacy@good-shop.example; we reply within 30 days. If you are not satisfied with our "
        "reply, you can complain to the Data Protection Board of India. Our site uses a Meta "
        "advertising pixel, which records the pages you visit to measure our ads, and Google "
        "Analytics, which counts visits to improve the site.",
        items(),
        explains_withdrawal=True,
        explains_tracking=True,
    ),
    NoticeCase(
        "shopify default",
        "PRIVACY POLICY. This Privacy Policy describes how your personal information is "
        "collected, used, and shared when you visit or make a purchase from the Site. When you "
        "visit the Site, we automatically collect Device Information, including your web "
        "browser, IP address and some of the cookies installed on your device, using cookies, "
        "log files and web beacons. When you make a purchase, we collect Order Information: "
        "your name, billing address, shipping address, payment information, email address and "
        "phone number. We use the Order Information to fulfil orders, process payment and "
        "arrange shipping. We use the Device Information to screen for fraud and to improve our "
        "Site, for example with Google Analytics, which tells us how customers use the Site. "
        "You have the right to access the personal information we hold about you and to ask "
        "that it be corrected, updated or deleted. Contact us at support@store.example.",
        items(3, 5),
        explains_withdrawal=False,
        explains_tracking=True,
    ),
    NoticeCase(
        "gdpr copy-paste",
        "Privacy Policy. Example Pvt Ltd is the data controller. We process personal data such "
        "as your name, email address and IP address. We process your name and email to send "
        "the newsletter you subscribed to, and your IP address to keep the site secure. Where "
        "we rely on consent, you may withdraw it at any time by emailing dpo@example.in. You "
        "have the right of access, rectification and erasure. You have the right to lodge a "
        "complaint with a supervisory authority in your EU member state. We use cookies.",
        items(4, 5),  # rights are named, but not how to use them
        explains_withdrawal=True,
        explains_tracking=False,
    ),
    NoticeCase(
        "strong dpdp",
        "Privacy notice. We collect: your name (to address you), your mobile number (to send "
        "order updates), your delivery address (to deliver orders) and your email (for "
        "receipts). To withdraw consent, open Account > Privacy and switch it off, or use the "
        "unsubscribe link in any email; it is as easy as giving consent. You can ask to see, "
        "correct or erase your data, or raise a grievance, by writing to our Grievance Officer "
        "at grievance@shop.example.in; we reply within 30 days. If you are not satisfied, you "
        "can complain to the Data Protection Board of India. We use Google Analytics cookies to "
        "count visits and Meta pixel cookies to measure our ads, only after you accept them in "
        "the cookie banner.",
        items(),
        explains_withdrawal=True,
        explains_tracking=True,
    ),
    NoticeCase(
        "english + hindi",
        "Privacy notice. We collect your name and phone number when you book a table, and use "
        "them only to confirm your booking. आप किसी भी समय सेटिंग्स पेज पर जाकर अपनी सहमति "
        "वापस ले सकते हैं। (You can withdraw your consent at any time on the Settings page.)",
        items(4, 5),
        explains_withdrawal=True,
        explains_tracking=False,
    ),
]

DRAFT_SUMMARIES = [
    "Website: https://bad-shop.example\nPersonal data collected through forms: Email, Name, "
    "Aadhaar number, Child's age\nTracking tools seen: Meta (advertising)\n"
    "Privacy contact found: none found",
    "Website: https://good-shop.example\nPersonal data collected through forms: Email, Name, "
    "Parent email\nTracking tools seen: none found\n"
    "Privacy contact found: privacy@good-shop.example",
]
DRAFT_SECTIONS = {
    "contact": r"contact",
    "data and purposes": r"collect",
    "tracking": r"cookie|track|analytic",
    "withdraw": r"withdraw",
    "rights": r"correct|eras|access",
    "grievance / board": r"data protection board",
    "retention": r"retain|retention|keep",
    "last updated": r"updated",
}
DISCLAIMER = "> Draft generated by Adrian from what is visible on your website."
INVENTED_LAW = re.compile(r"\bsection\s+\d|\bs\.\s?\d|\brule\s+\d", re.IGNORECASE)


@dataclass
class Tally:
    points: int = 0
    total: int = 0
    cost: float = 0.0
    notes: list[str] = field(default_factory=list)


def score_grade(case: NoticeCase, grade: _Grade, tally: Tally) -> None:
    """One point per judged item (5 items + withdrawal + tracking) and per real quote."""
    reported = {item for item in grade.missing_items if item in ITEMS}
    for item in ITEMS:
        tally.total += 1
        if (item in reported) == (item in case.missing):
            tally.points += 1
        else:
            tally.notes.append(f"{case.name}: wrong on '{item}'")
    for name, got, want in [
        ("withdrawal", grade.explains_withdrawal, case.explains_withdrawal),
        ("tracking", grade.explains_tracking, case.explains_tracking),
    ]:
        tally.total += 1
        if got == want:
            tally.points += 1
        else:
            tally.notes.append(f"{case.name}: {name} {got} (want {want})")
    flat = " ".join(case.text.split()).lower()
    for quote in grade.quotes:
        tally.total += 1
        if " ".join(quote.split()).lower() in flat:
            tally.points += 1
        else:
            tally.notes.append(f"{case.name}: invented quote")


def score_draft(summary: str, draft: _Draft, tally: Tally) -> None:
    """Structural checks a usable draft must pass."""
    text = draft.markdown
    checks = {"starts with the disclaimer": text.strip().startswith(DISCLAIMER)}
    checks |= {f"covers {k}": bool(re.search(v, text, re.I)) for k, v in DRAFT_SECTIONS.items()}
    checks["uses [placeholders]"] = "[" in text
    checks["cites no section numbers"] = not INVENTED_LAW.search(text)
    for name, ok in checks.items():
        tally.total += 1
        tally.points += ok
        if not ok:
            tally.notes.append(f"draft ({summary.split()[1]}): fails '{name}'")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=2)
    args = parser.parse_args()
    key = Settings().anthropic_api_key.get_secret_value()
    if not key:
        sys.exit("No ANTHROPIC_API_KEY in .env")
    client = anthropic.Anthropic(api_key=key, timeout=120, max_retries=1)
    grade_prompt, draft_prompt = load("grade_notice"), load("draft_notice")
    settings = [
        ("claude-sonnet-5-5", "high"),
        ("claude-sonnet-5-5", "medium"),
        ("claude-sonnet-5-5", "low"),
        ("claude-haiku-5-5", "high"),
        ("claude-haiku-5-5", "medium"),
    ]
    spent = 0.0
    print(f"{'setting':32} {'grade acc':>10} {'$/grade':>9} {'draft acc':>10} {'$/draft':>9}")
    for model, effort in settings:
        grade, draft = Tally(), Tally()
        grades = drafts = 0
        for _trial in range(args.trials):
            for case in CASES:
                if spent >= BUDGET_USD:
                    sys.exit(f"Budget of ${BUDGET_USD} reached; stopping.")
                r = client.messages.parse(
                    model=model,
                    max_tokens=8000,
                    system=grade_prompt.text,
                    messages=[{"role": "user", "content": case.text}],
                    output_format=_Grade,
                    output_config={"effort": effort},
                )
                cost = call_cost_usd(model, r.usage.input_tokens, r.usage.output_tokens)
                spent += cost
                grade.cost += cost
                grades += 1
                if r.stop_reason == "end_turn" and r.parsed_output is not None:
                    score_grade(case, r.parsed_output, grade)
                else:
                    grade.total += 7
                    grade.notes.append(f"{case.name}: unusable ({r.stop_reason})")
            for summary in DRAFT_SUMMARIES:
                r = client.messages.parse(
                    model=model,
                    max_tokens=16000,
                    system=draft_prompt.text,
                    messages=[{"role": "user", "content": summary}],
                    output_format=_Draft,
                    output_config={"effort": effort},
                )
                cost = call_cost_usd(model, r.usage.input_tokens, r.usage.output_tokens)
                spent += cost
                draft.cost += cost
                drafts += 1
                if r.stop_reason == "end_turn" and r.parsed_output is not None:
                    # Score what users get: the product adds the disclaimer line itself.
                    final = _Draft(markdown=with_disclaimer(r.parsed_output.markdown))
                    score_draft(summary, final, draft)
                else:
                    draft.total += 12
                    draft.notes.append(f"draft unusable ({r.stop_reason})")
        print(
            f"{model + ' / ' + effort:32} {grade.points / grade.total:>10.1%} "
            f"{grade.cost / grades:>9.4f} {draft.points / draft.total:>10.1%} "
            f"{draft.cost / drafts:>9.4f}"
        )
        for note in sorted(set(grade.notes + draft.notes)):
            print(f"    - {note}")
    print(f"Total spent: ${spent:.3f}")


if __name__ == "__main__":
    main()
