---
name: add-check
description: Use when adding or changing a DPDP compliance check in Adrian — walks through catalogue entry, legal verification, check code, tests and fixtures in the right order.
---

# Adding or changing a check

A check turns collected evidence into findings. Follow these steps in order.

1. **Catalogue first.** Ask the `compliance-analyst` agent to add or update the row in
   `docs/03-compliance/DPDP_CHECKS.md`: ID, user-facing title, what we look for, certainty
   (deterministic / interpretive), default severity, verified legal basis with quote + URL.
   No verified basis → mark VERIFY and raise a DECISION NEEDED for Avra.
2. **Evidence available?** Check `backend/src/adrian/scanner/evidence.py`. If the evidence
   the check needs isn't collected yet, add it to the scanner first (separate commit).
3. **Plant it.** qa-engineer adds one violation to `fixtures/sites/bad-shop` (with a
   `<!-- PLANTED: Cxx … -->` comment) and makes sure `good-shop` is compliant. Update
   `fixtures/sites/README.md`.
4. **Write the tests first** in `backend/tests/checks/test_cxx_<name>.py`: one failing case,
   one passing case, built from small hand-made evidence objects.
5. **Write the check** in `backend/src/adrian/checks/cxx_<name>.py`:
   - header docstring linking to the catalogue row and explaining the logic in plain words
   - implements the `Check` protocol from `checks/base.py` with a `CheckMeta` whose ID and
     title match the catalogue; register it in `REGISTRY`
   - pure function of `EnrichedSiteEvidence`; no DB, no network, no AI calls. If it needs an
     AI judgement, add an annotation in `ai/enrich.py` first and read it here, with a
     keyword fallback for when the annotation is `None` (ADR-0011)
   - interpretive → result `needs_review` with `reasoning` in evidence
   - define what goes into the finding's fingerprint (the evidence that identifies the
     problem, never wording or screenshots — ADR-0013)
   - bump `RULESET_VERSION`
   - `summary` and `fix` written for a shop owner, not a lawyer
6. **Run** `make test` and `make lint`; run a full scan of both fixture sites.
7. **Commit** as `feat(checks): add Cxx <title>` (+ separate `test(...)`/`docs(...)` commits
   if cleaner). Update `docs/STATUS.md`.
