# M9 E2 / E5 / B5: wording and legal notes for C01, C03, C06, C07, C08

*Owner: compliance-analyst. Written 2026-12-09. Status: **draft for the code PR**. The tech
lead merges the agreed parts into `DPDP_CHECKS.md` in the same PR as the code. Nothing here
changes a check until then.*

Adrian is a gap finder, not legal advice. Every string below is user-facing, so it is written
for a shop owner first; the legal reference sits in `legal_basis` and in DPDP_CHECKS.md.

House rules applied to every string (taken from the existing checks):
- Interpretive results and "we couldn't be sure" results end with `HUMAN_CONFIRM`
  ("This needs a human to confirm.").
- "Nothing to fix" is said when the owner may already be fine (as in C01's
  "notice-not-opened" tip).
- Passes have `fix=""`.
- `{n_pages}` means "1 page" or "N pages" (see item 1). `{contact}`, `{url}` and `{fields}`
  are filled in by the code.

---

## 1. E2: C01 and C08 when fewer than 3 pages were readable

**Result type:** `needs_review`. The severity stays high (it counts at half weight, ADR-0006).
These rows replace only the site-wide "absent" results: C01 `no-notice-anywhere` and C08
`no-privacy-contact`. Broken-link fails and per-page tips are unchanged.

**Why not `fail`:** the law asks for the contact and rights information to be "prominently"
published on the website (Rules r.9, r.14(1)). With 1–2 pages read, we can't prove it is
absent. That is a limit of our evidence, not a judgement about the law, so the check's
certainty stays `deterministic`. Only this result is downgraded.

**Page count helper:** `n_pages = "1 page" if n == 1 else f"{n} pages"`. n is never 0, because
a scan with no readable page gets no findings at all (pipeline.py).

| | C01 | C08 |
| --- | --- | --- |
| summary | `We couldn't find a privacy notice or other privacy information. We could only read {n_pages} of this site, so we may have missed it. This needs a human to confirm.` | `We couldn't find a contact for privacy questions. We could only read {n_pages} of this site, so we may have missed it. This needs a human to confirm.` |
| fix | `Check that your footer links to a privacy notice that opens. If it does, nothing to fix: some sites build their links with scripts our scanner couldn't read. If not, publish a privacy notice and link to it from the footer of every page.` | `Check that your privacy notice or contact page gives an email, phone number or form for privacy questions and complaints. If it does, nothing to fix. If not, publish one (for example privacy@yourdomain) and say it handles grievances too.` |
| evidence.reasoning | `Only {n} readable page(s) (fewer than 3), so absence can't be confirmed.` | same |
| identity | keep `("no-notice-anywhere",)`, so re-scans compare cleanly | keep `("no-privacy-contact",)` |

**New `review_question` (ADR-0021 needs one for any check that can return needs_review):**
- C01: `Does your site publish a privacy notice that visitors can find and open?`
- C08: `Does your site publish an email, phone number or form that answers privacy questions and complaints?`
  (This one also covers the B13 rows in item 2.)

**Legal basis note:** Rules r.9 and r.14(1), "prominently publish on its website or app"
`VERIFY-SOURCE`. Act s.8(9) for C08 (verified, quote below).

---

## 2. E5 B13: C08 should prefer a real privacy contact

**Legal point the code must respect.** Rules r.9 asks for the contact of *"the Data Protection
Officer, if applicable, or a person who is able to answer on behalf of the Data Fiduciary the
questions of the Data Principal about the processing of her personal data"*, published
"prominently … on its website or app". It does **not** require:
- the contact to sit inside the privacy notice (any prominent place on the site counts);
- a dedicated `privacy@` address (a general address is fine **if** that person answers
  privacy questions).

So:
- **Pass:** an email, phone or form that the page itself labels as being for privacy,
  grievances or data protection. That means one next to "grievance", "grievance officer",
  "data protection officer", "privacy officer", "privacy questions" or "data protection", or
  an address whose local part is `privacy@`, `dpo@`, `grievance@` or `dataprotection@`.
  Prefer the notice page, then the contact page, then any other page. Matches that come only
  from link text ("Privacy Policy" in the footer) don't count. Don't make "inside the notice"
  a condition of passing: r.9 doesn't ask for it.
