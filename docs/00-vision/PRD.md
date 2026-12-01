# PRD — Adrian v1

*Status: v1 scope. Owner: Avra. Last updated: 2026-12-02.*

## 1. Problem

India's Digital Personal Data Protection Act 2023 and the DPDP Rules 2025 (notified
13–14 Nov 2025) give businesses until **14 May 2027** to meet most obligations: clear
notices, valid consent, easy withdrawal, grievance handling, reasonable security, and more.

Most Indian SMEs and D2C brands don't know where their website falls short. Consultants
quote ₹15 lakh–₹2 crore. Existing tools are mostly consent banners or enterprise suites.
Nobody tells a small business, cheaply and continuously, "your new landing page started
loading Meta Pixel before consent."

## 2. Who it's for

| Persona | Situation | What they want from Adrian |
| --- | --- | --- |
| **Agency owner** (primary buyer) | Runs 10–50 client sites on WordPress, Shopify, Next.js | One dashboard, client-ready reports, a new monthly service to resell |
| **SME / D2C founder** | Shopify or WordPress store, no legal team | "Am I okay? What do I fix first?" in plain language |
| **Developer** (later) | Ships often | Catch privacy regressions before they go live |

## 3. Product promise

> Paste your URL. In two minutes, see where your website breaks India's privacy law,
> why it matters, and exactly how to fix it. Then we keep watching.

## 4. v1 scope

### Must have
1. **Start a scan** from a URL (home page form).
2. **Crawler**: real Chromium browser, same-site pages only, max 30, respects robots.txt.
3. **Evidence capture** per page: forms + fields, cookies, network requests made *before any
   click*, consent banner presence, links to privacy/terms/contact pages, screenshot.
4. **Checks engine**: the checks in `docs/03-compliance/DPDP_CHECKS.md`, each producing
   pass / fail / needs-review with evidence.
5. **AI assist** (optional, works without an API key): classify ambiguous form fields; grade the
   privacy notice against required contents; draft a compliant notice from what we found.
6. **Report page**: score, issues grouped by severity, evidence (screenshot, the exact
   tracker URL or form field), why it matters (plain language + legal basis), how to fix.
7. **Printable report** (browser print → PDF via print stylesheet).
8. **Site verification** (meta tag or DNS TXT) → unlocks **scheduled re-scans** and a
   **"what changed" diff** between the last two scans.
9. **Disclaimer** everywhere: "Adrian finds gaps; it is not legal advice."
10. **Adrian practises what it sells:** its own privacy notice page; screenshots of
    unmonitored scans deleted after 30 days, scan data after 90; we never fill in or submit
    forms on scanned sites.
11. **Safe and fair scanning:** private/internal addresses blocked, one active scan per site,
    recent scans reused, rate limits (see ARCHITECTURE §11).

### Next (v1.1)
- Second pass after clicking "Reject" on the consent banner, proving trackers really stop
  (the evidence model already supports it)

### Nice to have (only if M1–M7 finish early)
- Email alert when a re-scan finds new issues
- White-label report header (agency logo)
- GitHub Action that fails a build on new critical issues *(ask Avra before creating)*

### Out of scope for v1
- User accounts, teams, billing (v1 is a single-tenant tool + public scans)
- Scanning behind logins
- Backend/internal compliance (retention, breach response, security audits) — not visible
  from outside; we say so in the report
- Consent banner product (we detect banners; we don't sell one)
- Mobile apps

## 5. Success criteria for v1 (demo-ready)

- A scan of a typical 20-page site finishes in under 3 minutes.
- On our fixture "bad shop" site, every planted violation is found; on the "good shop", zero
  false fails.
- On 30 real Indian sites, at most 1 in 10 reported issues is a false positive (QA measures).
- A non-technical person can read a report and say what to fix first.

## 6. Principles

- **Evidence over opinion.** Every finding shows proof (screenshot, URL, field name).
- **Honest about certainty.** Deterministic checks say "fail"; AI/interpretation-based checks
  say "needs review" with reasoning.
- **Plain language first**, legal reference second.
- **Polite crawler.** We are a guest on other people's servers.

## 7. Open product questions (tracked in docs/OPEN_QUESTIONS.md)

- Pricing (hypothesis: free scan; ₹999–2,999/site/month monitoring; agency bundle)
- Do we need login in v1? (default: no)
- Hosting target
