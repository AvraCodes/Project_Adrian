# ADR-0021: Actionable findings and a no-cost "tip" result

- Date: 2026-12-03
- Status: Accepted
- Asked Avra? Yes. Q12 plan change 1 from the M3 review, approved 2026-12-03.

## Context
The M3 user review walked a report as an agency owner and an SME founder. Ten of the
bad-shop fixture's fourteen problems said "needs a human to confirm" with no question to
answer. No finding carried proof (a screenshot), the law it rests on, or which fix sorts
it out. And a best-practice suggestion (C01's per-page link) was a "needs review" item
costing half a point.

## Decision
- Each check's `CheckMeta` carries:
  - `legal_basis`: copied from DPDP_CHECKS.md; a test fails if it cites anything the
    catalogue row doesn't;
  - `fix_group`: privacy notice / consent banner / forms / security;
  - `review_question`: a yes/no question, for checks that can return "needs review".
- The report adds these to every finding, plus `screenshot_url`: the finding's page, or
  for a site-wide finding the page it was seen on. They're filled in at report time from
  the code, so better wording needs no re-scan and no new database columns.
- A fourth result, `tip`, for good practice that isn't a legal gap. It costs no points.
  C01's per-page link advice and "privacy info but no notice page" are tips.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Fields from CheckMeta at report time (chosen) | No migration for text; wording fixes apply to old scans | Old scans show today's wording, not the wording of their day |
| Store the fields on each finding row | Exact historical wording | Four new columns; a re-scan needed to fix a typo |
| Keep tips as low "needs review" | No schema change | Costs points for advice; muddles "needs review" |

## Consequences
One small migration (the allowed-results constraint gains `tip`). The web app (M5) can
group fixes and show a screenshot and a question per finding. The questions are fixed text
now; M4's AI may refine them per finding later.