- **needs_review:** the only contact near privacy words is a general one (`hello@`,
  `info@`, `support@`, `orders@`, `bulkorders@`, a customer-care number). We can't tell from
  outside whether that person answers privacy questions.
- **needs_review:** the notice names a privacy contact on a different domain from the site
  (the outbox.vc case). It is published, but it may not work. Our checks are pure (ADR-0011)
  and can't test the mailbox, so a human checks. This is a choice about how reliable our
  evidence is, not a legal rule.
- **fail:** unchanged (no contact anywhere, with 3 or more pages read).

| Row | Result | summary | fix |
| --- | --- | --- | --- |
| Labelled contact | `pass` | `You publish a contact for privacy questions: {contact}.` | `""` |
| Labelled form | `pass` | `You publish a form for privacy questions or complaints.` | `""` |
| General contact only | `needs_review` (high) | `The only contact we found near your privacy information is {contact}, which looks like a general address rather than one for privacy questions or complaints. This needs a human to confirm.` | `In your privacy notice, say who answers privacy questions and complaints, with an email or phone number (for example privacy@yourdomain). A general address is fine if it really handles these questions: say so in the notice.` |
| Contact on another domain | `needs_review` (high) | `Your privacy notice gives {contact}, which is on a different domain from this website, so we couldn't confirm it reaches you. This needs a human to confirm.` | `Send a test email to {contact}. If it bounces, replace it with a working address, ideally on your own domain.` |

Reasoning for the evidence of the needs_review rows:
- `General address near privacy wording; Rules r.9 accepts any person able to answer privacy questions, which we can't confirm from outside.`
- `Privacy contact is on a different domain from the site; we don't test mailboxes.`

Identity for the needs_review rows: `("privacy-contact-unclear",)`. It is kept separate from
`no-privacy-contact` so "what changed" doesn't call this case a fix.

**Legal basis note:** Act s.8(9) (verified); Rules r.9 `VERIFY-SOURCE`. Act s.6(3) also asks
every consent request to give the DPO's or an authorised person's contact details (verified).

---

## 3. E5 B16: C06 and C07 when the site has no consent mechanism

**Recommendation: confirm the plan. Give no row for either check until "not applicable"
exists.**

- **C06:** the check compares reject with accept on a banner. With no banner there is nothing
  to compare. A pass reads as praise, which is wrong when trackers fire before any click.
  C05 already reports those trackers, so no row loses nothing.
- **C07:** Act s.6(4) opens *"Where consent given by the Data Principal is the basis of
  processing"*. If the site never asks for consent, the duty to offer withdrawal has nothing
  to attach to. The real gap (processing with no consent asked for) belongs to C05 and C03.
  So again no row, not a pass.

**Watch-out for the code PR:** today no check returns an empty list for the whole site (only
C01 helpers do). Check that the report and "what changed" handle a check with zero rows
without showing it as "passed" or "fixed". A re-scan going from a pass row to no row must
not read as a change.

**Wording for later, when the "not applicable" state exists (0 points):**
- C06: `Not applicable: we didn't see a consent banner on the pages we read, so there was no reject option to compare.`
- C07: `Not applicable: we didn't see the site ask for consent on the pages we read, so there was nothing to withdraw.`

**Out of scope here, logged as an open question (Q-B):** "By using this site, you consent"
wording (outbox.vc). It is not a "clear affirmative action" (s.6(1)), but judging it is a new
interpretive check. It is not part of B16.

**Legal basis note:** Act s.6(4) (verified); s.6(1) for C06 by inference only (verified, see
DPDP_CHECKS.md C06).

---

## 4. E5 B9: newsletter form with no notice: `fail` or `needs_review`?

**Reading:** this is not a new legal question. Avra adopted L1 on 2026-12-02 (Q11,
ADR-0020). That decision says C03 fails (critical) for forms that ask for consent, *"a
consent or marketing checkbox, a newsletter or subscription"*. The C03 header and
`consent_request.py` already treat a newsletter as a consent request. B9 is a
**detection bug**: `asks_for_consent` reads only the form's action and field names, so a
bluetokai-style box (`contact[email]` + "SUBSCRIBE NOW SPECIAL OFFERS") is missed and drops
to needs_review.

