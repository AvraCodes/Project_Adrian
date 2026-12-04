# ADR-0026: Host the pilot on one Mumbai VM with Docker Compose

- Date: 2026-12-04
- Status: Accepted (account setup and deploy wait for M8)
- Asked Avra? Yes. Q4, option B, approved 2026-12-04.

## Context
Q4 set a hard rule: the worker runs in Mumbai, so Adrian sees what Indian visitors see. M7
measured the inputs for the decision on a 21-page site: about 57 s per scan, and a peak of
478 MB for the worker plus Chromium (`docs/05-reviews/m7-measurements-2026-12-04.md`).

## Decision
For the pilot, run the web app, API, worker and Postgres together on one AWS Lightsail VM in
ap-south-1 (Mumbai), using Docker Compose. Screenshots stay on that VM's disk, so we don't
need object storage yet.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| B: one Mumbai VM (chosen) | About $12–24/mo list price; one machine; everything in India | We run backups, TLS and updates ourselves; one machine is a single point of failure |
| C: Vercel + Supabase (Mumbai) + a Mumbai VM | Managed Postgres and web hosting | About $37–57/mo; three services; screenshots need shared storage |

## Consequences
- The prices are global list prices. Confirm the Mumbai price in the console when the
  account is created. Creating the account and deploying both wait for Avra (M8).
- Move to C when we need managed backups, or more than one worker machine.
