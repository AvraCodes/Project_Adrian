# Handoff: resume Adrian on any laptop or Claude account

*Updated 2026-12-09 (session 8). Update this file at the end of every session and after
every merge, and push it: it is the only resume note that travels. (`RESUME.md` in the repo
root is git-ignored and stays on one laptop.)*

## Prompt to paste into a new Claude Code chat
```
Resume Project_Adrian. Read CLAUDE.md, then docs/06-process/HANDOFF.md, and nothing else
unless a step needs it. Pick up "Next steps, in order" from item 1. Keep chat updates short;
details go in PR bodies and docs/STATUS.md. Ask me before deploys, workflow edits, money or
legal readings. Update and push HANDOFF.md as you go.
```

## Set up a new laptop
1. `git clone https://github.com/AvraCodes/Project_Adrian && cd Project_Adrian`
2. Copy `.env.example` to `.env` and fill it in (Anthropic key etc.; never commit `.env`).
3. Start Docker Desktop, then `make setup && make db && make migrate`.
4. `make dev` (API :8000, worker, web :3000). `make test`, `make lint` before every PR.
5. `gh auth login` (PRs are opened with `gh`). Optional: `uv tool install graphifyy`, then
   build the code graph (see "Saving tokens").

## Deadline and what Avra asked for (2026-12-09)
Wrap up v1 by **2026-12-10 EOD**. Use agents, don't compromise quality or function, test on
random real sites from time to time, make the live scan page a "generative layout" with real
status updates, and polish the rest so it feels finished. Save tokens where it doesn't cost
quality.

## Where things stand
Merged to main this session: #51 automation report, #52 M9 B2–B5 (sitemaps, query-string
dedupe, 3-pages-per-section cap, privacy-notice probing), #53 polish round (404/error
pages, per-report tab titles, one name per action, watched-site wording).

Open or pushed, not merged:
| What | Branch / PR | State |
| --- | --- | --- |
| Live `page_notes` API (per-page "what we saw" while a scan runs; migration `f6a7b8c9d0e1`, `pages.glance`) | #54 `feat/live-page-notes` | CI green, diff reviewed; waiting for CodeRabbit (free review limit). Merge once its findings are fixed. |
| Live scan view: self-drawing site map + "What we noticed" feed + tallies; expired report links say so | #55 `feat/live-scan-map` | Opened; needs CI + CodeRabbit. Works before or after #54. After #54: switch `apps/web/src/lib/page-notes.ts` to the generated `PageNote` type (`shortcut:` comment). |
| M9 C1 scroll before reading + E4 (60 000-char notices, form-less forms, `div` footers). Ruleset 2026.12.12 | branch `feat/m9-scroll` (pushed, no PR) | Reviewed. Merge main after #54 merges, run `make test`, open the PR. |
| Checks: E2 (few pages → needs_review), E5 C08 stricter, C06/C07 no pass row without consent, C03 newsletter = fail, C01 tip for a notice nobody links to, "support" ranking bug, zerodha C08 false fail. Ruleset 2026.12.13 | `feat/m9-checks` (being built by an agent on the old laptop; may not be pushed) | If the branch isn't on GitHub, rebuild it from the brief below. Wording: `docs/03-compliance/M9_E_WORDING.md`. |

## Next steps, in order
1. Merge #54 (after CodeRabbit), then #55, then open + merge the `feat/m9-scroll` PR,
   then the checks PR. Each: CI green, CodeRabbit findings fixed and threads resolved,
   branch up to date (`gh pr update-branch N`). The two ruleset bumps conflict in one line:
   keep the higher version.
2. Re-run the real-site eval on main with everything merged and compare with the baseline
   below: `python3 scripts/eval_real_sites.py /tmp/eval-after https://wakefit.co
   https://outbox.vc https://sugarcosmetics.com https://www.licious.in
   https://www.chumbak.com https://www.thesouledstore.com https://www.zerodha.com
   https://rtcamp.com` (plus a few new random Indian D2C/SME sites). Look for: wakefit ≤ 3
   pages per section, zerodha C08 no longer a false fail, licious readable, scans under
   360 s, the live notes appearing.
3. Licious: home page "did not respond in time", other pages "showed no content". Find out
   why (heavy SPA? bot shield? empty-shell rule too strict?) once C1 is merged.
4. Scan map follow-ups: with ~30 pages only 2 sections get labels and a label can sit on
   its pages; arrow-key movement between map pages (v2).
5. Zoom-out review (`zoom-out-review` skill) after these ~5 PRs; then Avra deploys to the
   VM (below) and runs the §6 proof (M9 plan).
6. Launch gates still open: atomic AI budget, egress isolation, DNS lookup timeout,
   AdrianBot info page (needs a domain).