Why the adopted reading holds:
- Act s.5(1): *"Every request made to a Data Principal under section 6 for consent shall be
  accompanied or preceded by a notice"*.
- A marketing sign-up is the person agreeing to receive offers. That is consent to use their
  email for a purpose the business picks, which is the s.6 consent pattern.
- Counter-argument for the lawyer: s.7(a) covers data *"voluntarily provided"* for *"the
  specified purpose"*, and someone typing an email to get a newsletter could be said to fit.
  But s.2(za) defines "specified purpose" as *"the purpose mentioned in the notice given by
  the Data Fiduciary"*, so even the s.7(a) route assumes a notice told the person the purpose.
  Either way, a sign-up box with no notice at all is hard to defend. (s.11(1) and s.12(1)
  also call s.7(a) a kind of consent: *"consent as referred to in clause (a) of section 7"*.)

**Detection advice (to keep false fails down):** treat the form as a sign-up when the submit
button, or the form's own container text, says subscribe, newsletter, sign up, "join our
list", "special offers" or "get updates". Page text outside the form's container must not
count, because a footer "Subscribe on YouTube" next to an enquiry form would give a false
critical fail. rtcamp's "SharePoint" bug (B4) shows how costly that is.

**Wording for the newsletter fail.** Today the consent-form summary says "asks for consent",
which a shop owner doesn't connect to a newsletter box. Use this when the form is a sign-up
(`MARKETING_SIGNUP` matched) and no consent checkbox is present. Keep the current string for
consent checkboxes.

- Result: `fail`, critical (as adopted).
- summary: `{where} signs people up for emails or offers ({fields}) without a privacy notice next to it. A sign-up asks for consent, so it needs a short notice with it.`
- fix: `Under the sign-up box, add one sentence on what you'll send and how to unsubscribe, with a link to your privacy notice.`
- Legal basis note: Act s.5(1) (verified); Rules r.3(b), r.3(c)(i) `VERIFY-SOURCE`.

```
DECISION NEEDED: Confirm a newsletter sign-up with no notice is a C03 fail (critical), as already adopted in L1.
Context: M9 E5/B9. QA found newsletter boxes reported as needs_review because detection missed them. ADR-0020 already says newsletters are consent requests, so the fix is detection. A lawyer could argue s.7(a) for sign-ups, so it is a fair moment to re-confirm.
Options:
  A) Fail (critical) when the button or form text says it is a sign-up. Matches ADR-0020 and s.5(1). Risk: a misread enquiry form gets a critical fail, so detection stays inside the form's container.
  B) needs_review (high) for sign-ups found only through button or container text. Fail only on action or field names. Safer against false fails, but inconsistent with ADR-0020.
My recommendation: A, because it is the adopted rule and the s.7(a) route still assumes a notice (s.2(za)). Put the s.7(a) point on the lawyer's list.
If no answer: A, limited to button text and the form's own container (never page-wide text), easy to switch to B.
```

---

## 5. B5: a notice found only by probing /privacy-policy etc.

**Reading.** No provision requires a link to a privacy-notice page (DPDP_CHECKS.md, C01
verdict). What r.9 and r.14(1) require is that the contact and the rights information be
published "prominently". A notice that exists but that no page links to is:
- fine in substance, when the pages we read show privacy information anyway (a footer
  contact, rights wording). A missing link is then good practice only: a **tip**, as the plan
  says;
- arguably **not "prominently" published**, when the unlinked notice is the only place the
  contact and rights information appear. Whether an unlinked page counts as "prominently"
  published is interpretation, so it can never be `fail`. Choosing between a tip and
  needs_review there is Avra's decision (below).

