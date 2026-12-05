/**
 * Scan stages: where a running scan is, worked out from its status and page counts.
 *
 * Big picture: the API reports a scan's status (queued, running, done, failed) and two
 * counts: pages found and pages read. The scan page turns those into the stage people see
 * ("Finding pages → Reading pages 7 of 18 → Checking → Scoring") without the API having to
 * track stages (round-2 plan §1 row 2a): nothing found yet means we're still finding
 * pages; fewer read than found means we're reading; all read means the checks are running.
 * A scan cut short by the time limit also shows "Checking" once reading stops. "Scoring"
 * is the last step and is over in a moment, so a poll rarely sees it; the report follows.
 */
import type { ScanOut } from "./api";

export type ScanStage = "queued" | "finding" | "reading" | "checking";

/** The stage a scan is in, from its latest status answer. */
export function scanStage(scan: Pick<ScanOut, "status" | "pages_found" | "pages_scanned">): ScanStage {
  if (scan.status === "queued") return "queued";
  if (scan.pages_found === 0) return "finding";
  if (scan.pages_scanned < scan.pages_found) return "reading";
  return "checking";
}

/** The steps in the stage line, in order. */
export const STAGE_STEPS = ["Finding pages", "Reading pages", "Checking", "Scoring"] as const;

/** Which step of STAGE_STEPS is happening now (-1 while waiting in the queue). */
export function stageIndex(stage: ScanStage): number {
  return { queued: -1, finding: 0, reading: 1, checking: 2 }[stage];
}

/** What screen readers hear when the stage changes (said once per change, not per page). */
export function stageAnnouncement(stage: ScanStage): string {
  return {
    queued: "Waiting for another scan to finish.",
    finding: "Finding the site's pages.",
    reading: "Reading the pages.",
    checking: "Checking what we read.",
  }[stage];
}

/** The last pages read, newest first, at most `rows`; null when the API doesn't send them. */
export function tickerPages(scan: Partial<Pick<ScanOut, "recent_pages">>, rows = 5): string[] | null {
  if (!Array.isArray(scan.recent_pages)) return null;
  return scan.recent_pages.slice(0, rows);
}
