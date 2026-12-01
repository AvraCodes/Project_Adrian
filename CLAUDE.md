# CLAUDE.md — Operating manual for Project_Adrian

Read this file fully at the start of every session. It is the single source of truth for
*how* we work. The *what* lives in `docs/`.

---

## 1. What we are building (one paragraph)

**Adrian** is "Lighthouse for India's privacy law." A user pastes a website URL. Adrian opens
the site in a real browser, visits up to 30 public pages, and checks the parts of the
Digital Personal Data Protection (DPDP) Act 2023 and DPDP Rules 2025 that are visible from
the outside: forms that collect personal data without a notice, trackers that fire before
the visitor consents, a missing or incomplete privacy notice, no way to withdraw consent,
no grievance contact, and so on. It produces a score, a list of issues with screenshots,
plain-language fix steps, and an AI-drafted privacy notice. Verified site owners get
scheduled re-scans and a "what changed since last scan" view.

We are a startup. The first buyers are web agencies (who resell monitoring to clients) and
Indian SMEs / D2C brands. Most DPDP obligations apply from **14 May 2027**.

Full spec: `docs/00-vision/PRD.md`.

---

## 2. Where everything is

```
Project_Adrian/
├── CLAUDE.md                  ← you are here (how we work)
├── README.md                  ← how to run it
├── Makefile                   ← one-word commands: make dev, make test, make lint
├── docker-compose.yml         ← local Postgres
├── docs/
│   ├── 00-vision/PRD.md               ← what and why, users, scope
│   ├── 01-architecture/ARCHITECTURE.md ← stack, folders, data model, API, flows
│   ├── 02-plan/IMPLEMENTATION_PLAN.md  ← milestones, tasks, acceptance criteria
│   ├── 03-compliance/DPDP_CHECKS.md    ← every check, its legal basis, how it is detected
│   ├── 04-decisions/                   ← one file per decision (ADR) + README index
│   ├── 05-reviews/                     ← zoom-out reviews (CTO / user / QA / backend)
│   ├── 06-process/WORKFLOW.md          ← git, branches, commits, PRs, asking protocol
│   ├── STATUS.md                       ← living progress board (update every PR)
│   └── OPEN_QUESTIONS.md               ← questions for Avra, with context + answers
├── apps/web/                  ← PILLAR: frontend (Next.js)
├── backend/                   ← PILLARS: api, db, worker, scanner, ai, checks, storage, reporting (Python)
├── fixtures/sites/            ← PILLAR: fake websites with planted violations, for tests
├── bruno/                     ← PILLAR: API collection (Bruno) for manual API testing
└── .claude/
    ├── agents/                ← sub-agent definitions
    └── skills/                ← project skills (add-check, ship-pr, zoom-out-review)
```

---

## 3. Golden rules (non-negotiable)

1. **Plan before code.** Before any task, read the relevant section of
   `docs/02-plan/IMPLEMENTATION_PLAN.md` and state in one short paragraph what you will
   change and which files you will touch.
2. **Surgical changes.** Change only what the task needs. No drive-by refactors, no renaming
   things that work, no reformatting files you did not otherwise touch. If you spot something
   else worth fixing, write it in `docs/STATUS.md` under "Noticed, not fixed".
3. **Don't over-engineer.** No abstraction until the third copy. No new dependency without a
   one-line reason in the PR. No microservices, no message brokers, no Kubernetes. Boring
   tech wins.
4. **Ask when a decision is Avra's.** Follow the asking protocol in §6. Never guess on money,
   accounts, legal meaning, deployments, GitHub Actions, or scope.
5. **Never invent law.** Every check cites its basis in `docs/03-compliance/DPDP_CHECKS.md`.
   Section numbers and rule numbers must be verified against the official text, not memory.
   If unsure, mark `VERIFY` and ask. Adrian is a *gap finder*, not legal advice; the UI says so.
6. **Tests prove it.** A feature is done when its acceptance criteria in the plan pass, tests
   are green (`make test`), and lint is clean (`make lint`). Show the command output; never
   claim "should work".
7. **Leave a trail.** Every decision → an ADR in `docs/04-decisions/`. Every PR → update
   `docs/STATUS.md`. Every milestone → a zoom-out review in `docs/05-reviews/`.
8. **Secrets never enter git.** `.env` is git-ignored; `.env.example` lists every variable
   with a comment.
9. **Respect the sites we scan.** Only public pages, max 30 per scan, a real user agent
   string that names Adrian, polite delays, honour `robots.txt` disallow rules. Monitoring
   (scheduled scans) only for sites whose owner has verified ownership.
10. **Never weaken the network guard** (`scanner/net_guard.py`, ADR-0010). Every URL and
    every browser request goes through it. `ALLOW_PRIVATE_TARGETS=true` is for tests only.
11. **Checks stay pure** (ADR-0011): no database, network or AI calls inside `checks/`.
    AI work happens in the enrich stage.
12. **Bump `RULESET_VERSION`** in any PR that changes check logic, severities or the tracker
    list (ADR-0013), and say so in the PR.
13. **We practise what we sell.** Store as little as possible, apply the retention rules,
    never fill in or submit forms on scanned sites.

---

## 4. Code style — write for a reader who is new

The test: someone who has never seen this repo should open any file and, from the comments
alone, picture what happens.

- **Every file starts with a header comment**: what this file is for, and where it sits in
  the bigger flow. Example:

  ```python
  """
  Tracker detector.

  Big picture: the crawler hands us every network request a page made *before* the
  visitor clicked anything. We compare each request's domain against a list of known
  tracking companies. If Meta's pixel loaded before consent, that is a finding.

  Input:  list of RequestRecord (from scanner/crawler.py)
  Output: list of TrackerHit (used by checks/c05_trackers_before_consent.py)
  """
  ```

