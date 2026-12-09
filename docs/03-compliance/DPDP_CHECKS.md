# DPDP checks catalogue

*Owner: compliance-analyst agent. Status: **LEGAL REFERENCES CHECKED (M3.1, 2026-12-02).**
Act citations are checked against the Gazette text. Rules citations are checked against a
facsimile of the Gazette pages and still carry `VERIFY-SOURCE` until someone opens the
MeitY copy (see "Official sources"). The commencement date of the Act's own sections is
still `VERIFY`. Avra adopted all eleven legal recommendations (L1–L11) on 2026-12-02; the
table below reflects them. A privacy lawyer must review the whole list before launch.*

Adrian is a gap finder, not legal advice. Every report and every check description says so.

## Ground rules

1. Adrian checks only what is **visible from outside the website**. Internal duties
   (security controls, retention, breach reporting, processor contracts) are out of reach;
   every report says so.
2. Each check has a **certainty level**:
   - **Deterministic**: we can prove it from evidence (a pre-ticked box, an HTTP form). Result: `fail`.
   - **Interpretive**: depends on judgement or on how regulators will read the law (e.g. do
     analytics cookies need consent under DPDP?). Result: `needs_review` with reasoning.
     Never `fail`.
3. **Never cite a section or rule number from memory.** Fetch the official text, quote it in
   the check's notes, and remove `VERIFY` only then.
4. User-facing wording is plain language first, legal reference second.

**Tags used in this file**

- `VERIFY`: not yet confirmed from any official text. Do not show it to users as fact.
- `VERIFY-SOURCE`: the rule number and wording were read from a facsimile of the Gazette
  pages, but the copy came from a third-party host because MeitY's server refused our
  automated fetch. Before launch, a human opens the MeitY PDF in a browser, checks that the
  quote matches, and checks the corrigendum G.S.R. 892(E) (reported as dated 10 Dec 2025,
  not yet seen). Then remove the tag.
- No tag: quote checked against the Gazette text of the Act.

## Official sources (read these, don't rely on summaries)

| Document | URL | What we could read |
| --- | --- | --- |
| DPDP Act 2023 (Act No. 22 of 2023), Gazette of India Extraordinary, Part II Sec. 1, No. 25, 11 Aug 2023 (CG-DL-E-12082023-248045), digitally signed Gazette copy hosted by TRAI | https://www.trai.gov.in/sites/default/files/2024-09/DPDT_11082024.pdf | Full text, all 21 pages. **All Act quotes below come from here.** |
| DPDP Act 2023, MeitY copy (linked from the PIB explainer) | https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf | HTTP 403 to our fetcher |
| DPDP Act 2023, India Code | https://www.indiacode.nic.in/bitstream/123456789/22037/2/a2023-22.pdf | HTTP 403 to our fetcher |
| DPDP Rules 2025, G.S.R. 846(E), dated 13 Nov 2025, MeitY copy (linked from the PIB explainer) | https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf | HTTP 403 to our fetcher. **Open this in a browser to clear `VERIFY-SOURCE`.** |
| DPDP Rules 2025, facsimile of Gazette pages 24–41 (English), third-party host, **locator only** | https://www.dpdpa.com/DPDP_Rules_2025_English_only.pdf | Full text. Rules quotes below were read from here. |
| PIB backgrounder "DPDP Rules, 2025 Notified", 17 Nov 2025 | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf | Full text. Explainer, not law. Says the Rules were notified "on 14 November 2025". |
| Act commencement notification, reported as G.S.R. 843(E), 13 Nov 2025 | Not found on an official host | `VERIFY`. Known only from secondary summaries. |
| Rules corrigendum, reported as G.S.R. 892(E), 10 Dec 2025 | Not found on an official host | `VERIFY`. Contents unknown. It may change wording quoted below. |

### Timeline (when the duties apply)

- **Rules, confirmed from the text** (`VERIFY-SOURCE`). Rules r.1(2)–(4): *"(2) Rules 1, 2
  and 17 to 21 shall come into force on the date of their publication in the Official
  Gazette. (3) Rule 4 shall come into force one year after the date of publication of this
  Gazette. (4) Rules 3, 5 to 16, 22 and 23 shall come into force eighteen months after the
  date of publication of this Gazette."*
  - Every Rule Adrian relies on (r.3 notice, r.6 security, r.9 contact, r.10 children,
    r.12 child exemptions, r.14 rights and grievances) is in the **eighteen-month** group.
  - The notification is headed "New Delhi, the 13th November, 2025". The PIB explainer says
    the Rules were notified on 14 November 2025. Eighteen months later is therefore
    **13 or 14 May 2027**. The exact day depends on the actual Gazette publication date and
    how the period is counted, so it is `VERIFY` (see open question L10). Rule 4 (Consent
    Managers) started about 13/14 Nov 2026.
- **Act sections, not confirmed.** Act s.1(2): *"It shall come into force on such date as
  the Central Government may, by notification in the Official Gazette, appoint and different
  dates may be appointed for different provisions of this Act"*. The duties in ss.4–9 and 13
  apply only from the date set by that notification (reported as G.S.R. 843(E)). Secondary
  summaries say most of ss.3–17 start after eighteen months, but they disagree on the
  details. `VERIFY`. We have not seen the official text.
