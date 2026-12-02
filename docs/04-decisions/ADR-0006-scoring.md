# ADR-0006: Simple weighted score

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? No.

## Context
Users want one number to track progress, but a score must be explainable.

## Decision
Start at 100. Subtract per finding: critical 15, high 8, medium 4, low 1. `needs_review`
findings count half. The same check failing on many pages counts once at full weight plus 1
point per extra page, capped at double its weight. Floor at 0. Show the maths on the report
("−15: pre-ticked consent box on /signup").

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Weighted subtraction (chosen) | Anyone can recompute it; explains itself | Crude; weights are opinions |
| Letter grades only | Simple | Hides progress between scans |
| No score | No false precision | Users and agencies want a headline number |

## Consequences
Weights live in one dict in `reporting/score.py`. Changing them changes historic comparisons,
so record any change in a new ADR.
