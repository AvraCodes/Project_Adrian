/**
 * Recent scans, kept in this browser (plan §6).
 *
 * Big picture: there are no accounts, so without this a person who scans a site, closes
 * the tab and comes back can't find their report again. Every scan this browser starts or
 * opens is remembered here (its id, site, when it started, its score and state), newest
 * first, one entry per site, at most 20. The home page shows the latest few under the
 * address field, and /recent lists them all.
 *
 * Nothing is sent to our server. Entries older than 90 days are dropped when read, because
 * the API deletes scan results after 90 days anyway. Damaged saved data is ignored, never
 * fatal.
 */
import type { ScanOut } from "./api";

export const RECENT_KEY = "adrian.recent";
const MAX_ENTRIES = 20;
const MAX_AGE_MS = 90 * 24 * 60 * 60 * 1000;

export type RecentStatus = "running" | "done" | "failed";

export type RecentScan = {
  scanId: string;
  origin: string;
  startedAt: string;
  score: number | null;
  status: RecentStatus;
  // How many pages the score rests on (shown with it). Entries saved before this was added
  // don't have it, so it is optional.
  pagesScanned?: number;
  pagesFound?: number;
};

function isRecentScan(item: unknown): item is RecentScan {
  if (typeof item !== "object" || item === null) return false;
  const entry = item as Record<string, unknown>;
  return (
    typeof entry.scanId === "string" &&
    typeof entry.origin === "string" &&
    typeof entry.startedAt === "string" &&
    !Number.isNaN(Date.parse(entry.startedAt)) &&
    (entry.score === null || typeof entry.score === "number") &&
    (entry.pagesScanned === undefined || typeof entry.pagesScanned === "number") &&
    (entry.pagesFound === undefined || typeof entry.pagesFound === "number") &&
    (entry.status === "running" || entry.status === "done" || entry.status === "failed")
  );
}

function save(entries: RecentScan[]): void {
  window.localStorage.setItem(RECENT_KEY, JSON.stringify(entries.slice(0, MAX_ENTRIES)));
}

/** The remembered scans, newest first, without damaged or expired entries. */
export function recentScans(now: number = Date.now()): RecentScan[] {
  try {
    const saved: unknown = JSON.parse(window.localStorage.getItem(RECENT_KEY) ?? "[]");
    if (!Array.isArray(saved)) return [];
    return saved.filter(isRecentScan).filter((s) => now - Date.parse(s.startedAt) < MAX_AGE_MS);
  } catch {
    return [];
  }
}

/**
 * Remember a scan at the top of the list. A site appears once: a newer scan of the same
 * site replaces the older entry, but opening an older scan never hides a newer one.
 */
export function rememberScan(entry: RecentScan): void {
  const entries = recentScans();
  const existing = entries.find((s) => s.origin === entry.origin);
  if (existing && existing.scanId !== entry.scanId && Date.parse(existing.startedAt) > Date.parse(entry.startedAt)) {
    return;
  }
  save([entry, ...entries.filter((s) => s.origin !== entry.origin)]);
}

/** Change a remembered scan's score or state, keeping its place in the list. */
export function updateScan(
  scanId: string,
  changes: Partial<Pick<RecentScan, "score" | "status" | "pagesScanned" | "pagesFound">>,
): void {
  save(recentScans().map((s) => (s.scanId === scanId ? { ...s, ...changes } : s)));
}

/** Forget one scan in this browser. Its report link still works until it expires. */
export function forgetScan(scanId: string): void {
  save(recentScans().filter((s) => s.scanId !== scanId));
}

/** Forget every scan in this browser. */
export function clearRecent(): void {
  window.localStorage.removeItem(RECENT_KEY);
}

/**
 * Remember a scan from an API answer. Only the scan page calls this (M9 plan §11 F): it sees
 * every scan, whether started here, from "Scan now" or from a shared link.
 */
export function recordScan(scan: ScanOut): void {
  const status: RecentStatus =
    scan.status === "done" ? "done" : scan.status === "failed" ? "failed" : "running";
  rememberScan({
    scanId: scan.id,
    origin: scan.origin,
    startedAt: scan.created_at,
    score: scan.score,
    status,
    pagesScanned: scan.pages_scanned,
    pagesFound: scan.pages_found,
  });
}

/**
 * What "Check again" says when the API hands back a scan that just finished (it reuses a
 * recent result instead of scanning again). We say how long ago the site was checked; the
 * reuse window is a server setting, so we don't promise how long to wait.
 */
export function recentScanMessage(finishedAt: string | null, now = Date.now()): string {
  const finished = finishedAt ? Date.parse(finishedAt) : Number.NaN;
  const minutes = Number.isNaN(finished) ? null : Math.max(0, Math.round((now - finished) / 60000));
  const when =
    minutes === null || minutes > 59
      ? "recently"
      : minutes < 1
        ? "less than a minute ago"
        : `${minutes} minute${minutes === 1 ? "" : "s"} ago`;
  return `We checked this site ${when}, so this report is still current. Try again a little later for a fresh scan.`;
}
