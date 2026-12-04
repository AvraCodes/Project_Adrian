# M3 review — CTO and backend perspectives

Review target: `origin/feat/m3-checks` at `4e6b159` plus its `main` base (`197c325`). PR #11 was still open when reviewed, so the M3 candidate was not yet on `main`. The requested review branch is based on `main`.

## CTO

- **[blocker — before public launch] Retention is configured but not enforced.** `backend/src/adrian/config.py:60-62` defines 30/90-day periods, but `backend/src/adrian/worker/main.py:39-54` only reaps leases and processes jobs; there is no cleanup task in the worker. If a scan is never retried or deleted, its page evidence, findings, and screenshots remain indefinitely and `/media` continues serving the screenshot. That contradicts the PRD’s 30-day screenshot / 90-day scan retention (`docs/00-vision/PRD.md`, §4) and Architecture §11. Add a scheduled cleanup path that deletes eligible media and rows, with tests for monitored versus unmonitored scans.

- **[should-fix — security/privacy] Captured URLs can carry secrets into public reports.** `backend/src/adrian/scanner/page_capture.py:267-275` stores `request.url` verbatim; C05 copies it to finding evidence at `backend/src/adrian/checks/c05_trackers_before_consent.py:75-80`, and `backend/src/adrian/api/routes/reports.py:55-76` returns that evidence without authentication. A landing page or pixel URL containing `?email=...`, an OTP, or a bearer-like token is therefore persisted and exposed to anyone holding the unguessable scan link (ADR-0008). Redact query values and fragments before persistence/reporting; apply the same rule to form actions and test sensitive parameter names.

- **[should-fix — M4 cost readiness] The $5/day setting has no shared accounting primitive yet.** `backend/src/adrian/config.py:41` sets `ai_daily_budget_usd`, while the database currently has only `AiCache` (`backend/src/adrian/db/models.py:261-268`), which records answers but not spend or reservations. When M4 adds multiple workers, two cache misses can both observe remaining budget and make calls that exceed the cap. Before enabling a live key, implement atomic daily spend reservation/recording (model, transaction/lock, model/token cost) and a concurrent-budget test; cache hits should cost zero.

- **[should-fix — performance evidence] The PRD’s two-minute promise is not demonstrated.** M3’s fixture acceptance covers six local pages, not a representative 20-page site. The crawler fetches pages before Chromium captures them; each page may consume its 20-second timeout, while the whole-scan cap is 360 seconds (`backend/src/adrian/config.py:44-46`; crawler/capture are sequential in `backend/src/adrian/worker/pipeline.py:83-118`). A 20-page site averaging 10 seconds in each pass can exceed 3 minutes and finish partial. Measure time and peak RSS on representative 20-page targets, and retain per-stage timings, before presenting the two-minute promise as met.

## Backend

- **[should-fix] A crashed check can still produce a clean-looking numeric score.** `backend/src/adrian/checks/base.py:110-124` catches a check exception and continues; `backend/src/adrian/worker/pipeline.py:159-177` logs the crash but scores only findings returned by surviving checks. If C04 crashes while the other checks pass, the scan can be `done` with a high score despite a missing critical check; the report’s `checks_not_run` is not a reason to distrust that score. Preserve partial findings, but set score to `None` (or expose an explicit incomplete-score state) whenever any check crashes, and test one/all checks crashing.

- **[should-fix] C01 can issue a deterministic fail when a notice page was captured.** `backend/src/adrian/checks/c01_notice_findable.py:58-64` returns early when no footer/form link looks like a notice, before checking captured page URLs; `_no_notice_page` at `:100-129` only recognizes nearby contact or a narrow rights phrase. A `/privacy.html` page discovered through a header link can be captured, yet if its text lacks those exact phrases C01 reports “no privacy notice” as a fail. Consider captured notice-like URLs/content before failing; where the 30-page crawl cannot prove absence, use needs-review.

- **[should-fix] C04’s deterministic consent classifier treats ordinary “update” checkboxes as consent.** `backend/src/adrian/checks/consent_request.py:17-21,32-39` matches `update` as an unbounded substring. A preselected checkbox labelled “Update my delivery address” is classified as consent, then `c04_no_preticked_consent.py:41-59` emits a critical fail. Require consent/marketing context or word boundaries and add negative tests for ordinary profile-preference checkboxes.

- **[should-fix before M6] Some distinct findings share one fingerprint.** The hash uses only check, page path, and `identity` (`backend/src/adrian/reporting/fingerprint.py:23-27`). C04 sets identity to `field_key` only (`backend/src/adrian/checks/c04_no_preticked_consent.py:57-59`), and `field_key` prefers the HTML `name`; two pre-ticked choices on one page sharing `name="marketing[]"` but having different labels therefore collide. C09 similarly keys a finding only by form-action path (`c09_children.py:89`). Include stable field/form discriminators (for example label/id plus normalized action) and test same-name sibling fields/forms so M6 diffs do not merge them.

Check purity is aligned with ADR-0011: the checks consume evidence and helpers, and the worker owns persistence. The failure case above is at the orchestration boundary, not inside a check.

## Top risks (your view)

1. **Retention is a public-launch blocker:** screenshot and scan data currently have no expiry path despite explicit retention promises.
2. **Reports can expose query-string personal data or tokens:** captured URLs flow into stored findings and unauthenticated report responses.
3. **A missing check can be masked by the score:** check crashes are isolated, but the resulting score is not marked incomplete.

M4 should also wait for a concurrency-safe spend cap and a measured 20-page time/RSS baseline. The Q9 pinned-origin and attempt-fenced lease changes are present in the reviewed candidate; I found no new finding there in this pass.
