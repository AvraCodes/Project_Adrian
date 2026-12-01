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

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`. Pillars: `web`, `api`, `db`,
`worker`, `scanner`, `checks`, `ai`, `reporting`, `fixtures`, `bruno`, `docs`, `repo`.

Examples:
- `feat(scanner): record requests made before any click`
- `test(checks): add pass and fail cases for C04 pre-ticked boxes`
- `docs(adr): add ADR-0003 postgres job queue`

Rules: commit when a step works and tests pass; never commit `.env`, secrets, `node_modules`,
`.venv`, screenshots from real sites, or generated media.

## 3. Pull requests

- Open with `gh pr create --base main --assignee AvraCodes` using the template in
  `.github/pull_request_template.md`.
- Title = the change in plain words, prefixed with the milestone: `M2: scanner captures forms,
  cookies and trackers`.
- The body must say: **stage** (milestone + %), **what's done**, **what's left**, **next
  steps**, **how to test** (exact commands), **decisions made** (ADR links), **risks / open
  questions**, screenshots for UI.
- Keep PRs reviewable: aim for under ~400 changed lines excluding generated files. Split if
  bigger.
- Turn on auto-merge right after opening: `gh pr merge <n> --auto --merge` (merge commits,
  not squash, so stacked PRs stay clean).
- Post the PR link to Avra in chat with a 3-line summary.
- After merge: the branch is deleted automatically; pull `main`; `gh pr update-branch` every
  other open PR so it is re-tested against the new `main`.

### Review board: who must say yes (ADR-0017)

| Member | Required check | How they say yes |
| --- | --- | --- |
| Architect agent (cto-reviewer) | `review-architect` | AI review in GitHub Actions, verdict APPROVE |
| QA agent (qa-engineer, review-only) | `review-qa` | AI review in GitHub Actions, verdict APPROVE |
| Avra | `avra-approval` | Avra adds the `avra-approved` label |

Agents post inline and summary comments as `github-actions[bot]`. A REQUEST_CHANGES
verdict fails that check; fix it with a new commit, and the reviewers run again. Any new
commit removes `avra-approved`, except merging `main` into the branch. **Agents never add
that label.**

### Checks that must pass (all required on `main`)

| Check | What it proves |
| --- | --- |
| `backend` | ruff clean; migrations go up, down and up; models match migrations; pytest green |
| `web` | eslint, tsc and `next build` pass |
| `contract` | `apps/web/src/lib/api-types.ts` matches the API (`make types` was run) |
| `e2e` | Postgres + API + worker start, and every Bruno request passes its assertions |
| `conventions` | conventional commits; `docs/STATUS.md` updated; `RULESET_VERSION` bumped when checks/trackers change |
| `dependency-review` | no new dependency with a known high-severity vulnerability |

The ruleset also requires the branch to be **up to date with `main`**. A PR is always
tested against the exact code it will land on. That is how we make sure a merge can't break
something already on `main`. CodeQL and Dependabot run too. Labels (`area/*`, `size/*`) are
added automatically and never block.

## 4. GitHub automation

Workflows live in `.github/workflows/` (`ci.yml`, `ai-review.yml`, `approval-gate.yml`,
`labels.yml`). Do **not** add or change workflows, rulesets, branch protection, secrets or
repo settings without asking Avra first (CLAUDE.md §6). The PR template file is fine to
keep updated.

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
