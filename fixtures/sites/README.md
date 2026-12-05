<!-- Fixture sites and expected planted findings for the M2 scanner tests. -->
# Scanner fixture sites

Both static sites have six linked pages and a `robots.txt` rule that disallows `/blocked.html`.
`bad-shop` contains one marked example for each check (and kids-club.html also trips C03, see the table); `good-shop` shows the corresponding
compliant pattern, plus a seventh page, `privacy-hi.html`: the Hindi version of its notice,
linked from `privacy.html` (its C13 example). Tracker URLs are real public reference URLs; scanner tests stub DNS for
those hosts so requests are recorded but never leave the test machine.

| Check | Page | What's planted | Expected result |
| --- | --- | --- | --- |
| C01 | kids-club.html | Missing privacy notice link on this page | Tip (no points; ADR-0020, ADR-0021) |
| C02 | privacy.html | Notice omits itemised data and purposes | Needs review |
| C03 | index.html | Newsletter form (asks for consent) has no nearby privacy notice | Fail |
| C03 | kids-club.html | Club form collects an email with no notice; it doesn't ask for consent | Needs review (ADR-0020) |
| C04 | signup.html | Marketing checkbox is pre-ticked | Fail |
| C05 | index.html | Meta Pixel request occurs before consent | Needs review |
| C06 | site-wide (banner on index.html) | Banner offers accept but no first-layer reject | Needs review |
| C07 | privacy.html | No consent withdrawal instructions | Needs review |
| C08 | site-wide | No privacy or grievance contact is published anywhere | Fail |
| C09 | kids-club.html | Child-focused form has no parent-consent step | Needs review |
| C10 | contact.html | Aadhaar field has no stated purpose | Needs review |
| C11 | signup.html | Account form action uses HTTP | Fail |
| C12 | privacy.html | The notice doesn't mention the tracking that runs on the site | Needs review |
| C13 | privacy.html | No scheduled-language version or switcher | Needs review |

`backend/tests/checks/test_fixture_sites.py` asserts this table exactly (no missing, no extra
findings) and that good-shop has none. The scanner acceptance run also checks that a pre-ticked box, an HTTP form action, tracker requests,
all forms and fields are captured; screenshots are written; the crawl stays on its origin and
honours robots.txt; and a private-IP image request is blocked with the safety flag off.
The private-IP image in bad-shop is a separate network-safety fixture, not a fourteenth
DPDP check violation.

`hostile/` is not a DPDP fixture and is not part of the tables above. Its `index.html` freezes
the browser with an endless script loop, to prove a scan still stops at its hard deadline;
`calm.html` is an ordinary page captured around it.

`spa-shop/` (M9 B1) is a site whose links exist only after JavaScript runs: `index.html` has
no `<a>` at all, and `footer.js` adds a footer linking `/privacy-policy.html`, `/contact.html`,
`/grievance.html`, a robots-disallowed `/blocked.html` and a `/catalogue.pdf`. Discovery reads
raw HTML and finds only the home page; capture must follow the rendered footer, capture the
three legal pages (so C01 and C08 pass), and never visit the blocked page or the PDF.
