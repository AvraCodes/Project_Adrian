# Frontend round 2: wider, livelier, findable (v2, after review round 1)

Status: v2, 2026-12-04. Builds on design phase 2, "Clarity" (ADR-0027): the work on
`feat/brand-foundation` → `feat/home-and-progress`. Avra's feedback is the brief. Round 1
reviews (CTO, frontend, backend, QA and user-advocate) all said "changes needed". §6 lists
what changed.

**Order.** M7 7.1–7.2 and M9 §6 wait on Avra's site list (Q5), so this round blocks nothing.
It runs alongside the M9 backend PRs (different files). Logins are v2.

## 0. Limits (non-negotiable)

- **Weight.** Pilot: Azure B2ats_v2, 1 GB RAM, one worker, $0, solo founder.
  - No new runtime or dev dependency.
  - `motion` only if CSS truly can't do it, with the reason in the PR.
  - No hairline, WebGL, video, Lottie, carousels or stock photos.
- **Budgets, measured by hand, no CI change.** Editing `.github/workflows/` needs Avra's
  OK, so for now each PR pastes:
  - the `next build` "First Load JS" line for `/`, `/checks` and `/scan/[id]`;
  - the median of 3 runs of `npx lighthouse --preset=perf --form-factor=mobile` on the local
    production build.

  Targets:
  - first-load JS on `/` ≤ PR 1a's recorded baseline + 10 KB (Next + React alone is
    ~100 KB);
  - LCP < 2.0 s, CLS < 0.05, performance ≥ 95;
  - accessibility = 100 in light and dark.

  Enforcing them in CI is a later step that needs Avra's OK.
- **Language.** Keep the Clarity tokens, the Inter type scale, the indigo accent and the
  current mark/favicon. Polish, no new visual world.
- **Motion.** Every motion stops under `prefers-reduced-motion: reduce`. Nothing on a
  marketing page runs longer than 5 s, and nothing loops.
- **Server-first.** `/`, `/checks` and `/privacy` are server components. Only the URL form,
  the scan poller and the copy buttons are client components.
- **Honesty.**
  - No invented stats, logos or testimonials.
  - The hero sample is the fictional `shop.example`, labelled "Sample report".
  - Legal wording comes from one source (below). Any new wording goes through the
    compliance-analyst (CLAUDE.md rule 5).

## 1. What we build