**Strings, tip (the plan's choice, 0 points, ADR-0021):**
- Result: `tip`, low. identity `("notice-not-linked",)`.
- summary: `Your privacy notice exists at {url}, but none of the pages we read links to it, so visitors may not find it.`
- fix: `Add a 'Privacy notice' link to the footer shared by every page. If your footer already links to it, nothing to fix: our scanner may have missed a link built by a script.`
- evidence: `{"found_by": "probing the usual address", "notice_url": url}`.

**Strings, needs_review (only if Avra picks B below):**
- Result: `needs_review`, high (half weight). Same identity.
- summary: `Your privacy notice exists at {url}, but none of the pages we read links to it, and they show no other privacy information. Visitors may not be able to find who to contact about their data. This needs a human to confirm.`
- fix: same as the tip.
- reasoning: `Rules r.9 and r.14(1) ask for the contact and rights information to be published "prominently"; an unlinked page may not meet that.`

The per-page "no link to your notice" tips should not also fire for every page in this case.
One site-wide row is enough: the plan already removes the C01 tip flood (B15).

**Legal basis note:** Rules r.9, r.14(1) (closest; no rule requires a link on every page)
`VERIFY-SOURCE`. The wording is the same as C01's existing `legal_basis`.

```
DECISION NEEDED: How should C01 report a notice that exists but that nothing links to?
Context: M9 B5 probes /privacy-policy etc. when no notice link is found (e.g. "sugar"). The law asks for the privacy contact and rights information to be published "prominently" (Rules r.9, r.14(1)); it doesn't require a link to a notice page.
Options:
  A) Always a tip (0 points). Simple; never overstates. Understates when the unlinked page is the only place the contact and rights information appear.
  B) Tip when the pages we read show other privacy information; needs_review (high, half weight) when the unlinked notice is the only privacy information. Closer to "prominently", one extra branch.
My recommendation: B, because a page nobody can reach is hard to call "prominently" published. Keep it needs_review, never fail, and confirm with a lawyer.
If no answer: A (the plan's tip), with the needs_review strings ready so switching is a small change.
```

---

## Open questions added

- **Q-A (B5):** the DECISION NEEDED above.
- **Q-B (consent by use):** should Adrian flag "by using this site you consent" wording as
  needs_review under s.6(1) "clear affirmative action"? It would be a new check id and a
  ruleset bump. Not for M9.
- **Q-C (B9):** confirm (DECISION NEEDED above), and add "s.7(a) for sign-ups" to the
  lawyer's review list.
- **Lawyer list:** r.14(3) is still printed with words missing. The 90-day grievance-response
  sub-check stays parked until the MeitY copy or the corrigendum G.S.R. 892(E) is seen.

## Sources used (read 2026-12-09)

- DPDP Act 2023, Gazette of India Extraordinary No. 25, 11 Aug 2023, TRAI-hosted signed copy:
  https://www.trai.gov.in/sites/default/files/2024-09/DPDT_11082024.pdf. Read in full today.
  Quotes checked: s.2(za), s.5(1), s.6(1), s.6(3), s.6(4), s.7(a), s.8(9), s.8(10), s.11(1),
  s.12(1), s.13(1).
  - s.2(za): *"'specified purpose' means the purpose mentioned in the notice given by the
    Data Fiduciary to the Data Principal in accordance with the provisions of this Act and
    the rules made thereunder"*.
  - s.6(4): *"Where consent given by the Data Principal is the basis of processing of personal
    data, such Data Principal shall have the right to withdraw her consent at any time, with
    the ease of doing so being comparable to the ease with which such consent was given."*
  - s.7(a): *"for the specified purpose for which the Data Principal has voluntarily provided
    her personal data to the Data Fiduciary, and in respect of which she has not indicated to
    the Data Fiduciary that she does not consent to the use of her personal data."*
  - s.8(9): *"A Data Fiduciary shall publish, in such manner as may be prescribed, the business
    contact information of a Data Protection Officer, if applicable, or a person who is able
    to answer on behalf of the Data Fiduciary, the questions, if any, raised by the Data
    Principal about the processing of her personal data."*
- DPDP Rules 2025, G.S.R. 846(E), facsimile of Gazette pp. 24–41 (third-party host, locator
  only): https://www.dpdpa.com/DPDP_Rules_2025_English_only.pdf. Read today. r.3, r.9 and
  r.14(1) match the quotes in DPDP_CHECKS.md.
  - r.9 `VERIFY-SOURCE`: *"Every Data Fiduciary shall prominently publish on its website or
    app, and mention in every response to a communication for the exercise of the rights of a
    Data Principal under the Act, the business contact information of the Data Protection
    Officer, if applicable, or a person who is able to answer on behalf of the Data Fiduciary
    the questions of the Data Principal about the processing of her personal data."*
- DPDP Rules 2025, MeitY copy:
  https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf. It
  still returns HTTP 403 to our fetcher, so the Rules quotes keep `VERIFY-SOURCE`.
