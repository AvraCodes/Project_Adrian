# ADR-0020: Legal scope of the v1 checks

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? Yes. Q11, answered "adopt all recommendations" on 2026-12-02.

## Context
M3.1 checked every check's legal basis against the DPDP Act 2023 and DPDP Rules 2025
(details in DPDP_CHECKS.md, "Legal basis, check by check"). Several checks, as first
written, claimed more than the text supports. Adrian sells trust: a report that calls
something a breach when the law doesn't say so is worse than one that says "check this".

## Decision
Follow the narrowest reading the text supports, and mark judgement calls "needs review":
- **C01** fails only when no page publishes privacy information at all (no notice link, no
  privacy contact, no wording about people's rights), or the notice link is broken. A page
  without a notice link, or privacy information without a notice page, is a low-severity
  tip, not a legal gap.
- **C03** fails (critical) only for forms that ask for consent (a consent or marketing
  checkbox, a newsletter or subscription) with no notice in or next to them. Other personal-data forms without a notice are
  "needs review" (high), because Act s.7(a) may cover them.
- **C04** and **C11** stay certain fails, limited to consent boxes and personal-data forms.
- **C05** stays "needs review" for all trackers. A children's-ads check (s.9(3)) is added
  later as a new check id.
- **C06** stays "needs review", lowered to medium. **C08** rises to high, and drops "named".
- **C12** becomes "the notice explains tracking" (no need to name companies), low.
- **C13** stays "needs review", low.
- Reports say duties **apply from May 2027**, and give no exact day until the
  commencement notifications are confirmed from an official source.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Narrow to the text (chosen) | Defensible; findings say what the law says | Fewer hard "fail" results |
| Keep the original, broader checks | Simpler message, more fails | Overstates the law; risky for a compliance product |
| Decide each one later | No commitment now | Blocks M3; the checks need a definite rule |

## Consequences
Severity and titles changed in code and in DPDP_CHECKS.md together (RULESET_VERSION
2026.12.3, refined in 2026.12.4 after review). A privacy lawyer reviews L1–L11 before public launch; any change goes through a
new ruleset version. The Rules quotes stay `VERIFY-SOURCE` until the official PDFs are compared.