| # | Feedback | Build | Acceptance (all mechanical) |
|---|---|---|---|
| 1 | Squeezed to the centre | `--container-wide` 72 → 100rem; gutters `clamp(1rem, 4vw, 4rem)`. Report at ≥ 1100px (the existing breakpoint): two columns. The left rail holds the score object, "Fix these first" and the section nav; only the section nav (headed by the score in one line) is sticky (`max-h-[calc(100dvh-4rem)] overflow-auto`), because the score object alone is taller than many laptop windows. Findings go on the right. Body text ≤ 72ch. Print stays one column (`print:block`, rail hidden). | At 1920×1080 the main container is ≥ 1440px wide; no paragraph is wider than 75ch; at 390px `scrollWidth ≤ 390`. Before PR 1c, a vitest DOM snapshot of today's report (headings, finding count, evidence rows) must still pass after it. The PDF from Chromium `--print-to-pdf` is attached to the PR and is one column. |
| 2 | Scan page is boring | The scan view, top to bottom: the site's name; the stage line ("Finding pages → Reading pages 7 of 18 → Checking → Scoring"); a 5-row ticker of the last pages read (`/privacy ✓`); a slow "lens" sweep over a page outline on the scan page's own mark (SVG + CSS); and the reassurance line "Usually a few minutes (the PR checks this against real pilot scan times). Safe to leave: your report will be at this link." with a copy-link button. When queued: "Waiting for another scan to finish." | Vitest with fake timers: two poll responses give two ticker states, with one fetch per tick. The ticker keeps 5 fixed rows (no CLS). The ticker is not `aria-live`; only stage changes are announced (`aria-live="polite"`). Under reduced motion `document.getAnimations().length === 0`. |
| 2a | (API for 2) | `ScanOut.recent_pages: list[str] = []`. Only `get_scan` fills it, and only while `running`, with `select(Page.url) … order_by(Page.id.desc()).limit(5)` (never the evidence column). Each URL becomes `urlsplit(url).path` only, capped at 80 characters with "…". No new index or migration. The UI derives the stage from the data: `pages_found == 0` → finding pages; `scanned < found` → reading pages; otherwise → checking. A deadline-cut scan shows "checking" once capture ends. | Pytest against Postgres, as the other API tests do: an empty path (the home page) → `/`; 7 saved pages → exactly 5; `/p?email=a@b.c#x` → `/p`; `user:pw@host` and a host aren't shown; a 300-character path is capped; at most 5, newest first; `[]` when queued and done. Contract test, `make types`, and the Bruno docs are updated. |
| 3 | Animate logo and text | The mark draws its stroke once on a full page load (`pathLength="1"`, `stroke-dashoffset`, 600 ms). The lens sweep runs only on the scan page. The H1 is **not** animated (LCP); the support line and form rise once with `transform` (no opacity-0 start). | The mark CSS is ≤ 1 KB; Lighthouse's LCP element is the H1; CLS < 0.05. |
| 4 | Links lead to yes/no questions | `/checks`, server-rendered from the existing `GET /api/checks` (`revalidate: 3600`, falling back to `FALLBACK_CHECKS`), with an anchor per check (`#c01`). Each entry: **what we look for → what you'll see → how to fix**, with the legal basis last in small type. Checks are grouped "Adrian proves it" (deterministic) and "Adrian flags it, you confirm" (interpretive), so "a person confirms" isn't repeated 9 times. The home check list becomes a compact grid of titles in those two groups, linking to `/checks#cNN`. Review questions stay only in reports. | Test: every check id from the API appears once, in the right group; no legal-basis text is hard-coded in `apps/web` (grep test). The compliance-analyst signs off any new "what we look for" wording. |
| 5 | Home presents information badly | Five sections: **hero** (with the deadline in it) → **What you get**: (1) every gap with proof, (2) the fix in plain words plus a draft notice, (3) "Watch every client site" (after a quick ownership check): scheduled re-scans, "what changed" and a PDF to send to clients → **checks grid** → **FAQ** → **final CTA**. The FAQ answers (six fixed questions): Does this law apply to my business? Is this legal advice? Do you touch or submit my forms? Does it work on Shopify? What does it cost? What happens after 14 May 2027? | One H1, each section has one H2 (DOM test); the FAQ uses `<details>` (no JS). |
| 6 | Hero looks like AI slop | Split hero at ≥ 1024px. Left: the ADR-0027 headline "Find the privacy gaps on your website before May 2027." (an amendment to add "India's privacy law" is Avra's call, §5); the support line "Free during the pilot, no sign-up. We check your public pages against India's DPDP Act and show the proof and the fix for every gap."; the URL field and button. Right: one **certain Problem** card from `lib/sample-report.ts`, from a deterministic check (C04: a consent box ticked before the visitor chose, on `shop.example`), with a small screenshot thumbnail, its evidence row and fix line, and a fixed min-height. No gradients, blobs, glow or emoji. | At 1440×900 the H1 and the button's bounding boxes have `bottom < 900`; the card is a certain "Problem" and its check id is in the "proves it" group (unit test on the sample). impeccable `critique` and the user-advocate are advisory, not a gate. |
| 7 | SEO list | `metadata` per page (title, description). The noindex rules: `layout.tsx` with `robots: { index: false }` in `scan/`, `recent/` and `monitors/`. robots.txt does **not** disallow them (Google must be able to read the noindex). **No domain yet**: while the server-only `SITE_URL` is unset, every page sends `noindex` and there is no canonical or sitemap. Once it is set: `app/sitemap.ts` (exactly `/`, `/checks`, `/privacy`), canonicals, and the `WebSite` JSON-LD only. Alt text is on every image, and images have fixed sizes. | curl: with `SITE_URL` unset, `/` has the noindex meta tag and `/sitemap.xml` returns 404. With it set, the sitemap holds exactly 3 URLs, `/` has a canonical, and `/scan/x` has noindex. Lighthouse SEO = 100 on `/` with `SITE_URL` set. |

**Not now:**
- Search Console, backlinks and an author bio: need a domain or aren't code.
- `FAQPage`/`SoftwareApplication`/`BreadcrumbList` JSON-LD: no rich results for us.
- WebP: no raster images except the generated OG image.
- hairline: a new dependency for one figure.

## 2. Accessibility and themes (every PR)

- Screenshots at 390, 1024, 1440 and 1920, in light and dark, taken with the backend's
  existing Python Playwright (a small script in `scripts/`, no new dev dependency).
- A keyboard-only pass at 390px.
- The skip link works.
- The rail's nav can be reached by keyboard and has a visible focus ring.
- Lighthouse accessibility = 100 in both themes (contrast of the indigo accent and lens).

## 3. Skills used

- impeccable (instructions only): critique, polish, audit and animate passes. Advisory.
- Vercel web interface guidelines: an audit per PR.
- Not used: taste-skill (WebGL, photo-heavy, installs a hook), hairline (a dependency),
  Sileo and cube-motion (not needed). hallmark, unslop and the Damir Sokolovsky skill were
  not found.

## 4. PRs (each green on `make test` and `make lint`, with screenshots and budgets in the body)

1. **1a/1b/1c: finish and split the design-phase-2 work** (unreviewed today), and apply the
   open round-2 notes:
   - 1a: tokens, brand, header and privacy, with the bundle baseline recorded;
   - 1b: tags, finding cards and the report redesign with the blocked state;
   - 1c: recent scans.
2. **Wide layout and the two-column report** (point 1), with the report's regression
   snapshot first.
3. **API `recent_pages`** (point 2a): backend only.
4. **Live scan view and logo motion** (points 2, 3).
5. **`/checks`** (point 4), with the compliance-analyst on the wording.
6. **New home and hero** (points 5, 6): the home page split into a server page plus a
   client `ScanForm`.
7. **SEO pass** (point 7).

## 5. Questions for Avra

- **Headline.** Keep ADR-0027's "Find the privacy gaps on your website before May 2027.",
  or amend it to "Check your website against India's new privacy law before 14 May 2027."
  (user-advocate: "privacy gaps" alone could be a US/EU cookie tool)? Default: keep the ADR
  wording; the support line names the DPDP Act.
- **Cost line.** Can the FAQ and the hero say "Free during the pilot"? Default: yes, with no
  promise about later pricing.

## 6. Review round 1: what changed

- **CTO:**
  - order noted;
  - no CI or workflow change;
  - stage derived on the client;
  - the API is its own PR;
  - `/checks` reads `/api/checks` (no second copy of the law);
  - noindex-everywhere until a domain;
  - only the `WebSite` JSON-LD;
  - the ADR-0027 headline kept;
  - hairline dropped;
  - screenshots via the Python Playwright.
- **Frontend:**
  - home split into server plus client;
  - noindex through folder layouts, not robots.txt;
  - budgets measured by hand from a baseline;
  - the H1 not animated;
  - the width test fixed (100rem, ≥ 1440px);
  - sticky-rail overflow and print rules;
  - the ticker and hero card reserve space;
  - the lens on the scan page only;
  - a server-only `SITE_URL`;
  - the PRs split further.
- **Backend:** URL column only, `ORDER BY id`, path only and capped, `[]` outside a run,
  contract plus Bruno.
- **QA:**
  - mechanical acceptance everywhere;
  - leak tests for `recent_pages`;
  - a report regression snapshot and a print check;
  - the dark-mode matrix;
  - a reduced-motion test;
  - a11y: the ticker isn't live, keyboard, skip link, 390px;
  - the noindex/robots conflict resolved.
- **User-advocate (round 2):** the hero sample uses a deterministic check (C04); the support line names India's DPDP Act; ownership check named; "a few minutes" until measured.
- **User-advocate:**
  - the agency block "Watch every client site";
  - a certain Problem in the hero, with a screenshot;
  - checks grouped proves/confirm;
  - `/checks` ordered look-for → see → fix, legal last;
  - scan reassurance (time, queue, safe to leave);
  - home cut to 5 sections;
  - six FAQ questions including cost;
  - a headline amendment offered to Avra.

## 7. Review round 2: binding fixes (each lands in the PR named)

- **`SITE_URL` is read at build time.** The marketing pages are prerendered. Add
  `ARG SITE_URL` to `deploy/web.Dockerfile`, and rebuild once there is a domain.
  `sitemap.ts` doesn't ship until then (PR 7).
- **The `/checks` page at build.** The API isn't up during `next build`, so the page ships
  built from `FALLBACK_CHECKS` and refreshes hourly after that. "What you'll see" and "how to
  fix" live in one `apps/web/src/lib/check-guides.ts`, keyed by check id. A test checks that
  every id in `FALLBACK_CHECKS` and in a mocked API response has an entry (PR 5).
- **The compliance-analyst signs off** the `/checks` guides and all six FAQ answers. Any
  claim it isn't sure of is marked `VERIFY` and left out until verified (PRs 5 and 6).
- **The hero thumbnail** is a small inline SVG mock-up of a page (fixed size,
  `aria-hidden`), not an image file. The H1 stays the LCP element (PR 6).
- **"Watch every client site"** reads "for sites you or your client verify".
- **Time claim:** one phrase in both places ("a few minutes" until the M7 stage timings
  support a number, cited in the PR).
- **`make web-check`:** a Python Playwright script that asserts, not only takes
  screenshots, and exits non-zero on failure. It checks:
  - with reduced motion on, `getAnimations().length === 0`;
  - `scrollWidth ≤ 390`;
  - the H1 and button `bottom < 900` at 1440×900;
  - the container ≥ 1440px at 1920;
  - under print media, the rail is hidden.

  This replaces the vitest reduced-motion test, which jsdom can't run (from PR 2).
- **Dark-mode Lighthouse:** run with
  `--chrome-flags="--blink-settings=preferredColorScheme=0"`, and a screenshot confirms the
  theme really flipped.
- **The report regression snapshot** lands in PR 1b, so PR 2 is measured against it.
- **`recent_pages` paths** are accepted as they are: the finished report already lists the
  same page URLs. A segment that decodes to an `@`, or that is a long hex/token string, is
  shown as `…`, with a pytest (PR 3).
