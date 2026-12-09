"""
Real-site evaluation: scan public sites one by one and summarise each report.

Big picture: unit tests use fixture sites; this script checks how Adrian does on real ones.
It starts a scan through the API (local `make dev` by default), waits for it, saves the full
report as JSON and prints a compact summary: score, pages, every non-pass finding. Compare
two runs (before/after a change) to spot false positives and coverage gaps.

Usage:  python3 scripts/eval_real_sites.py OUTDIR https://site1 https://site2 ...
        ADRIAN_API=https://<domain>/api python3 scripts/eval_real_sites.py ...  (the pilot)
Scans run one at a time (one worker) and use AI within the configured daily budget.
"""

import json
import os
import sys
import time
import urllib.request

API = os.environ.get("ADRIAN_API", "http://localhost:8000/api")


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        API + path, data=data, method=method, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def scan(site: str, outdir: str) -> None:
    status, created = call("POST", "/scans", {"url": site})
    if status >= 400:
        print(f"## {site}: POST failed {status} {created}")
        return
    scan_id = created["id"]
    started = time.monotonic()
    notes_seen = 0
    while True:
        _, current = call("GET", f"/scans/{scan_id}")
        notes_seen = max(notes_seen, len(current.get("page_notes") or []))
        if current["status"] in {"done", "failed"}:
            break
        if time.monotonic() - started > 900:
            print(f"## {site}: still {current['status']} after 15 min")
            return
        time.sleep(3)
    elapsed = time.monotonic() - started
    if current["status"] == "failed":
        print(f"## {site}: FAILED in {elapsed:.0f}s: {current.get('error')}")
        return
    _, report = call("GET", f"/scans/{scan_id}/report")
    host = site.replace("https://", "").replace("http://", "").strip("/")
    with open(f"{outdir}/{host}.json", "w") as handle:
        json.dump(report, handle, indent=1)
    s = report["scan"]
    print(
        f"## {site}: score {s['score']} pages {s['pages_scanned']}/{s['pages_found']} "
        f"in {elapsed:.0f}s (live notes seen: {notes_seen}) id={scan_id}"
    )
    for page in report["pages"]:
        flag = f" [{page.get('capture_error')}]" if page.get("capture_error") else ""
        print(f"   page {page['url']}{flag}")
    for finding in report["findings"]:
        if finding["result"] == "pass":
            continue
        where = finding.get("page_url") or "site"
        print(
            f"   {finding['check_id']} {finding['result']:<12} {finding['severity']:<8} "
            f"{where} :: {finding['summary'][:150]}"
        )
    passes = [f["check_id"] for f in report["findings"] if f["result"] == "pass"]
    print(f"   passes: {' '.join(passes)}; not run: {report.get('checks_not_run')}")


if __name__ == "__main__":
    for target in sys.argv[2:]:
        scan(target, sys.argv[1])
