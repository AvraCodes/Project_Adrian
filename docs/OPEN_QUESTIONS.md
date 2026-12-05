# Open questions for Avra

Format for each: context → options → recommendation → default if no answer → answer.
Ask Q1–Q4 at the start of M0 (in one message). Keep building with the defaults meanwhile.

---

## Q1 — What did "create a new db in Bruno" mean? *(M0, answered)*

**Context:** Bruno (usebruno.com) is an API client like Postman; it doesn't host databases.
**Options:**
- A) Postgres is the database (in Docker locally); Bruno holds a collection of API requests to
  test it. — Standard setup, matches ADR-0007.
- B) You meant a hosted database (e.g. Supabase or Neon) — then we need an account and a
  connection string.
- C) Something else.
**Recommendation:** A now; choose a hosted Postgres at deploy time (Q4).
**Default if no answer:** A.
**Answer (2026-12-02):** A — Postgres 16 in Docker locally, plus a Bruno collection for the API. The hosted database is part of Q4. → ADR-0007 Accepted.

## Q2 — Do we need login in v1? *(M0, answered)*

**Context:** Accounts add days of work and security risk. ADR-0008 proposes no login; reports
are reachable by unguessable links; monitoring needs site verification.
**Options:** A) No login in v1 (recommended) · B) Hosted auth (Clerk/Supabase) now.
**Default:** A.
**Answer (2026-12-02):** A — no login in v1. Add hosted auth before any public launch. → ADR-0008 Accepted.

## Q3 — Anthropic API key for AI features *(answered; key needed by M4)*

**Context:** A Claude Pro plan covers Claude Code but not API calls made by our app. The
notice grading/drafting needs an API key with credits from the Anthropic Console. Without it,
everything still works using rule-based fallbacks (ADR-0005).
**Options:** A) You add a key to your local `.env` (never committed) · B) Ship v1 without AI.
**Default:** B until a key exists.
**Update (2026-12-02):** No API keys for now (total AI budget $25); build M4 fully on fallbacks and mocks and ask again before any live call.
**Answer (2026-12-02):** A, but later. Avra adds a Console API key to the repo-root `.env` (that's the file `backend/src/adrian/config.py` reads) before M4, with `AI_DAILY_BUDGET_USD=5`. Until then everything is built on keyword fallbacks and works without AI. **Remind Avra at the end of M3.**

## Q4 — Hosting and domain *(answered; decide at M7)*

**Context:** We need: a Next.js host, a Python API + worker host that can run Chromium, and
Postgres. Candidates: Vercel (web) + Railway/Render/Fly.io (API + worker) + Neon/Supabase
(Postgres); or one small VM with Docker Compose.
**Constraint from the architecture review:** the worker should run in an **India region**
(e.g. Mumbai), because many sites show different consent banners by visitor country —
scanning from the US/EU would give wrong results. Screenshots will need S3-compatible
storage (e.g. Cloudflare R2) once API and worker run on separate machines.
**Recommendation:** decide at M7 after measuring scan time and memory.
**Default:** local only until asked.
**Answer (2026-12-02):** Decide at M7. Hard requirement: the worker runs in an actual **India region (Mumbai)**; Singapore does not count, because the point is seeing what Indian visitors see. At M7 compare, with **measured scan time, peak memory and monthly cost**:
- **B)** one Mumbai VM with Docker Compose (e.g. AWS Lightsail ap-south-1)
- **C)** Vercel (web) + Supabase in Mumbai (Postgres + Storage, replacing Neon + R2) + a Mumbai VM or container for the API and worker. Avra already uses Vercel and Supabase, so fewer new accounts than A.
Option A is dropped from the comparison.
**Decision (2026-12-04):** B, one VM with Docker Compose. Avra has no paid accounts but has Azure for
Students ($100 credit); its allowed regions are malaysiawest, eastasia, uaenorth, indiasouthcentral and
indonesiacentral, so the VM goes in **India South Central** (Hyderabad), the only Indian one. ADR-0026, guide
in `deploy/README.md`. Creating the VM is Avra's step (his account).

## Q5 — Real-site test list *(needed by M7)*

**Context:** We'll scan 30 real Indian sites to measure false positives. BrewWeb client sites
only with their permission.
**Ask:** which client sites may we include?
**Answer:** _pending_

## Q6 — Keep the GitHub repo public? *(kickoff, answered)*

**Context:** The repo was public; planning docs (PRD, pricing hypothesis, architecture) would be visible.
**Options:** A) Make it private · B) Keep it public.
**Answer (2026-12-02):** B — keep it public (Avra).

## Q7 — How does Avra approve PRs? *(asked 2026-12-02, answered)*

**Context:** Claude Code uses Avra's GitHub account, so GitHub won't let him formally approve
the PRs. Options were an `avra-approved` label as a required check, or a separate machine-user
account for the agents.
**Answer (2026-12-02):** Neither. Avra merges every PR himself; the merge is his approval.
The label gate and auto-merge were removed (ADR-0017).

## Q8 — AI reviewers in CI: token or not? *(asked 2026-12-02, answered)*

