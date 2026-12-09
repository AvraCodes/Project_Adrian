# Status board

*Update in every PR. Newest information at the top of each section.*

**Current milestone:** M7 — Hardening (in progress; the real-world run waits for the Q5 site list)
**Last review:** [M9 + frontend round 2, 2026-12-05](05-reviews/review-m9-2026-12-05.md).
Top risks: partial scans on real sites (M9 B1/B2, C1, VM memory), a failed browser relaunch
fails the scan and `recent_pages` masking misses some tokens, and needs-review findings can't
be answered so the score can't move. Earlier: [M7](05-reviews/review-m7-2026-12-04.md) +
[Codex](05-reviews/review-m7-codex-2026-12-04.md).

## Milestones

| Milestone | Status | PR |
| --- | --- | --- |
| M0 Bootstrap | Done — merged | #2 |
| M1 Data model, scan API, queue | Done — merged | #5 |
| M2 Scanner | Done — merged | #8, #9 |
| M3 Checks engine | Done — merged | #11, #13 |
| M4 AI assist | Done — merged | #14 |
| M5 Report UI | Done — merged | #15 |
| M6 Monitoring + diff | Done — merged | #17 |
| M7 Hardening | In progress: 7.3, 7.4, 7.6 and measurements done; 7.1–7.2 wait for Q5 | |
| M8 Demo + launch prep | Not started | |
| M9 Real sites ([plan](02-plan/M9_REAL_SITES_PLAN.md)) | In progress: A, D, E1, E3 and design round 2 merged; B1 merged (#49); B2–B5 in review; C1 (scroll), E2, E4, E5 and the §6 proof open | #38, #39, #40–#46 |

## Done
- **Live scan view: a site map that draws itself** (`feat/live-scan-map`, Avra: "use a
  generative layout"): each page read becomes a page glyph on an SVG map grown from the
  home page (deterministic seeded layout, sections as branches), marked for forms, trackers
  before a click, cookie banner, notice link or "couldn't read"; a "What we noticed" feed in
  plain words (observations, never verdicts), tallies under the progress bar, an idle state
  while finding pages and a sweep while checking. CSS + SVG only, reduced motion static,
  only stage changes announced. Old APIs fall back to the ticker. An unknown or expired
  report link now says "This report is no longer available". First Load JS 129 kB (+6).
- **Polish round** (`feat/polish-round`, from a user-advocate review): 404 and error pages;
  each report's tab title (and saved PDF name) names the site and date; "These checks
  didn't run" lists check titles, not IDs, and no longer promises a contact that doesn't
  exist; "Save as PDF", "Add your name to the PDF", "Check again", "Verify now" (one name
  per action); "Scan now" can't start two scans; watched-site pages say "watched site", not
  "monitor", load with skeletons, and a missing one says so plainly; screenshots open in a
  new tab; breadcrumb starts at Adrian; footer links "What Adrian checks"; clearer
  needs-review and empty-draft wording.
- **Automation report** (`docs/automation-report`): `docs/06-process/AUTOMATION_REPORT.md`
  walks through how the project is automated: prompting, agents and sub-agents, skills, PRs,
  CI, code review and resolving comments, labels, Dependabot, merging, deploying, the paper
  trail, and what works and what doesn't. Notes that the in-CI AI review checks pass without
  reviewing (Q8).
- **M9 B2–B5, spend the page budget well** (`feat/m9-discovery-2`): discovery reads at most
  4 sitemaps (robots.txt `Sitemap:` lines, else `/sitemap.xml`; one index level; `.gz`
  capped at 5 MB unpacked; regex over `<loc>`) and adds up to 8 legal/contact pages they
  list (`scanner/sitemaps.py`). One shared dedupe rule (`page_key`): host without `www.`,
  path without trailing slash, and only `p`, `page_id`, `lang`, `hl` from the query (whole
  query on `/` and `.php`-style pages; contact/legal pages keep up to 3 query versions). At
  most 3 captured pages per template bucket (first path segment, locale skipped; legal
  pages exempt); `/account`, `/cart`, `/checkout`, `/login`, `/wishlist` rank last. When
  nothing named a notice, `/privacy-policy`, `/privacy`, `/policies/privacy-policy`,
  `/pages/privacy-policy` are tried (page must mention privacy, so an SPA shell doesn't
  count); a probe's 404 is never a broken link. No check logic changed, no ruleset bump.
- **Line art missing in production** (`fix/web-public-files`): the web image never copied
  `apps/web/public`, so `/hairline/*.js` and the app icons answered 404 on the pilot (the
  figures stayed blank). One `COPY` line in `deploy/web.Dockerfile`; checked by building the
  image and fetching the files from it.
- **M9 B1, links built by JavaScript** (`feat/m9-discovery`, ADR-0028 order): capture reads
  every link on each rendered page (at most 300, with its words) and hands them to a
  `CaptureQueue` (scanner/crawler.py). New same-site, robots-allowed page links join the
  queue with discovery's importance ranking, so a JS-only privacy link found on the home
  page is captured next; files (PDF, images) and known URLs are skipped and the total stays
  within the page cap. Each new link is checked first (`LinkChecker`: headers only,
  on-site redirects followed hop by hop with robots.txt checked on each), so the browser never
  opens a disallowed page, an error page or a file. "Pages found" counts the new pages. Fixture `spa-shop` (no links in
  its HTML) now gets its privacy, contact and grievance pages captured. Links aren't stored.
- **Review M9 fixes** (`fix/review-m9`, ADR-0028, Avra's Q22 answer): a browser that fails to
  restart mid-scan (out of memory) now keeps the pages already read as a partial scan; the
  live view's `recent_pages` also masks JWTs, base64 tokens, percent-encoded tokens,
  double-encoded emails and phone numbers; "Check again" says how long ago the site was
  checked instead of a fixed "15 minutes". Deploy: the worker is capped at 700 MB (1 GB with
  swap), beats a heartbeat every loop round, restarts itself after 15 minutes without one,
  and Docker shows its health. Backend 616 passed, web 85 passed.
- **"May 2027", no day** (`fix/may-2027`, Avra's answer to Q21 / L10): the report's
  `duties_apply_from` is now "May 2027", matching the home page and FAQ. Tests and fixtures
  updated; no check logic changed, so no ruleset bump.
- **Check again** (`feat/recheck`, asked for by Avra): the report toolbar and every row on
  Recent scans can start a fresh scan of the same site and open it. Reuses the API's
  existing de-duplication (a site checked in the last ~15 min hands back that scan; the
  report then says when to try). No API change. Web tests 82 pass.
- `/checks` (`feat/checks-page`, round-2 plan PR 5): every check as look for → what you'll
  see → how to fix, legal basis last (from the API only), grouped "Adrian proves it" /
  "Adrian flags it, you confirm", anchors `#c01`…, hourly revalidation with the built-in
  list as fallback. The "what you'll see" and "how to fix" wording in
  `lib/check-guides.ts` was signed off by the compliance-analyst (2d718a2). First Load JS
  102 kB.
- Live scan view (`feat/live-scan`, round-2 plan PR 4): site name, stage line derived on
  the client ("Finding pages → Reading pages 7 of 18 → Checking → Scoring"), progress bar,
  five fixed ticker rows of the last pages read (`recent_pages`, optional until the API PR
  lands), "Usually a few minutes. Safe to leave…" with Copy link, a queued state, and the
  lens moving over a page outline. Only stage changes are announced. The header mark draws
  once on load. Everything is still under reduced motion (`make web-check`). First Load JS:
  `/scan/[id]` 122 kB.
- Wide layout and two-column report (`feat/wide-report`, round-2 plan PR 2): frame up to
  100rem with clamp gutters; at ≥1100px the report has a rail (score object, "Fix these
  first", a sticky section index that marks where you are) and findings on the right, with
  the proof beside the claim on wide cards; text ≤ 72ch; print one column. Open round-2
  notes applied (M9 plan §11 F): blocked report hides PDF/Watch, keeps pages, focuses its
  heading and copies only `AdrianBot`; no duplicate print header or running footer; "Score
  based on N of M pages" with every score; `evidence.pages` listed; only the scan page
  writes Recent scans; no `.ico`. Report regression snapshot; `make web-check` (Python
  Playwright) asserts the §7 layout rules. First Load JS: `/` 109 kB, `/scan/[id]` 121 kB.
- Recent scans (`feat/recent-scans`, plan §6): every scan this browser starts or opens is
  remembered in localStorage (one entry per site, newest first, at most 20, dropped after
  90 days like the API's data); "Recent" chips under the home page's field, a `/recent`
  page (open, remove, clear with a confirm), a header link and a "Recent scans / site"
  breadcrumb on reports. Nothing is sent to the server. Fixes "I scanned outbox.vc and
  couldn't find it again".
- Report redesign (`feat/report-redesign`): score object with a drawn score bar (hatched
  review items, hidden table for screen readers) and "Fix these first" inside it;
  `SeverityTag` (shape + word) and `CertaintyTag` (solid "Problem" / dashed "Needs review")
  as separate signals; finding cards with an "Evidence" disclosure; actions in one toolbar
  ("Download PDF", "Watch this site", "Prepared by" panel); section index on wide screens;
  "We couldn't check this site" state with the scanner's user agent and "Scan again";
  partial-scan note as a callout above the score; quiet "Security: coming later" tag;
  print cover with a title block, running footer and page numbers (Chrome), evidence URLs
  printed, folds forced open.
- Brand foundation (`feat/brand-foundation`, ADR-0027 "Clarity"): light + dark tokens with
  type roles, Inter via `next/font`, `Logo`, favicon / app icons / sharing card / manifest,
  site header (current place marked, phone menu) and footer, `Button` (primary / secondary /
  quiet, `ButtonLink`), `TextInput`, `Callout`, `Skeleton`, `EmptyState`; privacy page as a
  dated document naming the operator (Avra Paul), contact "coming soon".
- Frontend round 2, point 2a: `GET /api/scans/{id}` returns `recent_pages`, the last 5 pages a
  running scan read, as short paths (no host/query/fragment; emails and token-like segments
  masked). Empty outside a run. Reads only the URL column; one cheap query per poll.
- M9 A (trust the evidence): pages that aren't the real site (HTTP 401/403/429/5xx, bot-check
  pages like Cloudflare's "Just a moment...", Chromium error pages, empty shells) are kept with
  a plain `capture_error` and skipped by every check (`scanner/blocking.py`). A site whose home
  page or most pages are walled off finishes with no score, no findings, no AI spend and a note
  on how to allow AdrianBot. A 429 is retried once after Retry-After (≤ 20 s), the pace drops
  to 3 s, and a second 429 stops the scan with a note. robots.txt Crawl-delay is honoured (≤ 5
  s). C01's broken-link rule counts only 404/410. Sites that never answer get "didn't answer
  within 5 seconds… may not accept visitors from India". RULESET 2026.12.9.
  Review fixes: Retry-After dates are read; a retry never waits less than the Crawl-delay;
  after discovery is told to stop, capture visits nothing (and starts no browser); hidden
  inputs don't make an empty page look real; only 404/410 read as "not found"; a notice we
  couldn't open is a C01 tip, not a pass; the bot-wall note gives no allow rule until
  `SCAN_EGRESS_IP` is set; the note says when two walls in a row stopped the scan.
- M9 E3 (check-wording false positives, stacked on A): "SharePoint" is no longer consent
  wording, pincode-only delivery boxes aren't personal data, and C09 skips adult forms
  (franchise, careers) and product titles like "pre-teen". RULESET 2026.12.10.
- M9 E1 + B14 + B17 (report noise, stacked on E3): C03 and C09 give one finding per form,
  not per page. Forms are grouped by where they send data (an action that is just the page
  itself, or a script, is ignored) plus their field names; the finding lists up to 10 pages
  in `evidence.pages` and counts the rest in `evidence.more_pages`. The score counts the
  listed pages, so it doesn't change, and the fingerprint leaves out the first page. 12 tracker
  hosts added (Quora, X/Twitter ads, Bing UET, Pinterest, Reddit, CleverTap regions, Branch,
  Trackier, EasyInsights, Ahrefs, Jetpack stats), never whole parents like `bing.com`.
  Redirects to `:443`/`:80` are stored without the port; a `javascript:` form action is
  stored as the page URL; summaries name fields by label, then placeholder, then name.
  RULESET 2026.12.11. The frontend still shows only `page_url`; listing `evidence.pages` is
  the F follow-up.
- "Scan now" on a verified monitor starts a fresh scan via `POST /api/monitors/{id}/scan`
  (skips the 15-minute reuse; hands back a queued/running scan; 409 until verified).
- Q13 watched sites (ADR-0023): every monitor this browser opens joins a "Watched sites" list
  (localStorage, nothing sent to us); `/monitors` shows each site's latest score and whether
  it's verified, and can remove one. A header link leads there. With Save as PDF (#22), this
  completes monitoring v1; email alerts come with logins.
- Crawler fix: a site whose bare domain redirects to `www.` (licious.in, freshtohome.com, wakefit.co: most real sites) was crawled as zero pages. The crawler now treats `www.` and the bare host as one site, like page capture already did; the home page still leads the plan. Found by the first real scans on the pilot.
- **Pilot live 2026-12-04** at https://adrian-pilot.indiasouthcentral.cloudapp.azure.com (Azure B2ats_v2, India South Central). First build ~5.5 min; HTTPS certificate in ~10 s; example.com scan done in ~30 s, score 80. Guide fixed: status commands need `--env-file`.
- Deploy kit tuned for the free 1 GB Azure VM (Standard_B2ats_v2): 4 GB swap, worker shm 512 MB, SCAN_MAX_PAGES=20 in the example settings; ADR-0026 and deploy/README.md updated. Avra can't top up credit, so the pilot runs on free-tier hours.
- M8 deploy kit (ADR-0026, `deploy/`): Docker images for the backend (with Chromium) and the
  web app, a production Compose file (Postgres, migrations, API, one worker, web, Caddy with
  automatic HTTPS), a server setup script and a step-by-step Azure guide. Tested locally
  end to end: health OK, a real scan of example.com done with a screenshot served through
  Caddy, JSON logs. From the Codex M7 review: production startup refuses development
  settings (`ENVIRONMENT=production`), the API trusts Caddy's forwarded client IP for rate
  limits, containers can't reach the cloud metadata service, and logs drop URL queries.
- Q14 ownership re-check (ADR-0024): before queuing each scheduled re-scan, the scheduler
  checks the meta tag or DNS record again. One failure is tolerated; two in a row pause the
  monitor, and the monitor page says "Verification lost". Verifying again resumes it.
- Frontend component tests (Q15, ADR-0025): Vitest + React Testing Library (dev-only) with
  sample API answers; 12 tests on the report (deadline, AI-draft warning, Save as PDF,
  sections) and the monitor page (verification steps, comparison, retry, not found).
  `make test` runs them, and so does CI's web job (Avra approved the workflow edit).
- Trust pass from the M7 review:
  - the report shows "Most of these duties apply from 14 May 2027" under the score;
  - an "AI draft, not reviewed by a lawyer" note sits above the notice draft;
  - Save as PDF, with an optional "Prepared by" name kept in the browser (ADR-0023);
  - step-by-step Shopify and WordPress instructions for the verification tag;
  - the compliance-analyst softened four wordings (C02, C04, C06, C09). RULESET_VERSION
    2026.12.8: finding text is saved with each scan, so the diff flags the change.
- Worker fixes from the M7 review:
  - the incomplete-scan note no longer blames the time limit when one page was just slow, and
    it counts only pages that loaded;
  - jobs carry a priority, so people's own scans go ahead of scheduled re-scans;
  - the diff accepts its two scans in either order;
  - an unreadable cached AI answer is asked again instead of turning the AI off for that input;
  - a failed daily cleanup retries in an hour, not a day;
  - saved AI answers are deleted after 90 days.
- Avra answered Q4, Q13, Q14 and Q15 (ADR-0023 to ADR-0026).
- M7 7.4 retention: once a day the worker deletes finished scans older than 90 days with their
  files, screenshots older than 30 days unless the site has a verified monitor, and done or
  failed jobs older than 7 days (files before rows, so a failure never strands files).
- M7 7.4 logs: `LOG_FORMAT=json` gives one JSON object per line; lines written during a job
  carry `job_id`, `scan_id` and `stage` (`adrian/logs.py`). Checked live on a real worker run.
- M7 acceptance: a test kills a worker mid-scan (after it saved a page); nobody can take the
  job while the lease holds; once it expires, the next worker round re-runs the scan from
  scratch and finishes it.
- M7 measurements (input for Q4): a 21-page local site scans in 57 s on average (62 s with
  uncached AI); peak memory of the worker and Chromium is 478 MB
  ([measurements](05-reviews/m7-measurements-2026-12-04.md)).
- M7 7.6 README: how it works, a 10-minute demo script on bad-shop, retention and logs.
- M6 monitoring: monitors with a random token; ownership verified by a home-page meta tag (one
  guarded GET through the pinned transport) or a DNS TXT record (`dnspython`); the worker's
  scheduler queues re-scans every 10 minutes for verified, due monitors only (the one-active-
  scan index prevents duplicates); "what changed" by fingerprint with a `ruleset_changed`
  flag; monitor page (verification steps with copy buttons, check now, scan now, what changed,
  history) and "Watch this site for changes" on the report. Acceptance: verify a local site,
  add a tracker, re-scan, the tracker shows under "new" (test). 400 backend tests.
- M6 review fix: a problem the newer scan couldn't look at again (its page failed to load, or
  its check didn't run) is listed under "Not checked this time", never "Fixed". Creating a
  monitor now shares the per-visitor rate limit. CodeRabbit on #17: verification follows up
  to two same-site redirects (apex to www), each checked by the guard, and unpacks gzip with a
  1 MB cap (no zip bomb); the monitor page tells a failed comparison from "no history yet";
  "Watch this site" can't be double-clicked into two monitors and shows its errors.
- M5 report UI: home (URL form, plain-English errors from the API, the checks list from
  `GET /api/checks`, link to Adrian's own privacy page), scan page (polls every 2 s, then the
  report), report (score with a deduction strip that shows the maths, "Fix these first", problems,
  review items with their yes/no question, tips, passed folded, proof folded under "What we saw",
  legal basis, drafted notice rendered from Markdown with a copy button, pages checked,
  disclaimer), print stylesheet, 375px layout. Screenshots in `docs/05-reviews/m5-screens/`.
  Verified with a real scan of the bad-shop fixture through API, worker and real AI.
- QA probes of real-site patterns (Codex, M3): two valid false passes fixed. C06 no longer
  treats "Manage preferences" as a refusal; C09 passes only with a required parent step, not
  wording. C07 and C12 no longer repeat C02's AI paragraph. C13's switcher finding declined:
  the adopted rule accepts a switcher. RULESET_VERSION 2026.12.7.
- M4 cost tuning (Avra: cheapest without losing quality): eval in `backend/evals/notice_ai.py`.
  Grading stays on Sonnet 5.5 at low effort (100%, same as high); drafting moves to Haiku 5.5
  with the disclaimer added by code (all checks pass). About $0.006 per scan instead of $0.026.
  The live API test passes.
- M4 AI assist (ADR-0022): `ai/` client (cached, budget-capped, never fails a scan), field
  classification (Haiku 5.5), notice grading with verified quotes and a drafted notice (Sonnet 5.5),
  enrich stage in the pipeline (`ai_used`, `notice_draft`); C02/C07/C12/C10 prefer AI notes
  (pass or needs review only). With no key, scans are unchanged. The budget is a pre-call
  cutoff (a call started just under it may end slightly over). 374 tests with a fake Claude;
  one live test runs with `RUN_LIVE_AI=1` once the key is in `.env`. RULESET_VERSION 2026.12.6.
- M3 task 3.8, actionable findings (Q12, ADR-0021): each finding carries a yes/no
  `review_question`, its `legal_basis`, a `fix_group` and a `screenshot_url`; a no-cost `tip`
  result for best practice (C01). One migration. RULESET_VERSION 2026.12.5.
- M3 checks engine: legal basis of C01–C13 verified (Act from the Gazette; Rules quotes
  `VERIFY-SOURCE` until Codex compares the MeitY PDF) and Avra adopted the eleven narrowings
  (Q11, ADR-0020); check interface + registry; all 13 checks (deterministic and keyword-
  fallback interpretive); fingerprints (ADR-0013) and score (ADR-0006) written with the scan
  in one transaction; `GET /api/scans/{id}/report` (409 until done) and `GET /api/checks`;
  Bruno + types. bad-shop yields exactly its planted findings, good-shop none (real Chromium
  run). RULESET_VERSION 2026.12.4 after the CodeRabbit review (one manual
  `@coderabbitai review` per PR into main: the repo has under 10 stars, so no auto-review).
- Q9 hardening (ADR-0019): `canonical_origin` connects only to the addresses the guard
  checked (no DNS rebinding) and stops at a true 5 s wall-clock deadline (slow-drip safe);
  job leases fenced by attempt number, so a stale worker can't renew, complete or fail a job.
- M2 review fixes (PR #8): watchdog kills Chromium at the hard deadline and every page call
  is time-limited (endless-loop page can't hang the worker); a broken page is saved with
  `capture_error` and the scan continues; forms read via attributes (no DOM clobbering);
  off-site redirects skipped; crawler cuts slow downloads at the deadline/page clock, plans
  only 2xx HTML pages, follows robots.txt redirects (RFC 9309, 500 KiB cap) and a full
  robots block finishes with a note in `scans.error`; 1 s polite delay between page loads;
  retries delete old screenshots; flag-off and service-worker tests now able to fail.
  CI installs Chromium and fails if it is missing (Q10). 229 backend tests.
- M2 2.1–2.8: six-page compliant and planted fixture sites; strict evidence models; tracker
  catalogue; repository-root media store and `/media/{key}` route; DNS-pinning HTTP/HTTPS
  egress proxy; robots-aware same-origin crawler; Playwright capture with fresh contexts,
  request/cookie metadata, forms, banners and screenshots; worker persistence, progress,
  lease renewal and hard deadline. 202 backend tests; local Chromium browser tests ran.
- M1 zoom-out review: [review-m1-2026-12-02.md](05-reviews/review-m1-2026-12-02.md); proposed pre-pilot SSRF, timeout and queue-lease hardening was approved by Avra (Q9 → A) and is built in PR #9.
- CodeRabbit findings on #3 evaluated: two label fixes landed (whole-name match for
  generated files, one labelling run per PR at a time); one was already handled; one declined (see below).
- Scan rate limit loosened for testing (Avra, 2026-12-02): 10 scan requests per IP per
  **minute** (was per hour, which blocked repeat Bruno runs). Setting renamed to
  `SCAN_RATE_LIMIT_PER_IP_PER_MINUTE`; ADR-0015 amended. Choose the production value before launch (M8).
- M1 1.5–1.7: `POST /api/scans` (rate limit → validate + canonical origin capped at 3
  redirects / 5 s → reuse recent or active scan → queue scan + job in one transaction),
  `GET /api/scans/{id}`, `GET /api/sites/{id}`, `GET /api/sites/{id}/scans`; in-memory per-IP
  limit (ADR-0015); tests no longer read the developer's `.env`; Bruno requests for every
  endpoint (7/7 pass against API + worker); TS types regenerated. 175 backend tests.
- GitHub: `main` protected by a ruleset; required checks backend, web, contract, e2e,
  conventions, dependency-review; PRs must be up to date with `main`; architect + QA AI
  reviewers (in CI, need Q8 token) and CodeRabbit on every PR and commit; **only Avra merges**
  (ADR-0016, ADR-0017); area/size labels, CodeQL, Dependabot; actions pinned to SHAs.
  Merge queue is unavailable on personal-account repos.
- Reviews of #1–#3 by the architect and QA agents: fixes landed (reviewer hardening,
  conventions false failures, ADR-0018 browser egress proxy, C06 interpretive, testable plan
  criteria, M0 hygiene).
- M1 1.1–1.4: data model + initial migration (partial unique index), job queue with leases
  and retries, worker loop with stub pipeline, network guard + canonical origin (152 tests).
- Review fixes on the M0 PR (architect + QA reviewers): Postgres bound to 127.0.0.1;
  pnpm/Node pinned (`packageManager`, `engines`); `openapi.json` git-ignored; health test
  always disposes its dead engine; postcss forced to a patched version (dependency-review).
- M0 bootstrap: Makefile, Postgres in Docker, FastAPI `/api/health` (200 ok / 503 degraded),
  Alembic skeleton, Next.js 15 + Tailwind v4 skeleton with `tokens.css`, home page shows
  "API: healthy", Bruno collection + health request (3/3 assertions pass), `make types`
  generates `api-types.ts`. `make lint` and `make test` green.
- Kickoff (2026-12-02): repo set up on GitHub (root commit on `main`); planning pack committed
  on `docs/planning-pack`; doc contradictions found at kickoff fixed (API may use
  `scanner.urls`/`net_guard` for URL validation; findings may override a check's default
  severity; review file names are dated; web env vars live in `apps/web/.env.local`).
- Architecture review (18 findings weighted; 16 fixed in the plan, 2 designed for later); ADRs 0010–0014 added.
- Planning pack: CLAUDE.md, PRD, architecture, plan, DPDP checks draft, ADRs 0001–0009, agents, skills.
- Frontend round 2, new home (`feat/new-home`): proof-led home page (hero with the hairline
  loupe, what you get, checks grid, FAQ, closing call), Apple-style dark theme with a header
  light/dark toggle (remembered in the browser, print stays light), hairline figures that
  keep moving on their own and no longer vanish after navigating, a raised address field,
  aligned Recent scans scores, SEO metadata (noindex until SITE_URL), and compliance-analyst
  sign-off on the FAQ, /checks guides and group intros (one VERIFY left on the start date).
- M9 D (survive 1 GB, `feat/m9-light-capture`): screenshots are a JPEG (quality 60) of the
  top ≤ 5000 px at 1280 px wide; old PNGs are still served with their own type. Chromium is
  replaced every 8 pages and right after a page freezes or crashes (fresh watchdog each time),
  runs with `--disable-gpu --renderer-process-limit=2`, and never downloads video/audio (kept
  as evidence, "blocked by Adrian"). Each scan stores seconds and peak MB per stage plus
  screenshot sizes in `stage_timings`. Local 1 GB proof (`deploy/memtest/run.sh`): peak 522
  MB, ~51 s, no OOM. Still to prove on the VM: the 4 real sites and screenshot size targets.

## In progress
- M0–M2 and the Q9 hardening are merged into `main` (PRs #1–#9). Open: the M3 checks-engine PR.

## Next
- M7: hardening and the real-world run (needs Avra's Q5 site list and the Q4 hosting choice).

## Blockers / waiting on Avra
- **Launch blocker (Q20):** the privacy page says "Contact: coming soon". Adrian's own check
  C08 would fail Adrian until a privacy contact address is published there.
- **Q3 (API key):** M4 needs the Anthropic Console key in `.env` with the $5/day cap; everything
  still works without it (keyword fallbacks).
- **Codex:** compare the Rules quotes with the official MeitY PDF (HANDOFF_PROMPTS.md, Prompt D).
- **Before launch:** a privacy lawyer reviews L1–L11 (ADR-0020).
- **Q5:** the list of real sites for the pilot scans.
- Q7, Q8 answered: Avra merges by hand; no API keys for now (AI budget $25 total); in-CI AI reviewers parked.
- Q1–Q4 answered 2026-12-02 (ADR-0007, ADR-0008 accepted).
- **End of M3: remind Avra to add the Anthropic API key** (Q3).
- **Q4 decided 2026-12-04:** one VM in Mumbai with Docker Compose (ADR-0026). Creating the account and deploying wait for Avra (M8). Q13–Q15 answered (ADR-0023 to ADR-0025).
- Q5 (real-site list) needed by M7.

## Noticed, not fixed
- M9 B5 asked C01 to say "your notice exists but nothing links to it" for a probed notice.
  Today C01 gives its usual per-page "no link to your privacy notice" tips instead. A
  dedicated wording needs a check change, a ruleset bump and compliance sign-off: next PR.
- Discovery reads link words only from `aria-label`, not the link's text, so a notice at
  `/legal` linked as "Privacy policy" is ranked as legal, not notice (and B5 probes run).
- A 429 on a sitemap download is ignored (the sitemap is skipped), not fed to the
  slow-down tracker.
- The scanner's user agent still points at a placeholder page (`+https://adrian.example/bot`).
  Once a domain exists, publish a short "About AdrianBot" page there and use its address.
- **First real scans from the pilot (2026-12-04):**
  - Sites that build their links only in JavaScript (licious.in: 0 `<a>` links in the HTML) give a one-page scan: discovery reads raw HTML. v2: discover links from the rendered page, or read sitemap.xml.
  - Cloudflare refuses some sites to any non-browser visitor (wakefit.co answers 403 even to curl with a browser user agent). The report's note covers it; nothing to fix on our side.
  - outboxlabs.com redirects to itself forever (https -> http -> http), so Adrian refuses it with "redirects too many times". Correct; the site is misconfigured.
  - mokobara.com: 12 pages opened on the 1 GB VM, all froze; the same pages load in ~7 s on a laptop. Likely memory pressure from heavy Shopify pages (screenshots ~2 MB). Check worker logs and `free -m` on the VM; options: longer page timeout, smaller screenshots, or more memory.
- Before a public launch (Codex M7 review): logins and per-owner access to reports
  (ADR-0008); an atomic AI budget before running two workers; a shared media store before the
  API and worker run on separate machines; network-level egress isolation for the worker
  (today: net_guard in code + the metadata block on the host). Nit: a real process-kill test
  for worker crashes.
- C09: the rule 10 (children) quote is still `VERIFY-SOURCE`. MeitY's PDF refused automated
  reads, so someone must check r.10's text in a browser. A lawyer should also confirm the
  C04 and C06 inferences before launch.
- Adrian's own privacy page has a `[privacy contact email]` placeholder: needs Avra's real
  address before launch.
- C13 accepts a language-switcher link as an Indian-language notice (the adopted rule). Better:
  follow the switcher and check the linked page is translated (Codex QA probe, 2026-12-03).
- Host-name lookups (`net_guard.resolve_host`, plain `getaddrinfo`) have no timeout of their
  own, so a very slow DNS server can hold `POST /api/scans` or monitor verification past the
  5 s / 10 s deadlines (CodeRabbit on #17). Fix in net_guard with a bounded lookup.
- C05 children's-ads sub-check (s.9(3)) agreed for later (ADR-0020, L4): new check id plus a
  RULESET_VERSION bump.
- C03 sees the links inside a form but not the text around it, so a form explained only in
  nearby prose is still reported (the fix, adding a link, is cheap).
- `PageEvidence.capture_error` (new, M2 review) must be read by M3 checks: a failed page is
  "not checked", never "no forms / no trackers".
- A robots.txt note is stored in `scans.error` while the scan is `done`; the report UI (M5)
  should show `error` for done scans too, not only failed ones.
- good-shop's notice discloses Google Analytics though no GA script is planted; harmless
  over-disclosure, revisit when C12 is implemented (M3).
- `scanner/urls.py` checks DNS before httpx resolves again, so canonical-origin HEAD/GET retains a DNS-rebinding window; its 5 s total budget is also not a hard wall-clock cap. Fixed in PR #9 (ADR-0019).
- Queue renew/complete operations have no lease-owner token; an expired worker may still update a job after it is reclaimed. Fixed in PR #9 (ADR-0019).
- CI doesn't re-run when the `skip-status` label is added or removed (CodeRabbit on #3). Adding
  `labeled`/`unlabeled` triggers would re-run every job on each bot label, so instead re-run
  the conventions job by hand after changing that label.
- Rate limiter uses `request.client.host`; behind a reverse proxy (deploy, M8) it needs the
  real client IP from a trusted header.
- The API answers 409 "try again" in the near-impossible case where it loses a race and the
  winning scan already failed.
- **AI reviewer workflow is a no-op** (parked by Avra): `review-architect` / `review-qa`
  pass without reviewing because GitHub Models answers "OK" to everything. They are not
  required checks. Fix or remove later (Q8).
- `actions/checkout` v4 warns about Node 20 deprecation; Dependabot will offer v5+.
- CodeQL default setup found no languages (main had no code); re-run its setup after #2 merges.
- Between retries (during backoff) a scan stays `running`; fine for the UI, revisit in M7.
- `scans.site_id` / `scans.monitor_id` have no ON DELETE rule; decide with retention (M7) / monitors (M6).
- Starlette warns that `TestClient` with `httpx` is deprecated (wants `httpx2`). Tests pass; revisit when it breaks or when we next touch test deps.
- `make test` needs Postgres running (`make db` first) — the health test uses the real DB on purpose.
- Web uses ESLint 9 / TypeScript 5.9 because Next 15 and openapi-typescript require them; upgrading means moving to Next 16 later.
