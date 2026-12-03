# ADR-0022: How Adrian calls Claude (M4)

- Date: 2026-12-03
- Status: Accepted
- Asked Avra? The approach follows ADR-0005 and the plan (M4). The spend design follows Q12,
  where Avra chose not to add a separate atomic spend ledger.

## Context
M4 adds optional AI to the enrich stage (ADR-0011). The plan requires:
- no key means everything works as in M3;
- a hard daily budget (`AI_DAILY_BUDGET_USD`);
- re-scanning an unchanged site makes no new AI calls;
- AI results stay checkable (quotes) and never become a bare "fail" (ADR-0005).

## Decision
- **One client, `ai/client.py`**, using the official `anthropic` SDK's `messages.parse` with a
  Pydantic model per question (structured outputs), so answers are validated JSON, never
  parsed text. 30-second timeout, one retry.
- **Models from settings:** `ADRIAN_AI_FAST_MODEL` (Claude Haiku 5.5) labels fields;
  `ADRIAN_AI_MODEL` (Claude Sonnet 5.5) grades and drafts the notice.
- **The cache is the spend record.** Every paid call writes one `ai_cache` row with its
  purpose and cost (from token counts and the model's price). Today's spend is one sum, and
  calls stop once it reaches the budget.
  - A refused or cut-off answer is billed, so its cost is recorded too, under a key that is
    never served as an answer.
  - The check-then-call isn't atomic across workers; with one worker in v1 that's accepted
    (Q12, plan change 3 not taken).
- **Any failure returns None** (network, rate limit, refusal, cut-off answer). The keyword
  rules then decide. We don't use the server-side refusal fallback: a refusal on a privacy
  notice is unlikely, and the keyword rules are already the fallback.
- **Prompts are files** (`ai/prompts/*.md`) with a version that's part of the cache key, and
  comments explaining each instruction (stripped before sending).
- **What is sent:** only the notice text, the descriptions of fields the rules couldn't
  classify, and a short summary for the draft. Quotes not found word for word in the notice
  are dropped.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Cache rows as the spend record (chosen) | One table, no new concepts | Not atomic across several workers |
| Separate atomic spend ledger | Safe with many workers | More code; declined for now (Q12) |
| Free-text answers parsed by hand | No schema needed | Brittle; silent misreads |

## Consequences
With no key, scans behave exactly as in M3 (the test suite runs with no key). With a key, the
interpretive checks get sharper and the report gets a drafted notice. Revisit the spend
design if we run several workers (M7 hosting).
