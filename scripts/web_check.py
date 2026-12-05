"""
Web check: open the web app in a real browser and assert the round-2 layout rules.

Big picture: some promises in docs/02-plan/FRONTEND_ROUND2_PLAN.md (§1, §7) can only be
checked in a real browser, not in jsdom: nothing animates when the visitor asks for
reduced motion, nothing scrolls sideways on a 390 px phone, the home page's headline and
button fit in the first 900 px, the page uses the width of a 1920 px screen, no paragraph
runs wider than 75 characters, and the report's side rail disappears when printed. This
script opens each page in Chromium (the same Playwright the scanner uses, so no new
dependency), measures those things, prints PASS or FAIL for each, and exits non-zero if
any failed. With --shots it also saves screenshots at 390, 1024, 1440 and 1920 px, in
light and dark.

The scan pages need a finished report and a scan in progress. Rather than starting real
scans, the browser's calls to the API for the made-up scan ids below are answered with
the sample data in this file, so the check is the same every run and needs no worker.

Run it (from the repo root):  make web-check            (defaults to http://localhost:3000)
                              make web-check URL=http://localhost:3200 SHOTS=/tmp/shots
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, Route, sync_playwright

# --- Sample API answers -------------------------------------------------------------------
# Shaped like the API's ScanOut and ReportOut (apps/web/src/lib/api-types.ts). The site is
# fictional (".example" is reserved).

SITE = "https://shop.example"
REPORT_ID = "web-check-report"
RUNNING_ID = "web-check-running"
QUEUED_ID = "web-check-queued"


def scan_out(scan_id: str, **changes: Any) -> dict[str, Any]:
    """A ScanOut for one of the made-up scans; `changes` override the finished defaults."""
    base: dict[str, Any] = {
        "id": scan_id,
        "site_id": "web-check-site",
        "origin": SITE,
        "status": "done",
        "trigger": "manual",
        "ruleset_version": "web-check",
        "pages_found": 18,
        "pages_scanned": 17,
        "score": 41,
        "error": None,
        "created_at": "2026-12-04T09:00:00Z",
        "started_at": "2026-12-04T09:00:05Z",
        "finished_at": "2026-12-04T09:02:40Z",
        "reused": False,
        "recent_pages": [],
    }
    return {**base, **changes}


def finding(
    fid: int, check_id: str, result: str, severity: str, title: str, **extra: Any
) -> dict[str, Any]:
    """A FindingOut with plain defaults; `extra` fills in summary, fix, evidence and so on."""
    base: dict[str, Any] = {
        "id": fid,
        "check_id": check_id,
        "result": result,
        "severity": severity,
        "title": title,
        "summary": "What we saw, in one or two plain sentences, so a reader knows what it is.",
        "fix": "What to change on the site, in plain words, so the owner can act on it.",
        "page_url": f"{SITE}/",
        "evidence": {},
        "fingerprint": f"web-check-{fid}",
        "review_question": None,
        "legal_basis": None,
        "fix_group": None,
        "screenshot_url": None,
    }
    return {**base, **extra}


REPORT: dict[str, Any] = {
    "scan": scan_out(REPORT_ID),
    "findings": [
        finding(
            1,
            "C03",
            "fail",
            "critical",
            "Sign-up form collects data without a notice",
            page_url=f"{SITE}/newsletter",
            evidence={
                "form_action": f"{SITE}/subscribe",
                "personal_fields": ["name", "email"],
                "pages": [f"{SITE}/newsletter", f"{SITE}/", f"{SITE}/blog"],
                "more_pages": 2,
            },
        ),
        finding(
            2,
            "C04",
            "fail",
            "high",
            "A consent box is ticked before the visitor chooses",
            page_url=f"{SITE}/checkout",
            evidence={"field": "marketing_opt_in", "label": "Send me offers"},
        ),
        finding(
            3,
            "C05",
            "needs_review",
            "high",
            "An advertising tracker loads before the visitor chooses",
            review_question="Does this tracker only run after the visitor agrees?",
            evidence={
                "trackers": ["Meta Pixel"],
                "request_url": "https://connect.facebook.net/en_US/fbevents.js",
            },
        ),
        finding(
            4,
            "C13",
            "needs_review",
            "low",
            "Privacy notice is in English only",
            page_url=f"{SITE}/privacy",
            review_question="Do many of your visitors read another Indian language?",
        ),
        finding(5, "C08", "pass", "medium", "Grievance contact is published"),
        finding(6, "C01", "pass", "high", "Privacy notice is published"),
    ],
    "pages": [
        {
            "url": f"{SITE}/",
            "http_status": 200,
            "title": "Home",
            "screenshot_url": None,
            "capture_error": None,
        },
        {
            "url": f"{SITE}/newsletter",
            "http_status": 200,
            "title": "Newsletter",
            "screenshot_url": None,
            "capture_error": None,
        },
        {
            "url": f"{SITE}/blog",
            "http_status": None,
            "title": None,
            "screenshot_url": None,
            "capture_error": "page did not respond in time",
        },
    ],
    "score_deductions": [
        {
            "check_id": "C03",
            "title": "Sign-up form collects data without a notice",
            "result": "fail",
            "points": 30,
            "pages": 5,
        },
        {
            "check_id": "C04",
            "title": "A consent box is ticked before the visitor chooses",
            "result": "fail",
            "points": 15,
            "pages": 1,
        },
        {
            "check_id": "C05",
            "title": "An advertising tracker loads before the visitor chooses",
            "result": "needs_review",
            "points": 10,
            "pages": 1,
        },
        {
            "check_id": "C13",
            "title": "Privacy notice is in English only",
            "result": "needs_review",
            "points": 4,
            "pages": 1,
        },
    ],
    "checks_not_run": [],
    "notice_draft": "# Privacy notice\n\nWe collect your name and email to send the newsletter.",
    "duties_apply_from": "14 May 2027",
    "disclaimer": "Adrian finds compliance gaps. It is not legal advice.",
}

# The answer for each made-up scan id. A running scan is mid-way: 7 of 18 pages read.
SCANS: dict[str, dict[str, Any]] = {
    REPORT_ID: scan_out(REPORT_ID),
    RUNNING_ID: scan_out(
        RUNNING_ID,
        status="running",
        score=None,
        finished_at=None,
        pages_found=18,
        pages_scanned=7,
        recent_pages=["/privacy", "/contact", "/collections/tea", "/pages/about", "/"],
    ),
    QUEUED_ID: scan_out(
        QUEUED_ID,
        status="queued",
        score=None,
        started_at=None,
        finished_at=None,
        pages_found=0,
        pages_scanned=0,
    ),
}


def answer_api(route: Route) -> None:
    """Answer the browser's API calls for the made-up scans; let everything else through."""
    path = route.request.url.split("/api/scans/", 1)[1].split("?", 1)[0]
    scan_id, _, rest = path.partition("/")
    if scan_id not in SCANS:
        route.continue_()
    elif rest == "report":
        route.fulfill(status=200, content_type="application/json", body=json.dumps(REPORT))
    else:
        route.fulfill(status=200, content_type="application/json", body=json.dumps(SCANS[scan_id]))