- **Until both dates are confirmed, the UI should say "applies from May 2027" and not give
  an exact day.**

### Possible exemptions to keep in mind

- Act s.17(3): the Government may *"notify certain Data Fiduciaries or class of Data
  Fiduciaries, including startups, as Data Fiduciaries to whom the provisions of section 5,
  sub-sections (3) and (7) of section 8 and sections 10 and 11 shall not apply."* We have
  not seen any such notification. If one is made, C02, C03 and C13 (which rest on s.5)
  would not apply to those businesses.
- Rules r.12 and the Fourth Schedule switch off s.9(1) and s.9(3) (children) for some
  classes of business (e.g. clinics, schools) and some purposes (e.g. *"creation of a user
  account for communicating by email"*). See C09.

## Severity scale

| Severity | Meaning | Score weight |
| --- | --- | --- |
| critical | Clear breach of a core duty on a page users actually use | −15 |
| high | Likely breach, or a core duty missing site-wide | −8 |
| medium | Partial compliance or weak implementation | −4 |
| low | Best practice / clarity improvement | −1 |

`needs_review` findings count at half weight. A `tip` (good practice, not a legal gap) costs
nothing (ADR-0021). Score floors at 0. (ADR-0006)

## The checks (v1)

The Certainty and Default severity columns still match the code (`CheckMeta`). Where the law
supports something narrower, the change is **proposed** in the notes below and in the open
questions. Avra adopted them on 2026-12-02 and they are applied below and in code (same PR).

| ID | Title (user-facing) | What we look for | Certainty | Default severity | Legal basis (details in "Legal basis, check by check") |
| --- | --- | --- | --- | --- | --- |
| C01 | Privacy notice is published | Fail (high) only when no page publishes privacy information: no notice link, no privacy contact, no wording about people's rights. A broken notice link (404/410 'not found') also fails; 401/403/429/5xx are how bot shields and rate limits answer automated visitors, so they never count as broken, but when no notice page could be opened at all the result is a low tip ("we couldn't open it"), never a pass (M9). Privacy information without a notice page, or a page without a notice link, is a low-severity tip | Deterministic | high (site-wide) / low (per-page tip) | No provision requires a privacy-policy link on every page. Closest: Rules r.9 and r.14(1) ("prominently publish on its website") `VERIFY-SOURCE`. Narrowed per L2. |
| C02 | Privacy notice covers the key points | Notice text covers: itemised personal data collected; specific purpose for each; how to withdraw consent; how to exercise rights; how to complain to the Data Protection Board | Interpretive (AI-graded, keyword fallback) | high | Act s.5(1)(i)–(iii); Rules r.3(a)–(c) `VERIFY-SOURCE` |
| C03 | Notice shown where data is collected | A form that asks for consent (consent/marketing checkbox, newsletter or subscription) and collects personal data, with **no** notice in or next to it (a notice link, or wording about the privacy notice or personal data in its container): fail. Other personal-data forms without one: needs review. The same form on many pages is one finding that lists the pages | Deterministic (consent forms) / Interpretive (other forms) | critical (consent forms) / high (other forms) | Act s.5(1). Applies only to consent requests. Act s.7(a) may cover simple enquiry forms. Narrowed per L1. |
| C04 | Consent boxes are not pre-ticked | No consent/marketing checkbox is checked by default | Deterministic | critical | Act s.6(1) ("clear affirmative action"). The Act does not mention pre-ticked boxes; the conclusion is an inference (L3). |
| C05 | No trackers before consent | Known advertising/analytics trackers make requests before the visitor interacts | Interpretive | high (ads trackers) / medium (analytics) | Act s.4(1), s.6(1), s.7, s.2(t); s.9(3) for children. No cookie-specific provision. |
| C06 | Saying no is as easy as saying yes | If a consent banner exists: a reject/decline option on the first layer, as prominent as accept | Interpretive. No provision covers refusing on the first layer. s.6(4) covers withdrawal only. | medium (L5) | Act s.6(1) ("free") by inference only; s.6(4) is about withdrawal |
| C07 | A way to withdraw consent | Notice or site explains how to withdraw consent, with a working link, email or form | Interpretive (AI) + keyword fallback | high | Act s.6(4), s.5(1)(ii); Rules r.3(c)(i) `VERIFY-SOURCE` |
| C08 | Contact for privacy questions is published | A contact (email/phone/form) for privacy or grievances is published | Deterministic (presence) | high (L11) | Act s.8(9), s.8(10), s.13(1)–(2), s.6(3); Rules r.9, r.14(3) `VERIFY-SOURCE` |
| C09 | Children's data handled carefully | Forms asking age/date of birth, or child-focused pages, without any parental-consent step | Interpretive | high | Act s.9(1), s.9(3), s.2(f); Rules r.10, r.12 + Fourth Schedule `VERIFY-SOURCE` |
| C10 | Only asks for data it needs | Forms collecting Aadhaar, PAN, bank details or similar where the purpose isn't stated | Interpretive | medium | Act s.6(1) ("limited to such personal data as is necessary"), s.5(1)(i); Rules r.3(b) `VERIFY-SOURCE` |
| C11 | Data is sent securely | Pages with forms served over HTTPS; forms don't post to `http://` URLs | Deterministic | critical | Act s.8(5); Rules r.6(1)(a) `VERIFY-SOURCE`. HTTPS is not named; encryption is given as an example (L6). |
| C12 | Notice explains tracking | When trackers are detected, the notice describes the tracking (what it collects and why). Naming the companies is not required | Interpretive (AI, keyword fallback) | low (L7) | Act s.5(1)(i); Rules r.3(b) `VERIFY-SOURCE`. Naming third parties in the notice is **not** required (compare s.11(1)(b)). |
| C13 | Notice offered in Indian languages | Notice available in English and at least one other scheduled Indian language, or a language switcher exists | Interpretive | low | Act s.5(3), s.6(3). The wording is ambiguous about whether English alone is enough (L8). |

**Single source rule:** the product shows titles and severities from each check's `CheckMeta`
in code (`GET /api/checks`). This file holds the legal reasoning. A test fails if the IDs
here and in code differ; when you change a title or severity, change both in the same PR.

## Legal basis, check by check

Each entry gives: the plain-English reason (as a shop owner would read it), then the exact
provision, a short verbatim quote, the source, and our verdict. Act quotes come from the
Gazette copy (TRAI URL above). Rules quotes come from the facsimile and carry `VERIFY-SOURCE`.

### C01: Privacy notice is easy to find

*Plain English:* people should be able to find out who to ask about their data and how to
use their rights. The law says some of this must be "prominently" on your website.

- Rules r.9 `VERIFY-SOURCE`: *"Every Data Fiduciary shall prominently publish on its website
  or app … the business contact information of the Data Protection Officer, if applicable,
  or a person who is able to answer on behalf of the Data Fiduciary the questions of the Data
  Principal about the processing of her personal data."*
- Rules r.14(1) `VERIFY-SOURCE`: *"the Data Fiduciary … shall prominently publish on its
  website or app, or both, as the case may be, — (a) the details of the means using which a
  Data Principal may make a request for the exercise of such rights"*.
- **Verdict: the law does not support the check as worded.** Neither the Act nor the Rules
  requires a "privacy policy" page, or a link to one on every page. The Act's notice
  (s.5(1)) is tied to each consent request, not to a site-wide page. What the law does
  require on the website is the r.9 contact and the r.14(1) rights information, published
  "prominently".
- **Proposed narrowest wording (L2):** "Privacy information is published on the site." Show
  `fail` (high) only when no page on the site publishes a privacy contact or a way to use
  your rights. If the link is missing on some pages only, show a low-severity tip.

### C02: Privacy notice covers the key points

*Plain English:* when you ask for someone's consent, the notice must list the data you
collect, why you collect it, and how the person can withdraw, use their rights and complain
to the Data Protection Board.

- Act s.5(1): *"Every request made to a Data Principal under section 6 for consent shall be
  accompanied or preceded by a notice … informing her,— (i) the personal data and the
  purpose for which the same is proposed to be processed; (ii) the manner in which she may
  exercise her rights under sub-section (4) of section 6 and section 13; and (iii) the manner
  in which the Data Principal may make a complaint to the Board"*.
- Rules r.3 `VERIFY-SOURCE`: the notice shall *"(a) be presented and be understandable
  independently of any other information …; (b) give, in clear and plain language, a fair
  account … which shall include, at the minimum, — (i) an itemised description of such
  personal data; and (ii) the specified purpose or purposes of …"* such processing. Under
  (c) it must also give *"the particular communication link for accessing the website or
  app"* and the means to withdraw consent, exercise rights and complain to the Board.
- **Verdict: supported.** Our five items match s.5(1) and r.3. Gap: r.3(c) also needs the
  "particular communication link" for the website or app; consider adding it to the AI
  rubric. Caveat: r.3 describes the notice that goes with a **consent request**. A
  privacy-policy page that lacks an item is not a breach by itself if the consent notice at
  the point of collection covers it. Keep this check Interpretive. Applies from the
  eighteen-month date. Could be switched off for notified startups (s.17(3)).

### C03: Notice shown where data is collected

*Plain English:* if a form asks for your consent, the explanation of what happens to your
data must come with it or before it.

- Act s.5(1): *"Every request made to a Data Principal under section 6 for consent shall be
  accompanied or preceded by a notice given by the Data Fiduciary to the Data Principal"*.
- Act s.4(1): personal data may be processed *"(a) for which the Data Principal has given
  her consent; or (b) for certain legitimate uses."*
- Act s.7(a), legitimate use: *"for the specified purpose for which the Data Principal has
  voluntarily provided her personal data to the Data Fiduciary, and in respect of which she
  has not indicated to the Data Fiduciary that she does not consent to the use of her
  personal data."* The Act's own examples (a pharmacy receipt by SMS, a broker contacted
  about rentals) are everyday enquiry situations.