### Brief for rebuilding the checks branch (if it never got pushed)
Start `feat/m9-checks` from main. Use `docs/03-compliance/M9_E_WORDING.md` strings
verbatim. (1) E2: < 3 readable pages → C01 "no notice anywhere" and C08 "no privacy
contact" become needs_review (keep identities, add review_question). (2) C08: pass only for
a contact labelled grievance/data protection/DPO/privacy or privacy@/dpo@/grievance@;
generic address or a privacy contact on another domain → needs_review
(`privacy-contact-unclear`). (3) C06/C07: no pass row when the site has no consent
mechanism; make sure "what changed" doesn't call them fixed. (4) C03: newsletter/subscribe
form with no notice → fail, judged only from the form's button and container text
(whole words). (5) C01: a captured notice no page links to → one site-wide tip, and no
per-page "no link" tips. (6) `crawler._page_priority`: "support" only as a whole path
segment (`/support`, `/customer-support`, `/help/support`) or link label, not inside
`back-support-cushion`. (7) Check zerodha.com/contact and /privacy-policy text and make
C08 recognise its grievance contact pattern. Bump RULESET_VERSION, update DPDP_CHECKS.md
and STATUS.md, tests for each.

## Baseline real-site eval (main before C1/E/page_notes, 2026-12-09)
| Site | Score | Pages | Notes |
| --- | --- | --- | --- |
| wakefit.co | 62 | 30 / 426 | 7 cushion pages (ranking bug); C07 "no withdrawal" likely the 12k text cut (E4 fixes) |
| outbox.vc | 92 | 11 / 14 | |
| sugarcosmetics.com | 88 | 18 / 242 | |
| licious.in | none | 3 / 3 | unreadable (see step 3) |
| chumbak.com | 91 | 11 / 372 | |
| thesouledstore.com | 88 | 30 / 390 | |
| zerodha.com | 64 | 27 / 162 | C08 fail likely false; C03 fail on /z-connect newsletter |
| rtcamp.com | 84 | 27 / 194 | took 388 s |

## Waiting on Avra
- Privacy contact address for Adrian's own privacy page (says "coming soon"; launch blocker).
- "Security · Coming later" tab on reports: drop "Coming later"?
- A notice found only by probing `/privacy-policy`: always a tip (current), or needs_review
  when it's the only place contact/rights appear (analyst's recommendation)?
- B9 newsletter = fail is already Avra's rule (ADR-0020, Q11); confirm.
- Earlier: one `VERIFY` on the home FAQ (commencement date); Q5 site list; VM IP for
  `SCAN_EGRESS_IP`; domain.

## Deploy (Avra does this himself; never ask for `deploy/production.env` or the .pem key)
```
cd ~/adrian && git pull && docker compose --env-file deploy/production.env \
  -f deploy/docker-compose.prod.yml up -d --build
curl https://<domain>/api/health
```
#54 adds a migration; the compose `migrate` service applies it. Hard-refresh the browser.

## Standing rules (Avra's, from earlier sessions; a new account won't have them in memory)
- Claude writes the code and owns commits and PRs; sub-agents work in worktrees, at most two
  code-writing agents at once, never on the same files; review every diff before committing.
- Claude may merge a PR when: its own diff review is done, CI is green, every review thread
  is resolved, the branch is up to date. Merge commits only. Never enable auto-merge.
- CodeRabbit needs a manual trigger: comment `@coderabbitai review`. The free plan has an
  hourly limit; if it says "rate limited", wait and ask again.
- Commit types allowed by CI: feat fix docs test refactor chore ci perf build revert (no
  `style`). `gh pr edit` fails silently here; use
  `gh api -X PATCH repos/AvraCodes/Project_Adrian/pulls/N -f base=main`.
- Ask Avra before: deploys, `.github/workflows/` edits, money/accounts, legal readings,
  dropping anything he asked for (even on a reviewer's advice: tell him the real cost).
- v1 scope: logins are v2. Animation is CSS + SVG (+ motion.dev `animate` only if needed),
  no React animation wrappers. Keep everything light for the 1 GB Azure VM; check JS size.
- Design taste: no eyebrow labels, no middle-dot meta strings, no templated layouts;
  measure alignment in a real browser and screenshot light, dark and phone before showing
  Avra any UI. Keep the current design language (ADR-0027 "Clarity").
- Reviews: reviewer agents critique a plan before building; ideas must fit one 1 GB VM,
  $0, a solo founder.
- Run only one pytest process at a time. Tests use the `adrian_test` database; if a branch
  is behind another branch's migration, DB tests fail with "No such revision" (point
  `TEST_DATABASE_NAME` in `backend/tests/conftest.py` at a private name while testing,
  don't commit that).
- Before removing a git worktree, check nothing (e.g. `make dev`) is running from it.
- Company name "Adrian Labs" is chosen but not registered; the privacy page names "Avra
  Paul, an individual" as operator until it is.

## Saving tokens
- Code graph: `graphify` (pip/uv package `graphifyy`). Build once per laptop from the repo
  root (code only, no LLM cost), then use `graphify def NAME`, `graphify callers NAME`,
  `graphify outline FILE` instead of reading whole files. `graphify-out/` is not committed.
- Read `docs/STATUS.md` and the plan sections a task needs, not whole docs.
