# ADR-0023: Monitoring v1 is a browser-saved site list and a printable report

- Date: 2026-12-04
- Status: Accepted
- Asked Avra? Yes. Q13, option B, approved 2026-12-04.

## Context
The M7 user review found that agencies, our first buyers, would pay for monitoring only if
they get one list of all their clients' sites, a report they can hand over under their own
name, and an alert when something gets worse. Today a monitor is one bookmarked link per
site, and nothing tells anyone when a re-scan finds new problems.

## Decision
- **Watched sites list, saved in the browser.** When someone creates a monitor, the web app
  stores its id and site in `localStorage`. A "Your watched sites" page lists them with the
  latest score. There are no accounts, so the list lives on one browser only, and the page
  says so.
- **Save as PDF.** The report gets a "Save as PDF" button that opens the browser's print
  dialog, plus a print layout. An optional "Prepared by" name (kept in `localStorage`) is
  printed at the top of the report.
- **Email alerts come later, with logins** (ADR-0008 puts logins before public launch).
  They need an email provider account and a confirmed address, which belong with logins.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| B: browser list and PDF now, email later (chosen) | No new accounts, no personal data stored; UI-only, so easy to replace | The list is lost if the browser is cleared; no alerts until logins exist |
| A: all three before launch | Closest to what agencies asked for | Needs an email provider account and stores email addresses before we have logins |

## Consequences
- Nothing new is stored on the server, which fits CLAUDE.md rule 13.
- When logins arrive, the browser list can be offered as an import into the account.
