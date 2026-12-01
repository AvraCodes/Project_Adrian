# ADR-0011: Pipeline — capture, enrich, check, score

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? No.
- Source: architecture review F2. Refines ADR-0005.

## Context
The first plan ran checks before AI while several checks needed AI, and passed the AI client
into checks. That made checks slow, costly, non-deterministic and hard to test.

## Decision
`worker/pipeline.py` runs four stages in order:
1. **capture** → `SiteEvidence`
2. **enrich** → `EnrichedSiteEvidence` (evidence + optional AI annotations; cached)
3. **check** → findings (pure functions of `EnrichedSiteEvidence`)
4. **score** → fingerprints, score, saved in one transaction

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Separate enrich stage (chosen) | Checks stay pure and fast; each AI call happens once and is cached; easy to test with fake annotations | AI may annotate things no check ends up using (cheap) |
| AI client passed into checks | Checks ask exactly what they need | Impure checks, duplicate calls, hard to cache and test |

## Consequences
Tests build `EnrichedSiteEvidence` by hand. Adding an AI-assisted check = add an annotation
in `ai/enrich.py`, then read it in the check.