- **Verdict: the law only partly supports the check as worded.** The notice duty is
  triggered by a **request for consent**. A plain contact or enquiry form, where the visitor
  hands over details to get a reply, may fall under s.7(a) and need no consent, and so no
  s.5 notice. Calling every personal-data form without a notice a certain `fail` at
  critical overstates the law.
- **Proposed narrowest wording (L1):** `fail` (critical) only when the form asks for consent
  (a consent or marketing checkbox, "I agree", "subscribe") and has no notice or link next
  to it. Any other personal-data form with no notice gets `needs_review` (high) with the
  reasoning "may rely on legitimate use under s.7(a)".

### C04: Consent boxes are not pre-ticked

*Plain English:* consent has to be something the person actively does. A box that is already
ticked for them is not that.

- Act s.6(1): *"The consent given by the Data Principal shall be free, specific, informed,
  unconditional and unambiguous with a clear affirmative action, and shall signify an
  agreement to the processing of her personal data for the specified purpose"*.
- **Verdict: well supported, but by inference.** The Act does not mention checkboxes. A box
  ticked by default is not the visitor's own "clear affirmative action". That is the
  natural reading, but no Indian regulator or court has said it yet. Detection stays
  deterministic only when the box is classified as consent or marketing, not "remember me"
  or terms of sale (L3).