**Context:** In-CI reviewer agents need a model. The options were a Claude token, an
Anthropic API key, or a free alternative.
**Answer (2026-12-02):** No API keys for now (Avra's total AI budget is $25). We tried a free
option, GitHub Models via the workflow token, but `models.github.ai` currently answers a
plain "OK" to every request, so the reviewers don't actually review. **Parked by Avra; to
be addressed later.** Meanwhile Claude Code runs the architect and QA agents locally on
PRs and posts their reviews; CodeRabbit reviews PRs into `main`.


## Q9 — Pre-pilot network and queue hardening *(M1 review, answered)*

**Context:** The M1 review found that `canonical_origin` checks a hostname before httpx resolves it again, and its 5-second total budget can be exceeded by a slow-drip response. The queue also has no lease-owner token, so a worker that resumes after expiry can renew or complete a job claimed by another worker. These are proposed plan changes before public pilot traffic and longer M2 captures.
**Options:**
- A) Add a pre-pilot hardening task: pin canonical-origin connections to checked IPs (or use an equivalent checking proxy), enforce an absolute request deadline, and fence worker updates with a lease generation. Add regression tests for each.
- B) Defer these changes and accept the residual SSRF, request-duration and duplicate-worker risks until later hardening.
**Recommendation:** A, because the first two issues affect public URL handling and the third can cause overlapping M2 writes.
**If no answer:** Keep the current plan unchanged and do not represent canonical-origin network access as fully rebinding-safe; raise again before exposing public scan traffic.
**Answer (2026-12-02):** A, yes to all three. Built in PR #9 (ADR-0019): pinned, deadline-bound origin check and lease fencing by attempt number.

## Q10 — Run the scanner's browser tests in CI *(PR #8 review, answered)*

**Context:** CI never installed Chromium, so every M2 browser test (planted Meta Pixel, pre-ticked box, HTTP form action, service-worker and private-IP blocking) was skipped there and only ran locally.
**Options:**
- A) Add `playwright install --with-deps chromium` to the CI `backend` job (free on a public repo, ~1 min per run), and fail if the browser is missing.
- B) Keep CI unchanged; rely on local runs and reviews.
**Recommendation:** A, so the scanner's security and acceptance tests guard every merge.
**Answer (2026-12-02):** A. Added on `feat/m2-scanner` (PR #8), with `ADRIAN_REQUIRE_BROWSER=1` turning a missing browser into a failure.

## Q11 — Legal scope of the v1 checks (L1–L11) *(M3.1 legal check, answered)*

**Context:** Checking C01–C13 against the Act and Rules found that some checks claimed more than the text says (C01 link on every page, C12 naming trackers, C03 on enquiry forms, C06 first-layer reject). The compliance analyst wrote eleven decisions, L1–L11, with options and recommendations in `docs/03-compliance/DPDP_CHECKS.md` ("Open legal questions").
**Answer (2026-12-02):** Avra adopted all eleven recommendations (ADR-0020). A privacy lawyer reviews them before public launch.
**Follow-up:** the Rules quotes came from a Gazette facsimile (`VERIFY-SOURCE`); Avra chose to have Codex fetch the official MeitY / eGazette PDFs and compare.

## Q12 — Plan changes from the M3 review *(answered)*

**Context:** The M3 zoom-out review ([review-m3-2026-12-02.md](05-reviews/review-m3-2026-12-02.md)) proposes three plan changes.
**Options:**
- 1) Report data for action: `review_question`, `legal_basis`, `screenshot_url`, `fix_group` on findings, plus a no-cost `tip` result (M4/M5).
- 2) Move retention cleanup (7.4) to M6 and make it a launch gate.
- 3) M4 acceptance: atomic AI spend ledger with a concurrency test, and a measured 20-page time/memory baseline.
**Recommendation:** all three.
**Answer (2026-12-03):** 1 approved, built as task 3.8 on its own PR stacked on #11 (ADR-0021 there). 2 and 3 not approved: retention stays M7 task 7.4; M4 acceptance unchanged. The QA real-site probes go to Codex (HANDOFF Prompt F).

## Q13 — What monitoring v1 must include *(M7 review, 2026-12-04)*

**Context:** The user review found that agencies (the first buyers) would pay only with alerts, one list of all their sites, and a PDF they can brand. Today monitoring means keeping one bookmarked link per site, with no notification.
**Options:**
- A) Before launch, add three things:
  - a "your watched sites" list saved in the browser (no accounts);
  - a "Save as PDF" button with an optional "Prepared by" agency name;
  - email alerts when the score drops or a new issue appears.

  Email needs a provider account (e.g. Resend or Amazon SES; free tiers exist) and an address field on the monitor.
- B) Build only the browser-saved list and the PDF button now (no new accounts), and add email alerts after launch together with logins.

**Recommendation:** B now, and email alerts in the same milestone as logins (ADR-0008 says auth comes before public launch anyway).
**Default if no answer:** build B (UI only, easy to extend).
**Answer (2026-12-04):** B — the browser-saved list of watched sites plus a "Save as PDF" button with an optional "Prepared by" name now; email alerts later, with logins (Avra). ADR-0023.

