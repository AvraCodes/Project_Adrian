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
- Post the PR link to Avra in chat with a 3-line summary. Wait for his merge unless he has
  said you may merge.
- After merge: delete the branch, pull `main`, update `docs/STATUS.md` if not done in the PR.

## 4. GitHub automation

Do **not** add or change `.github/workflows/*`, branch protection, secrets, or repo settings
without asking Avra first (CLAUDE.md §6). The PR template file is fine to keep updated.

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