### C05: Trackers load before consent

*Plain English:* advertising and analytics tools may collect information that identifies
visitors. If you rely on consent for them, they should not start before the visitor agrees.

- Act s.2(t): *"'personal data' means any data about an individual who is identifiable by or
  in relation to such data"*.
- Act s.4(1) (quoted under C03): processing needs consent or a legitimate use.
- Act s.9(3): *"A Data Fiduciary shall not undertake tracking or behavioural monitoring of
  children or targeted advertising directed at children."*
- **Verdict: Interpretive, keep `needs_review`.** The Act has no cookie or tracker
  provision. Whether tracker IDs or IP addresses are "personal data" here, and whether any
  s.7 legitimate use covers analytics, are open questions (L4). On child-directed pages,
  advertising trackers touch s.9(3) directly. A possible future sub-check is listed in L4.
- *Detection note (M9 C1):* capture scrolls some pages to wake lazy footers. Requests made
  after that scroll are stored with `phase: "after_scroll"`; C05 and C12 read only
  `phase: "load"` requests, so "before consent" means what it meant before scrolling was
  added. Whether scroll-triggered trackers should also count is an open legal question.

### C06: Saying no is as easy as saying yes

*Plain English:* putting a "Reject" button next to "Accept" is good practice. The law does
not mention cookie banners, but it says consent must be "free" and "unambiguous", and
regulators may read a banner with no way to refuse as falling short of that. The law
clearly says withdrawing consent must be as easy as giving it. It says nothing specific
about the first "accept / reject" screen.

- Act s.6(4): *"Where consent given by the Data Principal is the basis of processing of
  personal data, such Data Principal shall have the right to withdraw her consent at any
  time, with the ease of doing so being comparable to the ease with which such consent was
  given."*
- Act s.6(1): consent must be *"free"* and *"unambiguous with a clear affirmative action"*.
- The PIB explainer says *"Every person has the choice to allow or deny the use of their
  personal data."* That is an explainer, not law.
- Rules First Schedule Part B item 3(a) `VERIFY-SOURCE` has Consent Managers record
  *"Consents given, denied or withdrawn"*. Refusal is expected, but no screen design is
  required.
- **Verdict (task question settled): only withdrawal is covered.** s.6(4) covers withdrawing
  consent already given. No provision in the Act or the Rules covers refusing consent on the
  first layer of a banner, and the Act does not require cookie banners at all. A missing
  reject button can only be argued from s.6(1)'s "free" consent, which is interpretation.
  **C06 stays Interpretive (`needs_review`).** Severity high is hard to justify for a check
  with no direct provision. Medium is proposed (L5).

### C07: A way to withdraw consent

*Plain English:* if you rely on consent, people must be able to take it back as easily as
they gave it, and your notice must say how.

- Act s.6(4) (quoted under C06).
- Act s.5(1)(ii): the notice must inform her of *"the manner in which she may exercise her
  rights under sub-section (4) of section 6 and section 13"*.
- Rules r.3(c)(i) `VERIFY-SOURCE`: the notice must describe how she may *"withdraw her
  consent, with the ease of doing so being comparable to that with which such consent was
  given"*.
- **Verdict: supported.** The legal duty is clear. The check stays Interpretive only
  because the AI judges whether the explanation is adequate. It applies only where consent
  is the basis (s.6(4) opens with "Where consent … is the basis").

### C08: Contact for privacy questions

*Plain English:* your website must clearly show who people can contact with questions about
their data, and you must have a way to handle complaints.

- Act s.8(9): *"A Data Fiduciary shall publish, in such manner as may be prescribed, the
  business contact information of a Data Protection Officer, if applicable, or a person who
  is able to answer on behalf of the Data Fiduciary, the questions, if any, raised by the
  Data Principal about the processing of her personal data."*
- Rules r.9 `VERIFY-SOURCE` (the "manner prescribed"): *"Every Data Fiduciary shall
  prominently publish on its website or app"* that business contact information (quoted
  under C01).
- Act s.8(10): *"A Data Fiduciary shall establish an effective mechanism to redress the
  grievances of Data Principals."*
