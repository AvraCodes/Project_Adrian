# Open questions for Avra

Format for each: context → options → recommendation → default if no answer → answer.
Ask Q1–Q4 at the start of M0 (in one message). Keep building with the defaults meanwhile.

---

## Q1 — What did "create a new db in Bruno" mean? *(M0, open)*

**Context:** Bruno (usebruno.com) is an API client like Postman; it doesn't host databases.
**Options:**
- A) Postgres is the database (in Docker locally); Bruno holds a collection of API requests to
  test it. — Standard setup, matches ADR-0007.
- B) You meant a hosted database (e.g. Supabase or Neon) — then we need an account and a
  connection string.
- C) Something else.
**Recommendation:** A now; choose a hosted Postgres at deploy time (Q4).
**Default if no answer:** A.
**Answer:** _pending_

## Q2 — Do we need login in v1? *(M0, open)*

**Context:** Accounts add days of work and security risk. ADR-0008 proposes no login; reports
are reachable by unguessable links; monitoring needs site verification.
**Options:** A) No login in v1 (recommended) · B) Hosted auth (Clerk/Supabase) now.
**Default:** A.
**Answer:** _pending_

## Q3 — Anthropic API key for AI features *(needed by M4)*

**Context:** A Claude Pro plan covers Claude Code but not API calls made by our app. The
notice grading/drafting needs an API key with credits from the Anthropic Console. Without it,
everything still works using rule-based fallbacks (ADR-0005).
**Options:** A) You add a key to your local `.env` (never committed) · B) Ship v1 without AI.
**Default:** B until a key exists.
**Answer:** _pending_

## Q4 — Hosting and domain *(needed by M8)*

**Context:** We need: a Next.js host, a Python API + worker host that can run Chromium, and
Postgres. Candidates: Vercel (web) + Railway/Render/Fly.io (API + worker) + Neon/Supabase
(Postgres); or one small VM with Docker Compose.
**Constraint from the architecture review:** the worker should run in an **India region**
(e.g. Mumbai), because many sites show different consent banners by visitor country —
scanning from the US/EU would give wrong results. Screenshots will need S3-compatible
storage (e.g. Cloudflare R2) once API and worker run on separate machines.
**Recommendation:** decide at M7 after measuring scan time and memory.
**Default:** local only until asked.
**Answer:** _pending_

## Q5 — Real-site test list *(needed by M7)*

**Context:** We'll scan 30 real Indian sites to measure false positives. BrewWeb client sites
only with their permission.
**Ask:** which client sites may we include?
**Answer:** _pending_
