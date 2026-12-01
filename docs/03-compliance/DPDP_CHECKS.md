# DPDP checks catalogue

*Owner: compliance-analyst agent. Status: **DRAFT — every legal reference marked VERIFY must
be checked against the official text before M3 ships, and the whole list reviewed by a
privacy lawyer before launch.***

## Ground rules

1. Adrian checks only what is **visible from outside the website**. Internal duties
   (security controls, retention, breach reporting, processor contracts) are out of reach;
   every report says so.
2. Each check has a **certainty level**:
   - **Deterministic** — we can prove it from evidence (a pre-ticked box, an HTTP form). Result: `fail`.
   - **Interpretive** — depends on judgement or on how regulators will read the law (e.g. do
     analytics cookies need consent under DPDP?). Result: `needs_review` with reasoning.
3. **Never cite a section or rule number from memory.** Fetch the official text, quote it in
   the check's notes, and remove `VERIFY` only then.
4. User-facing wording is plain language first, legal reference second.

## Official sources (read these, don't rely on summaries)

- DPDP Rules 2025 — PIB explainer (notified 13–14 Nov 2025):
  https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf
- DPDP Act 2023 and the Gazette notification of the Rules — get them from MeitY's website or
  India Code (search "Digital Personal Data Protection Act 2023 MeitY" and "DPDP Rules 2025
  gazette"). Save the PDFs' URLs here once found.
- Timeline (from law-firm summaries, VERIFY against the Gazette): most substantive
  obligations, including notices (Rule 3), from **14 May 2027**; Consent Manager rules from
  13/14 Nov 2026.

## Severity scale

| Severity | Meaning | Score weight |
| --- | --- | --- |
| critical | Clear breach of a core duty on a page users actually use | −15 |
| high | Likely breach, or a core duty missing site-wide | −8 |
| medium | Partial compliance or weak implementation | −4 |
| low | Best practice / clarity improvement | −1 |

`needs_review` findings count at half weight. Score floors at 0. (ADR-0006)

## The checks (v1)

| ID | Title (user-facing) | What we look for | Certainty | Default severity | Legal basis (VERIFY all) |
| --- | --- | --- | --- | --- | --- |
| C01 | Privacy notice is easy to find | A link to a privacy notice/policy on every scanned page (usually the footer) and the target page loads | Deterministic | high | Act — notice duty (s.5?) · Rules — Rule 3 notice |
| C02 | Privacy notice says what the law requires | Notice text covers: itemised personal data collected; specific purpose for each; how to withdraw consent; how to exercise rights; how to complain to the Data Protection Board | Interpretive (AI-graded, keyword fallback) | high | Rules — Rule 3 contents |
| C03 | Notice shown where data is collected | Every form that collects personal data has a notice or a link to it next to the form or on the same screen | Deterministic | critical | Act — notice must accompany or precede the consent request |
| C04 | Consent boxes are not pre-ticked | No consent/marketing checkbox is checked by default | Deterministic | critical | Act — consent must be a clear affirmative action (s.6?) |
| C05 | Trackers load before consent | Known advertising/analytics trackers make requests before the visitor interacts | Interpretive | high (ads trackers) / medium (analytics) | Act — consent requirement, read with legitimate-use exceptions; regulator position unclear |
| C06 | Saying no is as easy as saying yes | If a consent banner exists: a reject/decline option on the first layer, as prominent as accept | **Interpretive** until the legal basis is verified (M3 task 3.1). The Act's "withdraw as easily as you gave" duty is about *withdrawal*, not refusing up front, and the Act doesn't mandate cookie banners, so we can't yet state a missing reject button as a certain breach | high | Act — withdrawal as easy as giving consent (s.6?) — VERIFY whether it covers refusal at first layer |
| C07 | A way to withdraw consent | Notice or site explains how to withdraw consent, with a working link, email or form | Interpretive (AI) + keyword fallback | high | Act/Rules — withdrawal |
| C08 | Contact for privacy questions | A named contact (email/phone/form) for privacy or grievances is published | Deterministic (presence) | medium | Act — publish contact for questions about processing; grievance redressal (VERIFY section) |
| C09 | Children's data handled carefully | Forms asking age/date of birth, or child-focused pages, without any parental-consent step | Interpretive | high | Act — children's data and verifiable parental consent; Rules — parental consent rule (VERIFY number) |
| C10 | Only asks for data it needs | Forms collecting Aadhaar, PAN, bank details or similar where the purpose isn't stated | Interpretive | medium | Act — data limited to what is necessary for the purpose |
| C11 | Data is sent securely | Pages with forms served over HTTPS; forms don't post to `http://` URLs | Deterministic | critical | Act — reasonable security safeguards |
| C12 | Trackers are disclosed | Trackers detected on the site are named or described by category in the notice | Interpretive (AI) | medium | Rules — notice contents / purpose specification |
| C13 | Notice offered in Indian languages | Notice available in English and at least one other scheduled Indian language, or a language switcher exists | Interpretive | low | Act — notice in English or Eighth Schedule languages (VERIFY) |

**Single source rule:** the product shows titles and severities from each check's `CheckMeta`
in code (`GET /api/checks`). This file holds the legal reasoning. A test fails if the IDs
here and in code differ; when you change a title or severity, change both in the same PR.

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
- **C06 banner detection.** Look for visible elements containing accept-like button text
  (accept, agree, allow, ok, got it, स्वीकार) and check for reject-like text (reject, decline,
  deny, necessary only, manage) in the same container.
- **Interpretive results** always include `reasoning` in evidence and the phrase "needs a
  human to confirm" in the summary.

## Change log

| Date | Change | By |
| --- | --- | --- |
| 2026-12-02 | Initial draft of C01–C13 | Claude (planning) |
