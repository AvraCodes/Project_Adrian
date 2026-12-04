# M9 — Make Adrian work on real sites

Status: **v2** (2026-12-04), revised after round 1. In round 1, all five reviewers
(cto-reviewer, backend-engineer, frontend-engineer, qa-engineer, user-advocate) said
"approve with changes". Their changes are in §11; round 2 confirms them. Avra asked to start
fixing at once: A is in PR #32 and E3 is stacked on it.

## 0. Why, and the limits we must stay inside

The pilot is live, and the first real scans showed that Adrian works on clean demo sites but
often fails on real Indian D2C and agency sites. It sees too few pages, misses links that are
built by JavaScript, captures "access denied" pages as if they were the site, floods the
report with repeats, and chokes the 1 GB VM with heavy screenshots. A wrong report is worse
than no report: the agency owner shows it to a client.

**Hard limits** (any idea that breaks one goes under §9 "Later"):
- one 1 GB VM (2 vCPU, 4 GB swap) running API + one worker + Postgres + Caddy; $0;
- one solo founder maintains it, so boring tech, stdlib first, no new services;
- CLAUDE.md rules: honour robots.txt, ≤ 30 public pages, polite delays, AdrianBot user agent,
  never evade bot protection, never submit forms, never weaken `net_guard`, checks stay pure.

**Evidence used:**
- `.handoff/real-site-link-study.jsonl`: 14 Indian sites, with raw vs rendered vs sitemap links.
- `.handoff/qa-findings.md`: QA's report on 13 real sites (§7).
- The first pilot scans, in STATUS.md under "Noticed, not fixed".

## 1. Principles for every item

1. **Trust before coverage.** Never score a page we did not really see. A blocked, rate-limited
   or broken page is excluded and named, never checked.
2. **No new dependencies** unless an open question (§8) says otherwise.
3. **Each item has an acceptance test** that runs in `make test` against a fixture site
   (`fixtures/sites/`). There is also a real-site proof in the final re-scan (§6).
4. Changes to check logic bump `RULESET_VERSION` and update `DPDP_CHECKS.md`.

---

## A. Trust the evidence (blocked, rate-limited and broken pages)

### A1. Detect pages that are not the real site
- **Problem:** Blue Tokai answered HTTP 429 on 16 of its 24 pages, and all 16 were checked as
  if they were real pages. Zepto answered 202 with an empty body. Cloudflare and Akamai
  "checking your browser" pages would be read as the site. Nykaa's Chromium load failed
  (ERR_HTTP2_PROTOCOL_ERROR), and the `chrome-error://` page could be extracted.
