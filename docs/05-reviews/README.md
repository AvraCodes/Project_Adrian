# Zoom-out reviews

Written at the end of every milestone and after every ~5 merged PRs, using the
`zoom-out-review` skill. File name: `review-<milestone>-<YYYY-MM-DD>.md`.

## Template

```markdown
# Review — <milestone>, <date>

## Where we are
Milestone, % done, what shipped since the last review (PR links).

## CTO view (cto-reviewer)
Architecture still sound? Scope creep? Tech debt added? Biggest technical risk?

## User view (user-advocate)
Walk the product as an agency owner and as a non-technical founder. What confused them?
What would make them pay?

## QA view (qa-engineer)
Test results, coverage gaps, bugs found, false positives/negatives on fixtures and real sites.

## Backend view (backend-engineer)
Data model, queue, scanner robustness, performance (scan time, memory), error handling.

## Top 3 risks → proposed actions
1.
2.
3.

## Plan changes proposed (need Avra's OK)
```
