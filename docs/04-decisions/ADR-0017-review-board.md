# ADR-0017: Three-member review board and "nothing breaks main"

- Date: 2026-12-02
- Status: Accepted (extends ADR-0016)
- Asked Avra? Yes. He asked for a board of two agents plus himself that must all approve
  before a merge, more checks, labels, reviewer comments on GitHub, and a guarantee that
  merging one thing doesn't break another.

## Context
- **One account.** Claude Code pushes and opens PRs with Avra's own GitHub account, and
  GitHub never lets an author approve their own PR. A required-approvals rule can't express
  "two agents + Avra" with one account.
- **No merge queue.** GitHub's merge queue, the strongest "test exactly what will land"
  tool, isn't available for repos owned by a personal account (we tried; the API refuses
  the rule).

## Decision
**Review board.** A PR merges only when all three members say yes, each shown as a
required check:
| Member | Check | Says yes when |
| --- | --- | --- |
| Architect agent (cto-reviewer persona) | `review-architect` | It posts its review and verdict APPROVE |
| QA agent (qa-engineer persona, review-only) | `review-qa` | It posts its review and verdict APPROVE |
| Avra | `avra-approval` | The PR has the `avra-approved` label, added by Avra |

Agent reviews run in GitHub Actions (`ai-review.yml`) through Claude Code's GitHub Action
and post inline and summary comments as `github-actions[bot]`. Avra's approval is a label
because he can't formally approve his own PRs. Any new commit (other than merging `main`
in) removes the label, so approvals never go stale silently. **Agents never add
`avra-approved`.** Repo auto-merge is on, so a PR merges itself once everything is green.

**Nothing breaks main.**
- The ruleset requires branches to be **up to date with `main`** before merging. Every PR
  is therefore tested against the exact code it lands on.
- Required checks:
  - `backend`: lint, migrations up/down/up plus a drift check, tests
  - `web`: lint, types, build
  - `contract`: generated API types match the API
  - `e2e`: Postgres, API and worker, plus the whole Bruno collection
  - `conventions`: commit format, STATUS.md updated, RULESET_VERSION bumped when needed
  - `dependency-review`: no new high-severity vulnerable dependencies
- CI runs again on `main` after every merge.

**Labels.** `area/<pillar>` from changed paths and `size/XS…XL` from changed lines.
Informational only.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Checks + label gate + auto-merge (chosen) | Works with one account today; every member's verdict is visible and required | The label is a convention: with Avra's token, an agent *could* add it. CLAUDE.md forbids it, and the gate checks who added it |
| A separate GitHub "machine user" for agents | Avra can then formally approve; required approvals work natively | Needs a second GitHub account (Avra's decision, see OPEN_QUESTIONS Q7) |
| Merge queue | Tests the exact merge result, batches merges | Not available on personal-account repos |
| Required approvals only | Native | Impossible: author can't approve own PR |

## Consequences
- Every PR waits for CI (~3–5 min) and two AI reviews (a few minutes, using Avra's Claude
  plan limits).
- "Up to date with main" means updating a branch after every merge to `main`. Claude Code
  does this with `gh pr update-branch`, and the label survives it.
- **Reviewer checks.** They are added to the required list once the
  `CLAUDE_CODE_OAUTH_TOKEN` secret exists. Until then they skip with a warning so setup
  doesn't block work.
- **Switch to formal approvals** if Avra creates a machine user (Q7).