- **Change:** a new pure module `scanner/blocking.py` with
  `classify_page(status, final_url, title, visible_text, link_count) -> BlockReason | None`:
  - HTTP 401/403/407/429, or 5xx → `refused` / `rate_limited` / `server_error`;
  - 404 or 410 → `not_found`; any other 4xx (408, 451…) → `client_error`;
  - the main frame ended on `chrome-error://` or `about:blank` → `load_failed`;
  - known challenge titles and text markers (a short fixed list: "Just a moment...",
    "Attention Required! | Cloudflare", "Access Denied" plus "Reference #", "Pardon Our
    Interruption", "Request unsuccessful. Incapsula") → `challenge`;
  - fewer than 10 visible characters and nothing to click or fill in (links, forms, buttons,
    inputs) → `empty`, or `challenge` when the status is 202 (AWS WAF, Zepto).
  - Challenge titles and text only count on short pages (≤ 1500 characters), and they are
    checked before the status, so Cloudflare's 503 check page reads as a bot check.

  `page_capture` sets `capture_error` to a plain reason (for example "the site refused
  automated visits (HTTP 403)"). Every check already skips pages with `capture_error`
  (`checks/base.checked_pages`). C01 reads the status of every captured page as well as the
  crawler's `error_pages`, so a notice page that answered 404/410 during capture still counts
  as a broken link. A notice that answered 403/429/5xx is never "broken", but it isn't a pass
  either: C01 gives a tip, "we couldn't open it, check it yourself".
- **Files:** `scanner/blocking.py` (new), `scanner/page_capture.py`, tests.
- **Acceptance:**
  - Unit table test: each reason above, plus a normal 200 page that mentions "access denied"
    in an article, which must NOT be flagged.
  - Fixture routes `/blocked-403`, `/challenge` (200 with a Cloudflare-style title) and
    `/empty-202` are captured with `capture_error` set and produce zero findings.

### A2. Back off when a site says "slow down"
- **Problem:** we keep loading pages after a 429.
- **Change:**
  - On the first 429 (crawler or capture), wait for `Retry-After` (at most 20 s, and never
    past the deadline), retry that page once, and **raise the polite delay to 3 s** for the
    rest of the scan. Mokobara got 429 on 55 of 60 requests at a 0.5 s pace, so stopping
    without slowing down would leave it with almost nothing.
  - On a second 429, stop visiting pages. The scan note says: "The site asked us to slow down
    after N pages, so this report covers those N."
  - Honour a robots.txt `Crawl-delay` for our group or `*`, capped at 5 s, as the polite
    delay.
- **Files:** `scanner/crawler.py` (`_parse_robots` returns the delay), `scanner/page_capture.py`,
  `worker/pipeline.py` (`scan_note`).
- **Acceptance:**
  - A fixture route that answers 429 twice, then 200: the page is retried once, then the scan
    stops with the note.
  - A unit test: `Crawl-delay: 3` → a 3 s delay; `Crawl-delay: 60` → 5 s.

### A3. "This site blocks automated checks": a site-level verdict
- **Problem:** a blocked site gets a score built from challenge pages, or a confusing empty
  report.
- **Change:** in `pipeline`:
  - if the home page is blocked, or more than half of the captured pages are, the scan ends
    `done` with **no score and no findings**;
  - `scans.error` says what happened and how to fix it: "This site blocks automated checks
    (it answered HTTP 403 / showed a 'checking your browser' page). Adrian never gets around
    bot protection. To scan it, allow the user agent `AdrianBot` in your firewall or CDN
    (Cloudflare: Security → WAF → custom rule 'User Agent contains AdrianBot' → Skip), then
    scan again."

  No schema change: the existing `error` and `score: null` carry it.
- **Files:** `worker/pipeline.py`, tests. Frontend: F1.
- **Acceptance:**
  - Fixture site with a home page that answers 403 → status done, score null, findings [],
    and the note contains "AdrianBot".
  - Fixture site with 3 of 5 pages challenged → no score.
  - Fixture site with 1 of 5 pages blocked → scored on 4, with the note naming the
    skipped page.

---

## B. Find the right pages

### B1. Links built by JavaScript: harvest from the rendered page
- **Problem:** licious.in has 0 `<a>` tags in its raw HTML and 74 after render, so it gets a
  1-page scan, which then gives false C01/C08 "fail" results.
- **Change:**
  - `_extract_page` also returns `rendered_links`: same-site `a[href]` with their text, at most
    300.
  - `capture_pages` takes its URLs from a small `CaptureQueue` (in `crawler.py`, which already
    owns priorities, robots rules and same-origin) instead of a fixed tuple.
  - After each captured page, rendered links that are new go into the queue with the same
    `_page_priority`. The page cap stays `max_pages` in total.
  - Robots rules travel with `CrawlPlan` (new field), so harvested links are filtered the
    same way.
  - The home page is captured first, so JS-only legal links found there are captured next.
- **Files:** `scanner/crawler.py` (`CaptureQueue`, `CrawlPlan.robots`),
  `scanner/page_capture.py`, `worker/pipeline.py`.
- **Acceptance:**
  - Fixture `fixtures/sites/spa-shop/`: the home HTML has no `<a>`, and JS adds a footer with
    `/privacy-policy`, `/contact` and `/grievance` → all three are captured, and C01 and C08
    pass.
  - A unit test: a harvested link disallowed by robots.txt is never queued.

### B2. Use sitemaps to find legal pages (not to crawl everything)
- **Problem:** 11 of 14 sites have a sitemap; often it is the only way to reach the legal
  pages.
- **Change:** a new `scanner/sitemaps.py`:
  - **Sources:** `Sitemap:` lines from robots.txt (parsed in `_parse_robots`), else
    `/sitemap.xml`.
  - **Budget:** at most 4 sitemap fetches per scan, through the same proxy client, at most
    2 MB each. `.gz` files are read with stdlib `gzip`, stopping at 5 MB decompressed (a
    gzip-bomb guard).
  - **Parsing:** a regex over `<loc>…</loc>`. No XML parser, so no entity-expansion risk.
  - **Index files** are followed one level deep. Children whose names suggest pages
    (`page`, `pages`, `sitemap_pages`) go first; product, collection, blog, image and video
    sitemaps are skipped.
  - **Kept URLs:** only same-origin, robots-allowed URLs whose path matches the legal,
    contact or grievance keywords (`_page_priority` ≤ 2). At most 8 go into discovery as
    seeds.
- **Files:** `scanner/sitemaps.py` (new), `scanner/crawler.py`, tests.
- **Acceptance:**
  - Fixture: robots.txt → `Sitemap:` → an index → a `.gz` child that lists
    `/legal/privacy-notice`, which no page links to → it is captured.
  - Unit tests:
    - a gzip bomb stops at 5 MB;
    - a `<loc>` on another origin is ignored;
    - an index pointing at an index is not followed a second time;
    - the fetch count is never above 4.

### B3. Don't spend the page budget on query-string copies
- **Problem:** outbox.vc spent 4 of 9 pages on `/contact?tab=…`, and 5 of 14 sites have the
  same pattern (`?sku_id=`, `?dynamic-…`).
- **Change:**
  - The dedupe key is host (without `www.`) + path. The query is kept only for keys that
    really name a different page: `p`, `page_id` (WordPress plain links), `lang`, `hl`
    (language versions matter for C13).
  - The first URL seen for a key wins.
- **Files:** `scanner/crawler.py` (`_enqueue`), tests.
- **Acceptance:**
  - Unit: `/contact?tab=a` and `/contact?tab=b` → one page.
  - Unit: `/?page_id=2` and `/?page_id=3` → two pages.
  - Unit: `/privacy?lang=hi` is kept beside `/privacy`.

### B4. Spread the budget across the site
- **Problem:** after the legal pages, the budget fills with near-identical product and
  account pages (freshtohome: 15 product pages; wakefit: `/account/orders`, `/account/wallet`
  and `/cart/checkout`).
- **Change:**
  - At most 3 captured pages share a "template bucket". The bucket is the first path
    segment, and all single-segment `*.html` pages count as one bucket.
  - Pages with priority ≤ 2 (legal, contact) are exempt.
  - When a bucket is full, further URLs in it stay found (they count in `pages_found`) but
    are not captured.
- **Files:** `scanner/crawler.py`, tests.
- **Acceptance:**
  - Unit: 10 `/products/*` links → 3 captured.
  - Unit: 4 legal pages under `/pages/*` → all 4 captured.
  - Real-site re-scan: wakefit has ≤ 3 `/account/*` pages.

---

## C. See the whole page

### C1. Scroll before reading the page
- **Problem:** lazy footers (and the privacy link and cookie settings in them) never load,
  because capture never scrolls.
- **Change:**
  - After network idle, scroll one viewport at a time: at most 8 steps, 15 000 px or 3 s.
    Then wait at most 1.5 s for the network to settle, and read the page.
  - Each `RequestRecord` gets `phase: "load" | "after_scroll"` (default `"load"`, so stored
    evidence stays valid).
  - **C05 and C12 keep using `phase == "load"` only**, so trackers-before-consent means
    exactly what it means today. Whether scroll-triggered trackers also count is a legal
    question (§8 Q2).
- **Files:** `scanner/page_capture.py`, `scanner/evidence.py`, `checks/c05_*.py`,
  `checks/c12_*.py` (filter only), tests.
- **Acceptance:**
  - A fixture page whose footer (with the privacy link) is injected by an
    IntersectionObserver only when scrolled into view → the link is in `footer_links`.
  - A fixture tracker fired only on scroll → recorded with `after_scroll` and NOT reported by
    C05.
  - Capture time per page goes up by ≤ 4 s on the fixture.

---

## D. Survive 1 GB

### D1. Light screenshots
- **Problem:** full-page PNGs are 2–3 MB each. Very tall pages make Chromium allocate huge
  bitmaps, which is a likely cause of the Mokobara freeze.
- **Change:**
  - Screenshot a clip of the top `min(page height, 5000)` CSS px at a 1280 px width.
  - Save it as **JPEG, quality 60**. Playwright supports this natively, so there is no new
    dependency. Keys end `.jpg`, and the media store serves the right content type.
  - Old PNGs keep working until retention deletes them.
- **Files:** `scanner/page_capture.py`, `worker/pipeline.py`, `storage/media.py` (if it
  infers the type), tests.
- **Acceptance:**
  - Fixture: a 20 000 px page → the image is ≤ 5000 px tall and is a JPEG.
  - Real re-scan: median ≤ 300 KB, p95 ≤ 600 KB per screenshot.
  - QA attaches 3 sample crops to the PR, with 12 px body text readable at 100 % in the
    report and in the PDF.

### D2. Recycle the browser
- **Problem:** one hung renderer (Mokobara) takes down every later page, and memory grows
  over 30 pages.
- **Change:**
  - Relaunch Chromium after any page that ends `PAGE_UNRESPONSIVE` or crashes
    (TargetClosed), and every 8 pages anyway.
  - The watchdog is re-armed for each browser.
  - Chromium args: `--disable-gpu`, `--renderer-process-limit=2`.
  - Abort `media` requests (video and audio files). They are still recorded as evidence,
    with `failure="blocked by Adrian"`.
- **Files:** `scanner/page_capture.py`, tests.
- **Acceptance:**
  - Fixture: a page running `while(true){}` followed by a normal page → the second page is
    captured with no error.
  - A unit test counts launches: 20 pages → 3 launches.

### D3. Prove it under a 1 GB limit
- **Acceptance (PR test, local):**
  - Run the prod worker image with `--memory=1g --memory-swap=5g` against fixture "heavy"
    pages (tall, image-heavy). Peak container memory ≤ 900 MB, and the scan finishes within
    `scan_hard_timeout_seconds`.
- **Acceptance (final, VM):**
  - mokobara, bluetokai, rtcamp and wakefit each finish, with ≥ 80 % of the captured pages
    readable.
  - `sudo dmesg | grep -i oom` is empty.

---

## E. Report quality (check logic, so `RULESET_VERSION` is bumped)

### E1. One finding per repeated form, not one per page
- **Problem:** the same footer newsletter form gives 83 C03 findings on wholetruth, 29 on
  rtcamp and 17 on Blue Tokai. A reader stops reading.
- **Change:**
  - C03 groups forms by signature: the action path plus the sorted personal-field keys.
  - Each group gives one finding, with `evidence.pages` listing up to 10 URLs and
    "…and N more".
  - The score impact is unchanged (C03 is already capped per check).
- **Files:** `checks/c03_notice_at_collection.py`, `DPDP_CHECKS.md`, tests, `config.py`
  (ruleset).
- **Acceptance:**
  - Fixture: the same footer form on 10 pages → 1 C03 finding listing 10 pages.
  - Two different forms → 2 findings.
  - The wholetruth re-scan has ≤ 5 C03 findings.
- **B17 (same PR), acceptance:**
  - `https://www.licious.in:443/` from a redirect is stored and shown as
    `https://www.licious.in/` (default ports dropped).
  - A form whose action is `javascript:…` or script text shows as "(handled by a script)",
    never as code.
  - A field with no `name` is shown by its label, then its placeholder.

### E2. Don't say "missing" when we barely saw the site
- **Problem:** licious (1 page) got C01 "no privacy notice" and C08 "no privacy contact" as
  FAIL. They were false, because the links exist but are built by JS.
- **Change:** when fewer than 3 pages were readable, the site-wide "absent" results of C01
  and C08 become `needs_review` with: "We could only read N page(s) of this site, so we may
  have missed it." B1 should make this rare; this is the safety net.
- **Files:** `checks/c01_*.py`, `checks/c08_*.py`, `DPDP_CHECKS.md`, tests.
- **Acceptance:** fixture site with 1 readable page and no notice link → C01 needs_review,
  not fail. The same site with 3 readable pages → fail.

### E6. Sites Avra reported "did not run" (2026-12-04)
- **www.licious.in:** the pilot accepted it but finished in seconds with 0 pages and the note
  "couldn't load any page". It resolves fine locally, and locally it gets 1 page. The likely
  cause is that the VM is still on the code before #31 (bare domain → `www.` redirect
  dropped). *Acceptance:* after `git pull && dc up -d --build` on the VM, licious reaches
  ≥ 1 page (and ≥ 5 after B1).
- **www.steeleye.com:** its server (216.59.53.107) doesn't accept TCP 443 connections, from
  the VM or from a laptop in India, so "We couldn't reach this website" is correct.
  **Change:** make the message say what we saw: "This website didn't answer within N
  seconds. It may be down, or it may refuse visitors from India." *Acceptance:* a unit test
  where a connect timeout gives that message.

### E3. Check-wording false positives (QA B4, B11, B12; small regex fixes)
- **B4:** `consent_request.CONSENT_WORDS` matches `shar(e|ing)` inside "SharePoint", which
  gives rtcamp a critical C03 fail worth 17 points. Fix: whole-word match.
- **B11:** pincode-only fields (delivery checks) count as personal data. Fix: a lone
  pincode/postcode field is not personal data.
- **B12:** C09 (children) fires on a "pre-teen" product page and an adult franchise form.
  Fix: only use form and notice context, not product titles.
- **Acceptance:** a unit test per case, built from the real field and label text in
  `.handoff/qa-findings.md`, plus: "SharePoint" and "shareholder" don't count as consent
  wording, but "we share your data" does; the name "Sharma" is not consent wording; an adult
  franchise enquiry form with "age" and "guardian" absent is not a children's form; a form
  repeated on more than half the pages isn't judged by one product page's "pre-teen" title.

### E4. Read the whole notice and every form (QA B5, B6, B15)
- **B5:** visible text is cut at 12 000 characters, so withdrawal and rights sections later
  in the notice are "missing" (wakefit at 19 410, bluetokai at 29 837). Fix: keep up to
  60 000 characters on pages the crawler ranked as notice pages, and 12 000 elsewhere.
- **B6:** inputs outside a `<form>` are never read (outbox.vc's 3 contact forms, licious's
  login). Fix: group form-less inputs by their nearest section and treat each group as a
  form.
- **B15:** footers built without a `<footer>` element cause 58 false C01 tips. Fix: also
  read links from the bottom 25 % of the page, or from elements whose id or class contains
  `footer`.
- **Acceptance:** fixtures for a long notice with withdrawal text at character 30 000, a
  React-style form-less input group, and a `div.site-footer` footer.

### E5. Stronger C08, trackers, newsletter severity (QA B9, B13, B14, B16)
- **B13:** C08 passes on any email near the privacy link (outbox's `hello@`, a bulk-orders
  address). Fix: prefer contacts inside the notice text that sit next to "grievance",
  "privacy" or "data protection" words. Otherwise give `needs_review`, never a pass.
- **B14:** add Pinterest, Reddit, Bing UET, X/Twitter ads, Quora, `clevertap-prod.com`,
  Branch, Trackier, `pixel.wp.com` and Ahrefs to the tracker list (ADR-0013 ruleset bump).
- **B9:** a newsletter form with no notice should be `fail`, not `needs_review`. This is a
  legal reading, so the compliance-analyst checks it first.
- **B16:** C06 and C07 say "pass" when the site has no consent mechanism. Fix: see §11
  ("not applicable" is deferred; for now C06 and C07 give no pass row).
- **Acceptance:** unit tests for each, plus the re-scan in §6.

---

## F. Frontend

### F1. Show "blocked" and "partial" clearly
- **Change:**
  - When `score` is null and `error` is set, the report shows a calm full-width state instead
    of a score: a heading ("We couldn't check this site"), the note, the exact user-agent
    string with a copy button, and "Scan again".
  - When the scan is partial, the note sits above the score as an info callout (it exists
    today; restyled in F2).
- **Acceptance:** a component test (ADR-0025) for a report with `score: null` and the A3
  note: the heading, the user agent and the button are present, and there is no score ring.

> **F1–F3 are being built now**, on Avra's instruction (2026-12-04), by the design agent
> that made the directions. They are frontend-only and touch no API, so they don't depend on
> A–E. Reviewers still critique them, and their notes apply as follow-up commits before the
> PRs open.

### F2. Design phase 2, "Clarity" (Avra chose it 2026-12-04)
The full spec is `.handoff/design/plan.md` (tokens, components, page-by-page, accessibility,
no new dependencies). It is built as its 5-PR stack:
1. `feat/brand-foundation`: ADR-0027, tokens (light and dark), Inter via `next/font`, the
   chevron-A logo, **favicon / icon / apple-icon / OG image** via Next metadata files,
   header and footer. *Acceptance:* the favicon shows in a tab; `/opengraph-image` renders;
   the contrast table is re-verified.
2. `feat/report-redesign`:
   - score object and score bar, severity and certainty tags, finding items;
   - **print stylesheet with the Benchmark-style PDF title block** (site, date, pages
     checked, standard, prepared by);
   - a quiet "Security: coming later" tag in the module control.

   *Acceptance:* example.com and the "bad shop" fixture render in light, dark and print, and
   needs-review items look visibly different from problems.
3. `feat/recent-scans`: `lib/recent.ts` (localStorage `adrian.recent`, 20 entries, 90-day
   drop), a `/recent` page, chips on the home page, a header link. *Acceptance:* scan a site,
   close the tab, reopen home → it is in Recent with its score (this is the outbox.vc bug).
4. `feat/home-and-progress`:
   - the deadline-led hero: "Find the privacy gaps on your website before May 2027." (the
     compliance-analyst checks the wording);
   - one "Security checks are coming later" line;
   - progress steps and the failure state.

   *Acceptance:* Lighthouse accessibility ≥ 95 on home.
5. `feat/monitors-redesign`. *Acceptance:* a keyboard-only walk through verification.

### F3. Privacy page operator and contact
- **Change:**
  - "Adrian is run by Avra [full name], an individual, until a company is registered."
  - No company name is printed until it is registered.
  - "Contact: coming soon" replaces `[privacy contact email]` until Avra gives the address.
  - A "Last updated" line.
- **Acceptance:** a component test: no `[` placeholder text on `/privacy`, and the
  operator's name is present.

---

## 6. Final proof: re-scan the real sites

After A–E are deployed to the VM, scan the same set from the VM: the 14 study sites, QA's 13,
bewakoof and sugarcosmetics. Write `docs/05-reviews/m9-real-sites-<date>.md` with a
before/after table: pages found and readable, privacy page found (y/n), blocked detected,
score, wall time, screenshot median KB, and errors.

The site list needs Avra's OK (Q5). If it hasn't come, we use QA's 11 sites from
`.handoff/qa-findings.md` that answered normally in QA's run.

**M9 is done when, on that list, scanned from the VM:**
- **0** findings come from a page whose `block_reason` is set (counted with one SQL query
  over `pages` joined to `findings`);
- every site whose home page is walled gets no score and the bot-wall note (**100 %**);
- the privacy page is found on **≥ 90 %** of the unblocked sites (a human checks each "not
  found" against the home page and sitemap and records it in the review);
- licious reaches **≥ 5** readable pages, including its privacy page;
- every scan finishes with **0** OOM kills and peak worker memory **≤ 700 MB** (from
  `docker stats`), and **≤ 4 minutes** wall time per site;
- C03 gives **≤ 5** findings per site;
- the screenshot median is **≤ 150 KB**;
- `make test` and `make lint` are green.

## 7. QA findings (from `.handoff/qa-findings.md`, 2026-12-04)
- **Overall:** about 136 wrong rows on 10 sites (74 of them 0-point tips) and about 24 missed
  issues. The verdict on each site:
  - **licious (75):** wrong. Discovery found 1 page, and capture read a loading skeleton.
  - **rtcamp (62):** too low, because of "SharePoint".
  - **outbox.vc (96):** too high; about 75–80 is fair. It missed 3 contact forms, passed C08
    on the wrong contact, and its notice is a GDPR template.
  - **bluetokai:** 16 Cloudflare pages were checked.
  - **mokobara:** 55 of 60 discovery requests got 429.
- **bewakoof and sugar do have notices:**
  - bewakoof: `/privacy-policy-and-disclaimer`. It is reachable only through the JS footer
    and the sitemap, so B1 and B2 fix it.
  - sugar: `/policies/privacy-policy`, which no page links to. Fix: B2, plus probing the
    standard Shopify and WordPress legal paths (`/policies/privacy-policy`,
    `/privacy-policy`) as discovery seeds.
- **Screenshots:** average 1.27 MB per page; the tallest page is 28 123 px. A 1280×800 JPEG
  at quality 60 averaged 23 KB, which supports D1.
- **Speed:** rtcamp's 821 s was the laptop sleeping; the real run took about 317 s. But capture
  used 298 of the 360 s limit on an M2, so a 2-vCPU VM will cut 30-page scans short. This is
  why D1 and D2 matter, and why `SCAN_MAX_PAGES=20` stays on the VM.
- **Out of scope for now (§9):** "by using our services you consent" wording (a possible new
  check, which needs a legal reading); jurisdiction detection (gov.uk).

## 8. Open questions for Avra
- **Q1 — WebP instead of JPEG?** WebP is about 30 % smaller at the same readability, but
  Playwright can't write it, so it needs Pillow (a new dependency, about 4 MB). Recommend:
  JPEG now, revisit only if disk or bandwidth becomes a problem.
- **Q2 — Do trackers that fire on scroll count as "before consent"?** This is a legal reading
  (compliance-analyst first). Default: no (C05 is unchanged), and they are recorded for later.
- **Q3 — Your full name for the privacy page**, and the contact email when ready.

## 9. Later (outside the limits or not needed now)
- Following a language switcher to check the translated notice (C13).
- OCR or AI reading of screenshots.
- A second worker or a bigger VM (Oracle Always Free ARM, ADR-0026).
- Any workaround for HTTP/2 fingerprint blocks (Nykaa): that is evading bot protection, so we
  report it as blocked.
- Per-owner "allow-list token" headers for verified owners who want us through their WAF.

## 10. Build order (small PRs, each green on `make test` and `make lint`)
| # | Branch | Items | Why this order |
| --- | --- | --- | --- |
| 1 | `fix/privacy-operator` | F3 | Tiny, and blocked only on Q3 |
| 2 | `feat/m9-trust-evidence` | A1, A2, A3 | False findings are the worst bug |
| 3 | `feat/m9-light-capture` | D1, D2, D3 | Unblocks the VM |
| 4 | `feat/m9-discovery` | B1, B2, B3, B4 | Coverage |
| 5 | `feat/m9-scroll` | C1 | Depends on 3 (capture changes) |
| 6 | `feat/m9-report-noise` | E1, E2 (+ E3–E5), ruleset bump | Check logic in one place |
| 7 | `feat/m9-blocked-view` | F1 | Needs 2's note |
| 8–12 | design stack | F2 1–5 | Parallel track; the frontend only |
| 13 | `docs/m9-real-site-proof` | §6 | Needs 2–6 deployed |


## 11. Review round 1: what changed (2026-12-04)
All five reviewers said "approve with changes". Adopted:

**Built into PR #32:**
- **Safe "allow Adrian" advice** (CTO, user-advocate). Allowing by user agent alone would let
  any bot that copies our name through. The note now says: user agent "AdrianBot" AND our
  server's IP (`SCAN_EGRESS_IP`), page visits (GET) only, and "don't turn off bot protection
  for everyone". It leads with "that isn't a privacy problem and doesn't count against you".
- **Shopify gets its own note** (user-advocate): when Shopify's headers or `cdn.shopify.com`
  show the site runs on Shopify and the wall is a rate limit, the note says "nothing to change
  on your side, try again in an hour".
- **Walled-off rule is narrower** (user-advocate, backend):
  - "No score" applies only when the home page itself is walled, or nothing readable was
    seen.
  - When the home page loads, we score the pages we read and **name each skipped page with
    its reason** ("/a (the site turned us away), /b (page not found)").
  - The home page is found by its URL, not by "the first page".
- **A 429 skips a section; it no longer stops the whole scan** (QA, CTO). Shopify throttles
  `/collections/*` for good. The rule:
  - the first 429 means wait, retry, and slow to 3 s;
  - a later 429 on an ordinary section skips that section;
  - a 429 on the home, legal or contact pages, or in a second section, stops the scan.

  One `SlowDownTracker` is shared by discovery and capture, so the rule holds across the
  whole scan.
- **Back-off is judged by HTTP 429, not by the block reason** (backend bug). Blue Tokai's
  429s are "Just a moment..." pages.
- **Capture stops after 2 walled pages in a row** (backend, QA).
- **Walled pages store no screenshot** (CTO; store less, rule 13).
- **New tests:**
  - a run through every check proving no finding cites a walled page;
  - the Retry-After cap;
  - the Akamai, PerimeterX and Incapsula markers;
  - a long article titled "Just a moment..." is not flagged;
  - the tracker, Shopify note, egress IP and skipped-section notes.
- **The "no answer" message is reworded** (user-advocate) to "may block visitors from
  outside its region".

**Plan changes (to build next):**
- **Order:** the cheap, high-impact false-positive fixes come straight after A (all
  reviewers): E3 (built, stacked PR), then E1 + B14 + B17. Then D1 (JPEG), D2, B, and C1 last.
- **B1 is simpler** (backend, CTO):
  - Drop the general CaptureQueue. Harvest rendered links from the home page (and the first
    2 pages when the plan is thin), merge them into the remaining list, re-sort by priority
    and cut to `max_pages`.
  - One shared dedupe key function.
  - Skip mailto:, tel:, javascript: and file links.
  - Add a "wait until the text stops growing" step (≤ 5 s) so we don't harvest a skeleton
    (QA). The `spa-shop` fixture injects its footer after about 4 s.
- **B2:**
  - `zlib.decompressobj(wbits=47)` with `max_length` (a real output cap);
  - `html.unescape` and CDATA handling;
  - same-site, robots-checked sitemap URLs;
  - Shopify, Yoast and WP-core child names.
- **New item B5: probe the standard legal paths** (`/privacy-policy`, `/privacy`,
  `/policies/privacy-policy`, `/pages/privacy-policy`):
  - at most 4 GETs, only when no notice link was found;
  - a 404 from a probe never feeds C01's broken-link rule;
  - a notice found only by probing still makes C01 say "exists but nothing links to it"
    (this fixes sugar).
- **B3:**
  - keep up to 3 query variants for pages ranked as contact or legal (outbox's `?tab=`
    forms);
  - keep the whole query on `.php`, `.aspx`, `.jsp` and `.cfm` pages and on `/` (OpenCart);
  - normalise the trailing slash.
- **B4:**
  - rank `/account`, `/cart`, `/checkout`, `/login` and `/wishlist` last;
  - skip locale prefixes (`/en/`, `/en-in/`) when bucketing.
- **C1:** scroll only the home page and pages with no footer or notice link, with a 30 s
  budget per scan. Read cookies and the banner BEFORE scrolling. Run every scroll step
  inside `wait_for_function`, so a hung page can't stall it.
- **D1:** `clip` together with `full_page=True`, with the height from the extractor. Also
  change `storage/media.py`, `api/routes/media.py` and `pipeline.py` (the type comes from the
  file extension).
- **D2:** a new watchdog per launch; count crashes from the page `crash` event and
  TargetClosedError; an injectable launch function for the unit test.
- **Time budget (CTO):**
  - D and C must keep 20 pages under the 360 s limit on 2 vCPU.
  - When the crawl delay is above 2 s, discovery fetches drop to max_pages + 5.
  - The D3 PR records seconds per stage.
- **E1:** group by field keys plus the action, ignoring an action that equals the page URL.
  Apply the same grouping to C09. The frontend renders `evidence.pages` as a list.
- **E4:** capture can't import rules, so `CrawlPlan` passes the notice-page URLs for the
  60 000-character text. Form-less inputs need a submit-like button and exclude search
  boxes. Footer links come from `footer`, `[role=contentinfo]` and `[id|class*=footer]`
  (no "bottom 25 %").
- **E5:**
  - Trackers are matched by exact subdomain (`bat.bing.com`, `ct.pinterest.com`), adding
    QA's extra hosts.
  - C08 test: a footer `hello@` plus a notice naming `privacy@` on another domain gives
    needs_review.
  - **B16 "not applicable" is deferred.** It needs an API enum change. For now, C06 and C07
    give no pass row when there is no consent mechanism.
- **F (frontend):**
  - F1 folds into the report-redesign PR. The blocked state is `done` with a null score: it
    hides score, fix list, draft, Watch and PDF; keeps "Pages we checked"; and moves focus to
    its heading.
  - It copies only the token `AdrianBot` (no hard-coded UA).
  - Dark mode only on screen (`@media screen and (prefers-color-scheme: dark)`).
  - The print header is restyled, not duplicated; no running footer.
  - Icons come from `icon.svg` plus `next/og` `ImageResponse`; no .ico.
  - Recent scans are written only from the scan page.
  - PR 1 is split into tokens and brand. "Score based on N of M pages" shows next to every
    score and in the PDF.
- **§6 proof (QA, CTO):**
  - commit a ground-truth table before re-scanning;
  - done = no finding on any walled page (an SQL check), ≥ 90 % of QA's wrong rows and
    misses fixed, rtcamp ≈ 79 ± 5, wakefit ≈ 91 ± 5, outbox ≤ 85, mokobara and bluetokai
    ≥ 10 readable pages;
  - D3 and the real-site scans are manual proofs, not `make test`.

**Not adopted, and why:**
- **Unscored "partial" results for walled sites** (user-advocate): solved more simply. When
  the home page loads we already score the readable pages and name the skipped ones; when the
  home page itself is walled, nothing we saw is a fair picture.
- **Moving the design work to its own milestone** (CTO): Avra asked for the revamp now. It
  runs on its own branches as M9-F and doesn't block the backend PRs.
- **Dropping "Security: coming later"** (user-advocate): this was Avra's decision (Q4). The
  objection is noted for him.
- **Element-crop screenshots** for form findings (user-advocate): good, but after D1; listed
  under "Later".

**Questions for Avra (see the chat):** the VM's static public IP for `SCAN_EGRESS_IP`; the
approved site list for the re-scan (Q5); a free mailbox for the privacy contact.
