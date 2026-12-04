# M7 measurements: scan time and worker memory (2026-12-04)

Input for the hosting decision (OPEN_QUESTIONS Q4). Plan M7 acceptance asks for average scan
time and peak worker memory on a local site.

## Setup

- Machine: Apple M2, 8 GB RAM, 8 cores (Avra's laptop). One worker process.
- Site: a 21-page copy of the `bad-shop` fixture (its 6 pages plus 14 generated "care guide"
  pages linked from the home page), served by `python -m http.server` on localhost. Its home
  page still loads the real Meta Pixel script from the internet.
- Settings: `.env` defaults (30-page cap, 20 s page timeout, 360 s hard limit, 1 s polite delay
  between pages), `ALLOW_PRIVATE_TARGETS=true`, real AI (Claude) on, `LOG_FORMAT=json`.
- Method: queue a scan, start the worker (`python -m adrian.worker.main`), and every 0.25 s add
  up the memory (RSS) of the worker and all its child processes (Chromium and its helpers).
  Three scans in a row. The script is not in the repo; it lived in the session scratchpad.

## Results

| Run | Result | Wall time | Pages | Capture | AI enrich | Checks |
|---|---|---|---|---|---|---|
| 1 | done | 61.9 s | 21 | 52.3 s | 8.9 s | 0.02 s |
| 2 | done | 54.3 s | 21 | 52.2 s | 0.03 s (AI cache hit) | 0.01 s |
| 3 | done | 54.6 s | 21 | 52.4 s | 0.03 s (AI cache hit) | 0.01 s |

- **Average scan time: 56.9 s** (about 62 s when the AI isn't cached, as on a new site).
- **Peak memory, worker plus Chromium: 478 MB.** The idle worker uses 119 MB.

## What this means for hosting (Q4)

- Capture accounts for almost all of the time: about 2.5 s per page, of which 1 s is the polite
  delay. Real sites are slower than localhost, so expect 1.5 to 3 minutes for a 30-page scan.
  That matches what the scan page tells the user.
- One worker needs about 0.5 GB of memory at peak. A 1 GB machine runs one worker with room for
  the API; 2 GB runs two workers. CPU was never the limit.
- Throughput of one worker: roughly 40 to 60 scans an hour.
- This is a localhost site. The real-world run (7.1, waiting for the Q5 site list) should
  confirm the numbers on heavy Shopify and WordPress pages, where Chromium uses more memory.