# --- Pages and the checks run on them ----------------------------------------------------

# (name for the output, path). /checks is skipped with a note until it exists.
# Resolves once every finite animation on the page has finished.
SETTLE_ANIMATIONS = """() => Promise.all(document.getAnimations()
  .filter((a) => a.effect && a.effect.getComputedTiming().iterations !== Infinity)
  .map((a) => a.finished.catch(() => undefined)))"""

PAGES = [
    ("home", "/"),
    ("checks", "/checks"),
    ("report", f"/scan/{REPORT_ID}"),
    ("scanning", f"/scan/{RUNNING_ID}"),
    ("queued", f"/scan/{QUEUED_ID}"),
    ("recent", "/recent"),
    ("privacy", "/privacy"),
]
# Pages whose paragraphs must stay within a 75-character measure at 1920 px.
MEASURED = {"home", "checks", "report", "privacy"}
SHOT_WIDTHS = [390, 1024, 1440, 1920]

# Counted in the browser: animations still running (reduced motion should leave none).
COUNT_ANIMATIONS = "() => document.getAnimations().filter(a => a.playState === 'running').length"

# For every paragraph with more than 75 characters of text: how wide it is in CSS "ch" of
# its own font (measured with a 100ch-wide probe inside it, so it matches what max-w-[72ch]
# means). Returns the ones wider than 75ch.
WIDE_PARAGRAPHS = """() => {
  const wide = [];
  for (const p of document.querySelectorAll('main p')) {
    const text = (p.textContent || '').trim();
    if (text.length <= 75 || p.offsetParent === null) continue;
    const probe = document.createElement('span');
    probe.style.cssText = 'position:absolute;visibility:hidden;display:block;width:100ch';
    p.appendChild(probe);
    const ch = probe.getBoundingClientRect().width / 100;
    probe.remove();
    const style = getComputedStyle(p);
    const width = p.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    if (ch > 0 && width / ch > 75.5) wide.push(Math.round(width / ch) + 'ch: ' + text.slice(0, 50));
  }
  return wide;
}"""


