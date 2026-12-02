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
| Architect agent (cto-reviewer persona) | `review-architect` check + PR comment (`ai-review.yml`, GitHub Models, free) on every PR and push | Its check goes red on REQUEST_CHANGES; Avra decides |
| QA agent (qa-engineer persona, review-only) | `review-qa` check + PR comment, same | Same |
| CodeRabbit | PR comments on PRs **into `main`**, once when opened; re-review on request (`.coderabbit.yaml`) | No, advisory |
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

**Free, no API keys (Avra, 2026-12-02: AI budget is $25 in total).**
- **Our two reviewers** run on **GitHub Models** with the workflow's own token
  (`models: read`): no key, no bill, daily rate limits.
- **Big PRs** are reviewed in up to 4 chunks, code first; anything beyond that is listed as
  "not reviewed".
- **If the free quota runs out**, the reviewer warns and passes. It never blocks work.
- **CodeRabbit's** free reviews are limited, so it reviews only PRs into `main`, once.

**Reviewer safety (public repo, untrusted PRs).**
- The persona, the golden rules **and the review script itself** come from the **target**
  branch, so a PR can't rewrite its own reviewer.
- The model gets no tools: the script sends text and posts the model's text as a comment;
  nothing the model says is run.
- The checkout doesn't keep the GitHub token.
- Third-party actions are pinned to commit SHAs; Dependabot keeps them current.

**Labels.** `area/<pillar>` from changed paths and `size/XS…XL` from changed lines.
Informational only.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| AI checks on GitHub Models + CodeRabbit + Avra merges by hand (chosen) | Free; the human decision is the merge click; reviews visible on every PR | Small free model and an ~8k-token window: shallower than Claude, so big PRs are chunked; nothing technically stops a merge with a red AI check (Avra's call) |
| Claude Code GitHub Action | Strongest reviews, inline comments, can read the whole repo | Needs a token on Avra's Claude plan; skipped for now (budget) |
| Gemini CLI action / Qodo | Free tiers exist | Need a Google AI Studio key or an app install plus OSS approval |
| Approval label as a required check | Approval visible as a check | One shared account means an agent could add it; extra workflow; Avra dropped it |
| Separate GitHub machine user for agents | Real GitHub approvals work | A second account to manage; unnecessary while Avra merges everything himself |
| Merge queue | Tests the exact merge result | Not available on personal-account repos |

## Consequences
- Every PR waits for CI (~1–3 min).
- AI reviews take under a minute each. They are **not** required checks, so a skipped or
  rate-limited review never blocks work. The model can be changed without code edits via
  the repo variable `AI_REVIEW_MODEL`.
- Claude Code (locally) still runs the full architect and QA agents on big or risky PRs and
  posts their findings, as it did for #1–#3.
- "Up to date with main" means updating each open PR after a merge (`gh pr update-branch`).
  Claude Code does that.
- **Workflow edits.** A PR that edits `.github/workflows/` runs its own edited workflows.
  Avra should read those diffs himself; they carry the `area/ci` label.
