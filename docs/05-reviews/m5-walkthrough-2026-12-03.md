# M5 user walkthrough (task 5.6) — 2026-12-03

The user-advocate agent walked the real report of a bad-shop scan (API, worker, real AI) as
Riya (agency owner) and Karan (non-technical D2C founder).

**Acceptance:** both named the report's top item as their first fix.
- Riya: "Put a line and a privacy-notice link inside the homepage newsletter form."
- Karan: "Add a sentence and a privacy link next to the email box on my homepage."

The top item is C03 on `/` (critical, −15), first in "Fix these first". Both answers match it.

**Acted on in M5:**
- "Fix these first" shows "points", the page, and a link to each card; ties go to the more
  severe check.
- A problem's proof is shown open.
- The score bar follows the same order as the list.
- The repeated "This needs a human to confirm" is dropped where the yes/no question already
  asks it.

**Logged for later:**
- export and white-label (M8 extras);
- re-scans (M6);
- Shopify-specific fix steps (scope: ask Avra);
- the same AI reasoning shown on C02, C07 and C12 (fixed in the QA-probes PR);
- children's-data severity on a kids page (legal call: ask Avra).

**Design rules (ARCHITECTURE §9):**
- one accent colour;
- severity in words on every card;
- no gradients, glassmorphism, emoji, AI badges or testimonials;
- 375px works with no horizontal scroll.
