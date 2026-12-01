# Workflow — git, PRs, reviews, asking

## 1. Branches

- `main`: always runnable, only changed through merged PRs.
- One branch per task group, cut from the latest `main`:
  - `feat/<milestone>-<topic>` e.g. `feat/m2-scanner`
  - `fix/<topic>` · `docs/<topic>` · `chore/<topic>` · `test/<topic>`
- Keep branches short-lived (1–2 days). Rebase on `main` before opening the PR.

## 2. Commits

Conventional Commits, present tense, one logical change each:

```
<type>(<pillar>): <what changed, in plain words>

<optional body: why, and anything a reviewer should know>
```

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci` (also accepted by the CI check: `perf`, `build`, `revert`). Pillars: `web`, `api`, `db`,
`worker`, `scanner`, `checks`, `ai`, `reporting`, `fixtures`, `bruno`, `docs`, `repo`.

Examples:
- `feat(scanner): record requests made before any click`
- `test(checks): add pass and fail cases for C04 pre-ticked boxes`
- `docs(adr): add ADR-0003 postgres job queue`

Rules: commit when a step works and tests pass; never commit `.env`, secrets, `node_modules`,
`.venv`, screenshots from real sites, or generated media.

## 3. Pull requests

- Open with `gh pr create --base <base> --assignee AvraCodes` using the template in
  `.github/pull_request_template.md`. The base is `main`, or, while the PR below it is still
  waiting for review, that PR's branch (**stacked PRs**, so work doesn't stall). When a
  base branch is updated, merge it into the branches stacked on top (never force-push a
  branch that has a PR). When the PR below merges, GitHub moves the next PR's base to `main`.
- Title = the change in plain words, prefixed with the milestone: `M2: scanner captures forms,
  cookies and trackers`.
- The body must say: **stage** (milestone + %), **what's done**, **what's left**, **next
  steps**, **how to test** (exact commands), **decisions made** (ADR links), **risks / open
  questions**, screenshots for UI.
- Keep PRs reviewable: aim for under ~400 changed lines excluding generated files. Split if
  bigger.
- Post the PR link to Avra in chat with a 3-line summary.
- **Only Avra merges.** Agents never merge, never turn on auto-merge, never bypass the
  ruleset. Use "Create a merge commit" (not squash) so stacked PRs stay clean.
- After merge: the branch is deleted automatically; pull `main`; run `gh pr update-branch`
  on every other open PR so it is re-tested against the new `main` (the ruleset requires
  PRs to be up to date).

### Reviews on every PR (ADR-0017)

| Reviewer | Where it shows up |
| --- | --- |
| Architect agent (cto-reviewer persona) | `review-architect` check + inline and summary comments |
| QA agent (qa-engineer persona, review-only) | `review-qa` check + inline and summary comments |
| CodeRabbit | Comments on every PR and every new commit, any base branch |
| Avra | Reads the reviews, decides, merges |

Fix every real finding with a new commit and reply on the comment thread. If a finding is
wrong, reply with the evidence instead of changing code.

### Required checks (ruleset on `main`)

| Check | What it proves |
| --- | --- |
| `backend` | ruff clean; migrations go up, down and up; models match migrations; pytest green |
| `web` | eslint, tsc and `next build` pass |
| `contract` | `apps/web/src/lib/api-types.ts` matches the API (`make types` was run) |
| `e2e` | Postgres + API + worker start, and every Bruno request passes its assertions |
| `conventions` | conventional commits; `docs/STATUS.md` updated; `RULESET_VERSION` really bumped when checks/trackers change |
| `dependency-review` | no new dependency with a known high-severity vulnerability |

The branch must also be **up to date with `main`**, so a PR is always tested against the
exact code it lands on. That is how we keep a merge from breaking something already on `main`.

## 4. GitHub automation

Workflows live in `.github/workflows/` (`ci.yml`, `ai-review.yml`, `labels.yml`), CodeRabbit
in `.coderabbit.yaml`. Do **not** add or change workflows, rulesets, branch protection,
secrets or repo settings without asking Avra first (CLAUDE.md §6). The PR template file is fine to keep updated.

## 5. Status board

`docs/STATUS.md` is updated in every PR: milestone progress, what's done, in progress, next,
blockers, "noticed, not fixed", and links to the latest review.

## 6. Zoom-out reviews

Cadence: end of every milestone + every ~5 merged PRs. Procedure: `.claude/skills/zoom-out-review/SKILL.md`.
Output: `docs/05-reviews/review-<milestone>-<YYYY-MM-DD>.md`.

## 7. Asking Avra

See CLAUDE.md §6 for when and the exact format. Every question and answer is logged in
`docs/OPEN_QUESTIONS.md` with a number (Q1, Q2, …), date, context, options, recommendation and
the final answer.