@dataclass
class Results:
    """Every assertion's outcome, printed at the end."""

    rows: list[tuple[bool | None, str, str]] = field(default_factory=list)

    def add(self, ok: bool | None, name: str, detail: str = "") -> None:
        self.rows.append((ok, name, detail))

    @property
    def failed(self) -> int:
        return sum(1 for ok, _, _ in self.rows if ok is False)


def open_page(browser: Browser, url: str, width: int, height: int, **context_options: Any) -> Page:
    """A fresh page of the given size with the API answers in place, loaded and settled."""
    context = browser.new_context(viewport={"width": width, "height": height}, **context_options)
    page = context.new_page()
    page.route("**/api/scans/**", answer_api)
    # Wait until the network is quiet (client components have fetched), the page's heading
    # is drawn, and every one-off animation has finished (looping ones are left alone).
    page.goto(url, wait_until="networkidle")
    page.wait_for_selector("main h1")
    page.evaluate(SETTLE_ANIMATIONS)
    return page


def exists(browser: Browser, url: str) -> bool:
    page = open_page(browser, url, 1440, 900)
    response = page.request.get(url)
    page.context.close()
    return response.status != 404


def check_page(browser: Browser, base: str, name: str, path: str, results: Results) -> None:
    """Run every assertion that applies to one page."""
    url = base + path

    # Reduced motion: nothing may be animating once the page has settled.
    page = open_page(browser, url, 1440, 900, reduced_motion="reduce")
    running = page.evaluate(COUNT_ANIMATIONS)
    results.add(running == 0, f"{name}: no animations with reduced motion", f"{running} running")
    page.context.close()

    # A 390 px phone: nothing wider than the screen.
    page = open_page(browser, url, 390, 844)
    scroll_width = page.evaluate("() => document.documentElement.scrollWidth")
    results.add(
        scroll_width <= 390, f"{name}: no sideways scroll at 390px", f"scrollWidth {scroll_width}"
    )
    page.context.close()

    # A 1920 px screen: the main container is at least 1440 px wide, and no paragraph is
    # wider than 75 characters.
    page = open_page(browser, url, 1920, 1080)
    main_width = page.evaluate(
        """() => { const m = document.querySelector('main'); const s = getComputedStyle(m);
          return m.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight); }"""
    )
    results.add(
        main_width >= 1440, f"{name}: main container >= 1440px at 1920", f"{main_width:.0f}px"
    )
    if name in MEASURED:
        wide = page.evaluate(WIDE_PARAGRAPHS)
        results.add(not wide, f"{name}: paragraphs <= 75ch at 1920", "; ".join(wide[:3]))
    page.context.close()


def check_home_fold(browser: Browser, base: str, results: Results) -> None:
    """At 1440 x 900 the headline and the "check website" button sit above the fold."""
    page = open_page(browser, base + "/", 1440, 900)
    h1 = page.locator("h1").first.bounding_box()
    button = page.locator("main form button[type=submit]").first.bounding_box()
    page.context.close()
    for label, box in (("H1", h1), ("button", button)):
        bottom = box["y"] + box["height"] if box else None
        results.add(
            bottom is not None and bottom < 900,
            f"home: {label} bottom < 900 at 1440x900",
            f"bottom {bottom}",
        )


