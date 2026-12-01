# ADR-0013: Ruleset versions and finding fingerprints

- Date: 2026-12-02
- Status: Accepted
- Asked Avra? No.
- Source: architecture review F5

## Context
Monitoring promises "what changed since last scan." If we improve a check or the tracker
list between scans, users would see fake new or fixed issues. Matching findings across scans
also needed a precise definition.

## Decision
- `RULESET_VERSION` (calendar style, e.g. `2026.12.1`) is stored on every scan. Bump it in
  any PR that changes check logic, severities or the tracker list.
- Every finding gets a `fingerprint` = hash of `check_id` + page path + the evidence that
  identifies the problem (tracker domain, form field name, checkbox name). Screenshots,
  timestamps and wording never go into the fingerprint.
- Diff compares fingerprints. If the two scans have different ruleset versions, the response
  sets `ruleset_changed=true` and the UI explains: "Some changes come from our updated checks,
  not from your site."

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Version + fingerprint (chosen) | Honest diffs; cheap; explainable | Devs must remember to bump the version (PR checklist reminds them) |
| Re-run new rules on old evidence | Perfect comparisons | Old evidence may lack new fields; more complexity |
| Compare by title/text | Trivial | Breaks whenever wording changes |

## Consequences
A test asserts fingerprints are stable when only wording or screenshots change.
