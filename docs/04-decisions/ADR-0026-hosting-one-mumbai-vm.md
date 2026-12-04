# ADR-0026: Host the pilot on one Azure VM in India with Docker Compose

- Date: 2026-12-04 (revised twice the same day)
- Status: Accepted
- Asked Avra? Yes. Q4: one VM (option B), approved 2026-12-04. Revised because Avra has
  no paid cloud accounts but has Azure for Students ($100 credit).

## Context
Q4 set a hard rule: the worker runs in India, so Adrian sees what Indian visitors see (sites
show different consent banners by country). M7 measured one scan at about 57 s and 478 MB
peak for the worker plus Chromium (`docs/05-reviews/m7-measurements-2026-12-04.md`).

The first version of this ADR chose AWS Lightsail in Mumbai. Avra has no paid
subscriptions. His Azure for Students subscription allows five regions: malaysiawest,
eastasia, uaenorth, **indiasouthcentral** and indonesiacentral. India South Central
(Hyderabad) is the only one in India. Mumbai is not offered, but an Indian region gives
an Indian IP address, which is what the rule is for.

## Decision
- One Azure VM in **India South Central**: Ubuntu 24.04, **Standard_B2ats_v2** (2 vCPU,
  1 GB), the free-tier size (750 free hours a month). Avra can't top up credit, so the
  pilot must cost close to nothing; the $100 credit (renewed yearly while he is a
  student) pays only for extras such as the public IP.
- 1 GB tuning: 4 GB swap, worker shared memory capped at 512 MB, SCAN_MAX_PAGES=20 so a
  slower scan still finishes inside the hard timeout. A bigger machine can go back to 30.
- Everything on it with Docker Compose (`deploy/docker-compose.prod.yml`): Postgres, a
  one-off migration step, the API, **one** worker, the web app, and Caddy for automatic
  HTTPS. Only Caddy is reachable from outside.
- Address: the VM's free Azure DNS name (`<label>.indiasouthcentral.cloudapp.azure.com`)
  until we have a domain (one year free from the GitHub Student Pack).
- Screenshots stay on the VM's disk (Docker volume), so no object storage yet.
- Production safety: `ENVIRONMENT=production` makes startup refuse development settings;
  a host firewall rule blocks containers from the cloud metadata service.
- Guide: `deploy/README.md`.

## Options considered
| Option | Advantages | Trade-offs |
| --- | --- | --- |
| Azure for Students free-tier VM (B2ats_v2, 1 GB), India South Central (chosen) | No card; free hours cover it all month; Indian IP | 1 GB is tight (swap, slower scans, 20 pages); Hyderabad, not Mumbai |
| Azure for Students paid VM (B2s, 4 GB) | Comfortable memory | Uses up the $100 credit in a few months, which Avra can't top up |
| Oracle Cloud Always Free, Mumbai | Free indefinitely, up to 24 GB ARM | Needs a credit card (Indian PIN/RuPay debit cards are refused); free ARM capacity is often unavailable. Best upgrade path if Avra gets a card |
| AWS Lightsail Mumbai (first choice) | Simple, Mumbai | Paid account needed |

## Consequences
- We run backups, updates and TLS ourselves (Caddy does TLS). One machine is a single point
  of failure, which is acceptable for a pilot.
- When the credit runs low, or before a public launch, revisit: a paid VM in Mumbai, or
  managed Postgres plus object storage once the API and worker run on separate machines
  (Codex M7 review: the media store must be shared first).