- Act s.13(1): *"A Data Principal shall have the right to have readily available means of
  grievance redressal provided by a Data Fiduciary or Consent Manager"*. s.13(2): the
  fiduciary *"shall respond to any grievances … within such period as may be prescribed"*.
- Rules r.14(3) `VERIFY-SOURCE`, quoted exactly as printed (the sentence appears to be
  missing words, and the corrigendum may fix this): *"Every Data Fiduciary and Consent
  Manager shall prominently publish on its website or app, or both, as the case may be,
  within a reasonable period not exceeding ninety days under its grievance redressal system
  for responding to the grievances of Data Principals"*.
- Act s.6(3): every consent request must provide *"the contact details of a Data Protection
  Officer, where applicable, or of any other person authorised by the Data Fiduciary to
  respond to any communication from the Data Principal"*.
- **Verdict: strongly supported, and deterministic for presence.** Act s.8(9) plus Rules r.9
  is the clearest website duty in the law. r.9 needs "business contact information" for a
  person who can answer privacy questions. It does not need a personal name, so the title
  should not promise a "named" contact. Possible sub-check once the corrigendum is seen: is
  the grievance response period (at most 90 days) published, per r.14(3)? A missing contact
  is a core duty missing site-wide, which our scale rates **high**, not medium (L11).

### C09: Children's data handled carefully

*Plain English:* anyone under 18 counts as a child. Before using a child's data you need
verifiable consent from a parent, and you may not track children or target ads at them.

- Act s.2(f): *"'child' means an individual who has not completed the age of eighteen
  years"*.
- Act s.9(1): *"The Data Fiduciary shall, before processing any personal data of a child …
  obtain verifiable consent of the parent of such child or the lawful guardian, as the case
  may be, in such manner as may be prescribed."*
- Act s.9(3) (quoted under C05).
- Rules r.10(1) `VERIFY-SOURCE` (the "manner prescribed"; **this is the verifiable parental
  consent rule**): *"A Data Fiduciary shall adopt appropriate technical and organisational
  measures to ensure that verifiable consent of the parent is obtained before the
  processing of any personal data of a child and shall observe due diligence, for checking
  that the individual identifying herself as the parent is an adult"*.
- Rules r.12 + Fourth Schedule `VERIFY-SOURCE`: s.9(1) and s.9(3) do not apply to listed
  classes (e.g. clinical establishments, educational institutions, crèches) or purposes
  (e.g. *"creation of a user account for communicating by email"*, age checks under r.10).
- Penalty context: Act Schedule item 3, breach of *"additional obligations in relation to
  children under section 9"*, *"May extend to two hundred crore rupees."*
- **Verdict: supported. Keep Interpretive.** A date-of-birth field does not prove the site
  processes children's data, and r.12 exemptions may apply. From outside we can see whether
  a parental step exists, but not whether it meets r.10's "due diligence".
- **Fix wording names no verification method** (M7 review). The r.10(1) text quoted above
  names none, so the fix says "verifiable consent" plus a check that the parent is an adult,
  and points to a privacy lawyer for the method. Re-check the rest of r.10 against the MeitY
  copy when clearing `VERIFY-SOURCE`.

### C10: Only asks for data it needs

*Plain English:* only ask for the details you need for the purpose you've explained. If you
ask for Aadhaar, PAN or bank details, say why.

- Act s.6(1): consent shall *"be limited to such personal data as is necessary for such
  specified purpose."*
- Act s.5(1)(i) and Rules r.3(b) `VERIFY-SOURCE` (quoted under C02): the notice must give an
  itemised list of the data and its specified purpose.
- **Verdict: supported as Interpretive.** "Necessary" is a judgement. The more solid,
  checkable ground is "the purpose isn't stated", under s.5(1)(i) and r.3(b). Other laws on
  collecting Aadhaar numbers are out of scope.

### C11: Data is sent securely

*Plain English:* personal data typed into your forms must be protected on its way to you.
Sending it over plain `http://` means anyone on the network can read it.

- Act s.8(5): *"A Data Fiduciary shall protect personal data in its possession or under its
  control … by taking reasonable security safeguards to prevent personal data breach."*
- Rules r.6(1)(a) `VERIFY-SOURCE`: the safeguards *"shall include, at the minimum, —
  (a) appropriate data security measures, such as securing of personal data through
  encryption, obfuscation, masking or the use of virtual tokens"*.
- Penalty context: Act Schedule item 1, *"May extend to two hundred and fifty crore
  rupees."*
- **Verdict: supported, but the final step is an inference.** Neither text names HTTPS.
  Encryption is given as an example of a minimum measure. A form that posts personal data
  to `http://` sends it with no encryption on the way, which is very hard to call
  "reasonable". A page served over HTTP that has no personal-data form does not engage
  s.8(5) by itself. Proposal in L6.

### C12: Trackers are disclosed

*Plain English:* your notice should explain what data your tracking tools collect and why.
The law does not require you to name each tool.

- Act s.5(1)(i) and Rules r.3(b) `VERIFY-SOURCE` (quoted under C02): itemised data and
  specified purposes.
- Act s.11(1)(b): on request, a person can obtain *"the identities of all other Data
  Fiduciaries and Data Processors with whom the personal data has been shared"*. Third
  parties must be named **on request**, not in the notice.