- **Comment blocks, not lines.** Above each meaningful block, one or two plain sentences on
  *what* the block does and *why*. Use everyday words ("we wait for the page to settle so
  late scripts get a chance to load"), not jargon ("await network idle state").
- Don't comment the obvious (`i += 1  # add one`).
- Names say what things are: `requests_before_consent`, not `rbc`.
- Small functions (aim < 40 lines). One file = one idea.
- Python: type hints everywhere, Pydantic models at boundaries, `ruff` for lint + format.
- TypeScript: `strict` mode, no `any`, types for API shapes come from the generated OpenAPI
  types (see ARCHITECTURE §6).
- Errors: fail loudly in dev, show a friendly message to the user, log the technical detail.

---

## 5. How we use sub-agents

You (the main session) are the **tech lead**: you hold the plan, split work, brief
sub-agents, review what they return, and own git. Sub-agents start with no memory, so every
brief must include: the goal, the exact files in scope, the acceptance criteria, the
relevant doc sections to read, and "do not touch anything else".

| Agent | Use it for | Writes code? |
| --- | --- | --- |
| `backend-engineer` | API, DB models, migrations, worker, scanner, checks | Yes |
| `frontend-engineer` | Next.js pages and components | Yes |
| `integration-engineer` | API contract, generated TS types, Bruno collection, end-to-end wiring | Yes (glue only) |
| `compliance-analyst` | DPDP check definitions, legal basis, wording shown to users | Docs only |
| `qa-engineer` | Test plans, fixture sites, running tests, finding bugs | Tests + fixtures |
| `cto-reviewer` | Zoom-out: architecture, risk, scope, tech debt | No (review only) |
| `user-advocate` | Zoom-out: is this clear and useful to an agency owner / SME? | No (review only) |

Rules:
- Don't spawn a sub-agent for a 5-minute task you can do directly.
- At most 2 code-writing sub-agents at once, and never on the same files.
- Review every sub-agent diff yourself before committing. You own the commit.

---

## 6. Asking protocol (when and how to ask Avra)

**Ask before:** spending money or creating accounts; adding GitHub Actions / workflows;
deploying anywhere; changing the stack or adding a major dependency; any legal interpretation;
changing scope or the plan's order; deleting data or files that weren't created this session;
anything hard to undo.

**Don't ask about:** naming inside the code, file layout within a pillar, small UI details
that are easy to change — decide, note it, move on.

**Format** (also log it in `docs/OPEN_QUESTIONS.md`):

```
DECISION NEEDED: <one line>
Context: <what we're building right now and why this came up>
Options:
  A) <option> — pros / cons
  B) <option> — pros / cons
My recommendation: <A or B> because <reason>
If no answer: I'll continue with <safe default> and keep it easy to switch.
```

When Avra answers, record the answer in OPEN_QUESTIONS.md and, if it's a real decision, write
an ADR.

---

## 7. Git, commits, PRs (summary — full rules in docs/06-process/WORKFLOW.md)

- `main` is always runnable. Never commit directly to `main`.
- Branch per task: `feat/m2-crawler`, `fix/scan-timeout`, `docs/adr-queue`, `chore/lint`.
- Conventional commits, small and focused: `feat(scanner): record requests made before consent`.
- One PR per task group. PR body uses `.github/pull_request_template.md`: stage, done, left,
  next steps, how to test, decisions, risks.
- Open PRs with `gh pr create`, assign to `AvraCodes`, turn on auto-merge
  (`gh pr merge --auto --merge`), and post the link to Avra.
- **Review board (ADR-0017):** a PR merges only when CI is green, both AI reviewers
  (`review-architect`, `review-qa`) approve, and Avra adds the `avra-approved` label.
  Fix every REQUEST_CHANGES finding with a new commit. When `main` moves, run
  `gh pr update-branch` so the PR is tested against the latest `main`.
- **Agents NEVER add the `avra-approved` label, never remove a required check, and never
  merge by hand or bypass the ruleset.** Avra's approval is his alone.
- **Do not create or edit anything under `.github/workflows/` without asking first.**

---

## 8. Zoom-out reviews (periodic)

At the end of every milestone, and after every ~5 merged PRs, stop building and run the
`zoom-out-review` skill: CTO, user, QA and backend perspectives, written to
`docs/05-reviews/review-<milestone>-<YYYY-MM-DD>.md`. Surface the top 3 risks to Avra in chat. Adjust the
plan only with his OK.

---

## 9. Commands

```
make setup      # install backend (uv) + frontend (pnpm) deps, Playwright browser
make db         # start Postgres in Docker
make migrate    # apply Alembic migrations
make dev        # run API + worker + web together
make test       # backend pytest + frontend checks
make lint       # ruff + eslint + type checks
make types      # regenerate TS API types from FastAPI OpenAPI
```

(These are created in milestone M0. Keep this list in sync with the Makefile.)

---

## 10. Definition of done (every task)

- [ ] Acceptance criteria from the plan met, shown with real command output
- [ ] Tests added/updated and green; lint clean
- [ ] Comments explain the new blocks in plain words
- [ ] Docs touched if behaviour changed (ARCHITECTURE, DPDP_CHECKS, README)
- [ ] ADR written if a decision was made
- [ ] `docs/STATUS.md` updated
- [ ] PR opened with the template filled in