def check_rail_in_view(browser: Browser, base: str, results: Results) -> None:
    """At 1440 x 900, scrolled half-way down the report, the section index is fully in view."""
    page = open_page(browser, base + f"/scan/{REPORT_ID}", 1440, 900)
    page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight / 2)")
    page.wait_for_timeout(300)
    box = page.locator("[data-report-rail]").first.bounding_box()
    page.context.close()
    in_view = box is not None and box["y"] >= 0 and box["y"] + box["height"] <= 900
    detail = f"top {box['y']:.0f}, bottom {box['y'] + box['height']:.0f}" if box else "not shown"
    results.add(in_view, "report: section index in view while scrolling at 1440x900", detail)


def check_print_rail(browser: Browser, base: str, results: Results) -> None:
    """Printed, the report is one column: the side rail is hidden."""
    page = open_page(browser, base + f"/scan/{REPORT_ID}", 1440, 900)
    page.emulate_media(media="print")
    rail = page.locator("[data-report-rail]")
    if rail.count() == 0:
        results.add(False, "report: rail hidden in print", "no [data-report-rail] element")
    else:
        hidden = rail.first.evaluate("el => getComputedStyle(el).display === 'none'")
        results.add(
            hidden, "report: rail hidden in print", "display none" if hidden else "still shown"
        )
    # And the report itself is one column on paper, not a grid.
    grid = page.locator("[data-report-grid]")
    display = grid.first.evaluate("el => getComputedStyle(el).display") if grid.count() else None
    results.add(display == "block", "report: one column in print", f"display {display}")
    page.context.close()


def take_shots(browser: Browser, base: str, shots: Path, names: set[str]) -> None:
    """Full-page screenshots of each page at each width, light and dark."""
    shots.mkdir(parents=True, exist_ok=True)
    for name, path in PAGES:
        if name not in names:
            continue
        for scheme in ("light", "dark"):
            for width in SHOT_WIDTHS:
                page = open_page(browser, base + path, width, 900, color_scheme=scheme)
                page.screenshot(path=str(shots / f"{name}-{width}-{scheme}.png"), full_page=True)
                page.context.close()
    # The report as a PDF, the way "Download PDF" prints it (Chromium's print to PDF).
    if "report" in names:
        page = open_page(browser, base + f"/scan/{REPORT_ID}", 1440, 900)
        page.pdf(path=str(shots / "report.pdf"), format="A4", print_background=True)
        page.context.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("url", nargs="?", default="http://localhost:3000", help="web app address")
    parser.add_argument("--shots", type=Path, help="also save screenshots to this folder")
    parser.add_argument("--only", help="comma-separated page names to check (default: all)")
    args = parser.parse_args()
    base = args.url.rstrip("/")
    wanted = set(args.only.split(",")) if args.only else {name for name, _ in PAGES}

    results = Results()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        present = set()
        for name, path in PAGES:
            if name not in wanted:
                continue
            if not exists(browser, base + path):
                # Only /checks may be missing (it arrives later in round 2); any other 404 fails.
                if name == "checks":
                    results.add(None, f"{name}: skipped", f"{path} not built yet")
                else:
                    results.add(False, f"{name}: page exists", f"{path} returned 404")
                continue
            present.add(name)
            check_page(browser, base, name, path, results)
        if "home" in present:
            check_home_fold(browser, base, results)
        if "report" in present:
            check_rail_in_view(browser, base, results)
            check_print_rail(browser, base, results)
        if args.shots:
            take_shots(browser, base, args.shots, present)
        browser.close()

    for ok, name, detail in results.rows:
        mark = "SKIP" if ok is None else "PASS" if ok else "FAIL"
        print(f"{mark}  {name}" + (f"  ({detail})" if detail else ""))
    print(f"\n{results.failed} failed, {sum(1 for ok, _, _ in results.rows if ok)} passed.")
    return 1 if results.failed else 0


if __name__ == "__main__":
    sys.exit(main())