- **Verdict: the law does not support the check as worded.** No provision requires a notice
  to name tracker companies. If trackers rely on consent, the notice must describe the data
  and purposes. **Proposed wording (L7):** "Notice explains what tracking tools collect and
  why". Interpretive, low.

### C13: Notice offered in Indian languages

*Plain English:* people must be given the option to read your privacy notice in English or
in one of India's scheduled languages.

- Act s.5(3): *"The Data Fiduciary shall give the Data Principal the option to access the
  contents of the notice referred to in sub-sections (1) and (2) in English or any language
  specified in the Eighth Schedule to the Constitution."*
- Act s.6(3): every consent request must give *"the option to access such request in
  English or any language specified in the Eighth Schedule to the Constitution"*.
- **Verdict: the duty exists, but its scope is ambiguous.** "The option to access … in
  English or any language" can be read two ways. Reading 1: the person must be able to
  choose among English and the Eighth Schedule languages. Reading 2: offering English alone
  meets "English or …". Our check (English plus at least one other) assumes reading 1.
  The duty also covers the consent request itself (s.6(3)), not just the notice page.
  **Keep Interpretive, low** until L8 is answered.

## Per-check detection notes

Each check's file in `backend/src/adrian/checks/` starts with a header that links back to its
row here. Detailed rules:

- **C03 / C10 field classification.** First, rules: `input[type=email|tel]`, names/labels
  matching `name|mobile|phone|email|dob|birth|address|pincode|aadhaar|pan|gst|ifsc|account`.
  Only fields no rule can classify go to the AI (fast model), with the label, placeholder,
  name and surrounding text. Search boxes and newsletter-only email fields are still personal
  data (an email is personal data).
- **C03 "next to the form".** Notice counts as present if, within the `<form>` element or its
  nearest container section, there is a link whose text or href matches
  `privacy|data protection|notice` or explanatory text containing "personal data".
- **C05 tracker list.** `scanner/trackers.py` holds domain → company → category
  (`advertising` | `analytics` | `session_replay` | `tag_manager`). Start with: Meta
  (connect.facebook.net, facebook.com/tr), Google Ads/DoubleClick, Google Analytics
  (google-analytics.com, gtag via googletagmanager.com), Hotjar, Microsoft Clarity, LinkedIn
  Insight, TikTok Pixel, Criteo, Taboola, Outbrain, Mixpanel, Amplitude, Segment, MoEngage,
  CleverTap, WebEngage. Keep the list in a plain data file; QA adds new ones as found.
  Added from real scans (QA B14): Quora, X/Twitter ads, Bing UET, Pinterest, Reddit, Branch,
  Trackier, EasyInsights, Ahrefs, Jetpack stats; listed by their tracking host only
  (`bat.bing.com`, never `bing.com`).
- **C06 banner detection.** Look for visible elements containing accept-like button text
  (accept, agree, allow, ok, got it, स्वीकार) and check for refusal text (reject, decline,
  deny, refuse, necessary only, essential only) in the same container. "Manage preferences"
  is not a refusal: it opens more choices (QA probes, 2026-12-03).
- **Interpretive results** always include `reasoning` in evidence and the phrase "needs a
  human to confirm" in the summary.

## Open legal questions for Avra

