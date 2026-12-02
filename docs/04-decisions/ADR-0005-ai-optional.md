# ADR-0005: AI is optional and never the only judge

- Date: 2026-12-02
- Status: Accepted (how AI is wired into the pipeline is refined by ADR-0011)
- Asked Avra? No — but the API key itself must come from Avra.

## Context
Some checks need judgement (does this notice explain how to withdraw consent?). AI is good
at that, but it costs money, can fail, and can be wrong. A compliance tool must stay credible.

## Decision
- Every check works without AI using rules/keywords. AI only upgrades quality.
- AI results are marked `needs_review` with reasoning and quotes from the page, never a bare
  `fail`.
- Field classification uses the fast model (`ADRIAN_AI_FAST_MODEL`); notice grading and
  drafting use the stronger one (`ADRIAN_AI_MODEL`). Both are env vars.
- Only page text we collected is sent to the AI; no secrets, no cookies.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Optional AI with fallbacks (chosen) | Works offline/in tests; cheap; credible | Two code paths per AI-assisted check |
| AI-first for all checks | Less rule code | Non-deterministic, expensive, hard to test, less trustworthy |
| No AI | Simplest | Notice grading would be crude; loses the notice-draft feature |

## Consequences
Tests mock the AI client. A missing key never breaks a scan.
