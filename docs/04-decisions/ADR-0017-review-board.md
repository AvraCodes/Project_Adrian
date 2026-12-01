# ADR-0017: Review board, AI reviewers, and "nothing breaks main"

- Date: 2026-12-02
- Status: Accepted (amends ADR-0016)
- Asked Avra? Yes. He asked for more checks, labels, reviewer agents commenting on GitHub,
  and a guarantee that a merge doesn't break what's already on `main`. He decided that he
  merges every PR himself, so there is no approval label or approval check for him.

## Context
- **One account.** Claude Code pushes and opens PRs with Avra's GitHub account. GitHub
  never lets an author approve their own PR, so "required approvals" can't express
  "Avra approves". An approval label was tried and dropped: with one account, an agent
  could add it as easily as Avra.
- **No merge queue.** GitHub's merge queue, the strongest "test exactly what will land"
  tool, isn't available on personal-account repos (the API refuses the rule).

## Decision
**Who reviews.** Every PR gets three reviewers. One person merges.
| Reviewer | Where | Blocks merging? |
| --- | --- | --- |
| Architect agent (cto-reviewer persona) | `review-architect` check + PR comments (`ai-review.yml`) | Its check goes red on REQUEST_CHANGES; Avra decides |
| QA agent (qa-engineer persona, review-only) | `review-qa` check + PR comments | Same |
| CodeRabbit | PR comments on every PR and every new commit, any target branch (`.coderabbit.yaml`) | No, advisory |
| **Avra** | Reads the above and **merges by hand**; merging is his approval | Only Avra merges |

Agents never merge, never enable auto-merge, and never bypass the ruleset.

**Nothing breaks main.**
- The ruleset requires the branch to be **up to date with `main`** before merging, so every
  PR is tested against the exact code it lands on.
- Required checks:
  - `backend`: lint, migrations up/down/up plus a drift check, tests
  - `web`: lint, types, build
  - `contract`: generated API types match the API
  - `e2e`: Postgres, API and worker, plus the whole Bruno collection
  - `conventions`: commit format, STATUS.md updated, RULESET_VERSION really changed when
    checks or trackers change
  - `dependency-review`: no new high-severity vulnerable dependencies
- CI runs again on `main` after every merge, and those runs are never cancelled.

**Reviewer safety (public repo, untrusted PRs).**
- AI reviewers take their persona and CLAUDE.md from the **target** branch, so a PR can't
  rewrite its own reviewer.
- They write their verdict outside the checked-out code, so a PR can't plant one.
- They can read only the repo and their briefing, and the checkout doesn't keep the GitHub
  token.
- Third-party actions are pinned to commit SHAs; Dependabot keeps them current.

**Labels.** `area/<pillar>` from changed paths and `size/XS…XL` from changed lines.
Informational only.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| AI checks + CodeRabbit + Avra merges by hand (chosen) | Simple; the human decision is the merge click; reviews visible on every PR | Nothing technically stops a merge with a red AI check; that's Avra's call |
| Approval label as a required check | Approval visible as a check | One shared account means an agent could add it; extra workflow; Avra dropped it |
| Separate GitHub machine user for agents | Real GitHub approvals work | A second account to manage; unnecessary while Avra merges everything himself |
| Merge queue | Tests the exact merge result | Not available on personal-account repos |

## Consequences
- Every PR waits for CI (~1–3 min).
- AI reviews take a few minutes each and use Avra's Claude plan limits once the
  `CLAUDE_CODE_OAUTH_TOKEN` secret exists. Until then they skip with a warning; they are
  **not** required checks, so a skipped review never shows up as "approved".
- "Up to date with main" means updating each open PR after a merge (`gh pr update-branch`).
  Claude Code does that.
- **Workflow edits.** A PR that edits `.github/workflows/` runs its own edited workflows.
  Avra should read those diffs himself; they carry the `area/ci` label.