**Answered 2026-12-02: Avra adopted every recommendation** (L1 B, L2 B, L3 A, L4 B with the
children's-ads check added later, L5 B, L6 A, L7 B, L8 A, L9 A, L10 A, L11 B). Logged as Q11 in
`docs/OPEN_QUESTIONS.md`; reasoning in ADR-0020. **A privacy lawyer reviews all of them
before public launch.** The questions are kept below as the record of why.

```
DECISION NEEDED (L1): Should C03 fail every personal-data form without a notice, or only forms that ask for consent?
Context: Act s.5(1) requires a notice only with a "request … for consent". Act s.7(a) lets a business use data a person voluntarily gave for a stated purpose without consent, e.g. an enquiry form.
Options:
  A) Keep: fail (critical) on any personal-data form with no notice. Simple, but overstates the law for enquiry forms.
  B) Fail (critical) only when the form asks for consent (checkbox, "I agree", subscribe). Other forms get needs_review (high). Matches the text, but needs a consent-request detector.
My recommendation: B, because the duty is tied to the consent request.
If no answer: I'll continue with B for wording and keep A's code path behind the classifier so it's easy to switch.
```

```
DECISION NEEDED (L2): What should C01 ("privacy notice easy to find") claim?
Context: No provision requires a privacy-policy page or a link on every page. Rules r.9 and r.14(1) require some information to be "prominently" published on the website.
Options:
  A) Keep: fail (high) when any scanned page lacks a privacy link. Easy to explain, not grounded in the text.
  B) Fail (high) only when no page publishes a privacy contact or rights information. Missing links on some pages become a low-severity tip.
My recommendation: B.
If no answer: Retitle the user-facing explanation as best practice, and only call it a legal gap when nothing is found site-wide.
```

```
DECISION NEEDED (L3): Is a pre-ticked consent box a certain breach (fail) or needs_review?
Context: Act s.6(1) says "clear affirmative action". It does not mention checkboxes, and there is no Indian guidance yet.
Options:
  A) Keep Deterministic fail (critical), limited to boxes classified as consent or marketing.
  B) needs_review (high).
My recommendation: A. The text is directly on point and a pre-ticked box is not the person's own action. Confirm with a lawyer.
If no answer: A, with the classifier limited to consent/marketing boxes.
```

```
DECISION NEEDED (L4): How should C05 treat analytics trackers, and should we add a children's tracking check?
Context: The Act has no cookie provision. Whether tracker IDs or IP addresses are "personal data" (s.2(t)) and whether analytics can rely on a legitimate use (s.7) are untested. s.9(3) bans tracking and targeted ads directed at children outright.
Options:
  A) Keep C05 needs_review for all trackers (ads high, analytics medium). No children's sub-check.
  B) As A, plus a future needs_review sub-check: advertising trackers on child-directed pages (s.9(3)).
My recommendation: B, added later as a new check ID (with a RULESET_VERSION bump).
If no answer: A.
```

```
DECISION NEEDED (L5): C06 severity, now that we know no provision covers refusing on the first layer.
Context: s.6(4) covers withdrawal only. A reject button can only be argued from s.6(1) "free" consent.
Options:
  A) Keep needs_review, high.
  B) Keep needs_review, medium.
My recommendation: B. High overstates a duty that the text does not state.
If no answer: Keep high in code until the PR that changes CheckMeta. The wording already says "needs a human to confirm".
```

```
DECISION NEEDED (L6): C11, is a form posting to http:// a certain breach of "reasonable security safeguards"?
Context: Act s.8(5) and Rules r.6(1)(a) name encryption as an example minimum measure, not HTTPS. The penalty tier is the highest (up to ₹250 crore).
Options:
  A) Fail (critical) when a personal-data form posts to http:// or sits on an http:// page. Pages with no personal-data form are not a finding.
  B) needs_review (high) in all cases.
My recommendation: A. Sending personal data in clear text is hard to defend as reasonable. Confirm with a lawyer.
If no answer: A, limited to pages with personal-data forms.
```

```
DECISION NEEDED (L7): C12, reword from "trackers are named" to "notice explains what tracking tools collect and why"?
Context: No provision requires naming third parties in the notice. s.11(1)(b) gives the identities on request only.
Options:
  A) Keep wording and medium severity.
  B) Reword. Pass if the notice describes tracking data and purposes, even without names. Lower to low.
My recommendation: B.
If no answer: B for user-facing wording. Severity stays as in code until the CheckMeta PR.
```

```
DECISION NEEDED (L8): C13, does s.5(3) require offering a language other than English?
Context: "the option to access … in English or any language specified in the Eighth Schedule" can mean "a choice among these" or "English is enough". s.6(3) says the same about consent requests.
Options:
  A) Check for English plus one or more Eighth Schedule languages (current). needs_review, low.
  B) Treat English-only as compliant and show language availability as a low "good practice" tip.
My recommendation: A. Keep needs_review low, and explain both readings in the reasoning.
If no answer: A.
```

```
DECISION NEEDED (L9): What should reports say before the duties start?
Context: The Rules we rely on (r.3, r.6, r.9, r.10, r.14) start eighteen months after publication (r.1(4)). The Act sections' start date (reported G.S.R. 843(E)) is unverified. Scans today report gaps against duties that are not yet in force.
Options:
  A) Show every finding with "applies from May 2027" until that date.
  B) Show findings without dates.
My recommendation: A. It is accurate and still motivates fixing.
If no answer: A.
```

```
DECISION NEEDED (L10): Exact start date: 13 or 14 May 2027?
Context: The Rules notification is dated 13 Nov 2025. PIB says notified 14 Nov 2025. The Act commencement notification (G.S.R. 843(E)) has not been seen on an official host. The corrigendum G.S.R. 892(E) has not been seen either.
Options:
  A) Say "May 2027" in the UI until a human confirms both notifications from eGazette/MeitY.
  B) Pick 14 May 2027 now.
My recommendation: A. Someone opens the MeitY and eGazette PDFs in a browser (our fetcher is blocked).
If no answer: A.
```
**Answer (2026-12-05):** A (Avra, OPEN_QUESTIONS Q21). The report, home page and FAQ say
"May 2027" with no day.

```
DECISION NEEDED (L11): Raise C08 (privacy contact) from medium to high?
Context: Act s.8(9) plus Rules r.9 is the clearest website duty in the law. Our scale says high = "a core duty missing site-wide". Also, r.9 does not require a personal name.
Options:
  A) Keep medium, title "named contact".
  B) Raise to high, title "Contact for privacy questions is published" (no "named").
My recommendation: B.
If no answer: Keep medium in code until the CheckMeta PR. Drop "named" from the user-facing description now.
```

## Change log

| Date | Change | By |
| --- | --- | --- |
| 2026-12-02 | Initial draft of C01–C13 | Claude (planning) |
| 2026-12-02 | M3.1: checked every legal reference. Act quotes verified against the Gazette copy (11 Aug 2023). Rules quotes read from a Gazette facsimile of G.S.R. 846(E), tagged `VERIFY-SOURCE` until checked on MeitY. Rules commencement confirmed from r.1. Act commencement (G.S.R. 843(E)) still `VERIFY`. Found the law does not support C01 and C12 as worded and only partly supports C03. C06 stays Interpretive (s.6(4) covers withdrawal only). Proposed severity changes C06↓, C08↑, C12↓. Added "Legal basis, check by check" and 11 open legal questions. No certainty or severity changed in the table (code must change in the same PR). | compliance-analyst |
| 2026-12-02 | Avra adopted L1–L11. Table updated: C01 narrowed to "published" (per-page link is a low tip), C03 fails only consent forms (others needs review, high), C06 medium, C08 high and "published" (no "named"), C12 reworded to "notice explains tracking", low. Code changed in the same PR (RULESET_VERSION 2026.12.3). | Claude (tech lead) |
| 2026-12-02 | CodeRabbit review of PR #11 applied: C01 site-wide fail only when no privacy information at all (L2 as adopted) and broken links detected from crawler errors; C03 reads the form's container; C04 ignores sales-terms boxes; C07 applies only where consent is asked and ignores negations; C08 accepts a privacy-request form; C09/C10/C12/C13 wording rules tightened. RULESET_VERSION 2026.12.4. | Claude (tech lead) |
| 2026-12-02 | M3 review (Codex + user advocate): each check gets a problem-phrased title for failures (C05's requirement title becomes "No trackers before consent"); plainer summaries; C01 counts header links and captured notice pages; C04 no longer reads "update my address" as consent. No change in what is legal basis or severity. | Claude (tech lead) |
| 2026-12-03 | CodeRabbit follow-ups on PR #11: C01 catches a notice link that redirects to an error; C03 reads the nearest section around a form; C07 needs a route (email, link, settings) and ignores two-word negations; C08 accepts a form labelled as a privacy or grievance enquiry; C09 needs consent wording for "guardian" too; C13 ignores Indian-script digits; notice text comes only from pages whose address is the notice. RULESET_VERSION 2026.12.4 (same unmerged PR). | Claude (tech lead) |
| 2026-12-03 | Task 3.8 (Q12, ADR-0021): each check carries a short `legal_basis` copied from this table (a test keeps every cited section/rule present in its row), a `fix_group` and, where it can return needs-review, a yes/no `review_question`. C01's best-practice results are now `tip` (no points). RULESET_VERSION 2026.12.5. | Claude (tech lead) |
| 2026-12-03 | M4: with an API key, C02, C07 and C12 prefer the AI notice reader's verdict (with quotes copied from the notice; invented quotes are dropped) and C10 also checks identifiers only the AI recognises. AI results are only ever pass or needs review (ADR-0005). Without a key, behaviour is unchanged. RULESET_VERSION 2026.12.6. | Claude (tech lead) |
| 2026-12-03 | QA probes (Codex): C06 no longer counts "Manage preferences" as a refusal; C09 passes only when the form has a required parent/guardian step (a parent's email or phone, or a required consent box), not wording alone; C07/C12 give their own AI reasoning instead of repeating C02's. C13's switcher rule is unchanged (it is the adopted rule). RULESET_VERSION 2026.12.7. | Claude (tech lead) |
| 2026-12-04 | M9 A1: pages that are not the real site (HTTP 401/403/429/5xx, bot-check pages, Chromium error pages, empty shells) are recorded with `capture_error` and skipped by every check; a site whose home page or most pages are walled off gets no score. C01's broken-link rule counts only 404/410; a notice we couldn't open (403/429/5xx) is a low tip, not a pass. RULESET_VERSION 2026.12.9 (same unmerged PR). | Claude (tech lead) |
| 2026-12-04 | M9 E3 (QA B4, B11, B12): consent wording matches "share"/"sharing" as whole words only (not "SharePoint", "shareholder"); a form whose only personal field is a pincode is not collecting personal data (delivery checks); C09 ignores adult contexts (franchise, dealer, career forms) and judges a form repeated across most pages by the form, not one product page's title ("pre-teen"). RULESET_VERSION 2026.12.10. | Claude (tech lead) |
| 2026-12-04 | M9 E1, B14, B17: C03 and C09 report a form repeated across the site once, listing up to 10 of its pages and counting the rest, instead of once per page (forms are matched by where they send data plus their field names; an action that is just the page itself is ignored). The score is unchanged. The tracker list adds Quora, X/Twitter ads, Bing UET, Pinterest, Reddit, CleverTap's regional hosts, Branch, Trackier, EasyInsights, Ahrefs and Jetpack stats, by their tracking hosts only. Summaries name a field by its label, then its placeholder, then its code name. RULESET_VERSION 2026.12.11. | Claude (tech lead) |
| 2026-12-09 | M9 C1, E4: capture scrolls the home page and pages whose footer shows no privacy link (lazy footers); C05 and C12 ignore requests made after that scroll. Pages ranked as privacy notices keep up to 60 000 characters of text (others 12 000), so late withdrawal and rights sections are read. Inputs outside a `<form>` that sit with a submit-like button count as a form (search boxes excluded). Footer links also come from elements whose id or class contains "footer". No legal basis or severity changed. RULESET_VERSION 2026.12.12. | Claude (tech lead) |