## Q14 — Re-check ownership of monitored sites? *(M7 review, 2026-12-04)*

**Context:** Ownership is verified once. If the owner removes the tag, or the domain changes hands, scheduled scans and the screenshot exemption continue (CLAUDE.md rule 9 implies ownership should still hold).
**Options:**
- A) Re-check ownership before each scheduled scan (one extra request). After 2 failed checks in a row, pause the monitor and show "verification lost".
- B) Re-check once every 30 days.
- C) Keep it as it is.

**Recommendation:** A. It is cheap, and it matches rule 9.
**Default if no answer:** none. This is a policy call, so I'll wait.
**Answer (2026-12-04):** A — re-check ownership before each scheduled scan; pause the monitor after 2 failed checks in a row (Avra). ADR-0024.

## Q15 — Frontend component tests *(M7 review, 2026-12-04)*

**Context:** The report and monitor pages have no automated tests. CI only type-checks and builds them.
**Options:**
- A) Add Vitest with React Testing Library (dev-only dependencies) and test ReportView and the monitor page against recorded API answers.
- B) Add Playwright end-to-end tests of the web app in CI. This is heavier and changes a workflow file, so it needs your OK.

**Recommendation:** A now; B later if needed.
**Default if no answer:** none (it adds dependencies).
**Answer (2026-12-04):** A — Vitest + React Testing Library as dev-only dependencies (Avra). ADR-0025.

## Q16–Q20 — Brand and design *(design phase 1, 2026-12-04, answered)*

**Context:** the design audit and three brand directions (Clarity, Benchmark, Pagemap) for the
"lacks professionalism" brief. The full options were in the phase-1 design hand-off.
- **Q16 Direction:** Clarity, plus Benchmark's title block on the PDF cover; the page map stays out for now.
- **Q17 Mark:** adopt the soft chevron "A" with a lens, on an iris tile; accent iris #4B44D8, dark mode #A5A0FF.
- **Q18 Hero:** deadline-led, "Find the privacy gaps on your website before May 2027.", with the
  sub-line "…with proof for each issue and how to fix it"; tagline "Website privacy checks for India".
- **Q19 Security:** a quiet "Security: coming later" tag in the report's module control and one line on home.
- **Q20 Privacy contact:** no domain or company yet. The operator is Avra Paul, an individual,
  until a company is registered; never print a company name. Show "Contact: coming soon" until
  an address exists (a launch blocker), and add a "Last updated" line.

**Answer (2026-12-04):** as above (Avra). ADR-0027.

## Q21 — Which day in May 2027 do the duties start? *(round-2 compliance review, 2026-12-05)*

**Context:** The report already on `main` says "Most of these duties apply from 14 May 2027"
(`backend/src/adrian/api/routes/reports.py`, `DUTIES_APPLY_FROM`). Adopted decision L10 says to
show the month only until the start dates are verified. Secondary sources (Taxmann, Mondaq) say
the Act's main sections start **13** May 2027 under the commencement notification (reported as
G.S.R. 843(E)), which we could not read on an official host (MeitY/PIB pages refuse automated
fetches). The new home page and FAQ already say "May 2027" with no day.
**Options:**
- A) Show "May 2027" everywhere, with no day (matches L10). Small change to the API constant
  and four tests or fixtures.
- B) Keep a day, but only after someone opens the notification on eGazette or MeitY in a
  browser and confirms it.
**Recommendation:** A now; B later if the exact day matters to buyers.
**If no answer:** leave the report as is and change nothing in check logic (this is legal
wording, so it waits for Avra).
**Answer (2026-12-05):** A — show "May 2027" with no day (Avra). `DUTIES_APPLY_FROM` changed; L10 closed.

## Q22 — Order and scope after the M9 review *(zoom-out review, 2026-12-05, answered)*
DECISION NEEDED: what to build next, and whether two customer asks join v1.
Context: [review-m9-2026-12-05](05-reviews/review-m9-2026-12-05.md). The design stack shipped
ahead of M9 discovery (B1/B2) and scroll (C1), so real JavaScript-built sites still get
1-page scans.
Options:
  A) Freeze frontend polish; next: a small fix PR (relaunch → partial result, wider
     `recent_pages` masking), then `feat/m9-discovery`, then C1, then the §6 proof on the VM.
     Afterwards: answer needs-review questions → rescore, white-label PDF cover. Pros: scans
     become trustworthy first. Cons: no visible UI change for a few PRs.
  B) Keep the current mix of UI and scanner work. Pros: visible progress. Cons: polished
     reports on partial scans.
  Also: OK to add a worker `mem_limit` and heartbeat healthcheck to
  `deploy/docker-compose.prod.yml` (a deploy change)?
My recommendation: A, and yes to the deploy change.
If no answer: I'll start the small fix PR (no scope or deploy change in it).
**Answer (Avra, 2026-12-05):** A, and yes to the worker memory limit and healthcheck. See ADR-0028.
