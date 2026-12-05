/**
 * Typed helpers for calling the Adrian API.
 *
 * Big picture: pages never call fetch() directly — they call a helper here, which
 * knows the API's address and turns the raw HTTP response into a small, typed
 * result the page can switch on. Response shapes come only from api-types.ts,
 * which is generated from the API's OpenAPI schema (`make types`).
 */
import type { components } from "./api-types";

type HealthOut = components["schemas"]["HealthOut"];

// Where the API lives. Set in .env.local; the fallback matches `make dev`.
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// Give up on a request after this long, so a hung API shows as "unreachable"
// instead of an endless loading state.
const REQUEST_TIMEOUT_MS = 5000;

/**
 * The three things the home page can say about the API:
 * - healthy:     API answered and its database is fine (HTTP 200)
 * - db-down:     API answered but cannot reach its database (HTTP 503)
 * - unreachable: no usable answer at all (network error, timeout, unexpected reply)
 */
export type HealthResult =
  | { kind: "healthy"; health: HealthOut }
  | { kind: "db-down"; health: HealthOut }
  | { kind: "unreachable"; reason: string };

/**
 * Check that a parsed JSON body really has the HealthOut shape before we trust it.
 * Cheap insurance against an unexpected proxy page or a changed API.
 */
function isHealthOut(body: unknown): body is HealthOut {
  if (typeof body !== "object" || body === null) return false;
  const { status, db } = body as Record<string, unknown>;
  return (
    (status === "ok" || status === "degraded") &&
    (db === "ok" || db === "unreachable")
  );
}

/** Ask the API whether it (and its database) are up. Never throws. */
export async function getHealth(): Promise<HealthResult> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
  } catch (error) {
    // Nothing answered: the API is down, the address is wrong, or CORS blocked us.
    console.error("Health check failed: no response from API", error);
    return { kind: "unreachable", reason: "No response from the API." };
  }

  // 200 and 503 both carry a valid HealthOut body; anything else is unexpected.
  if (response.status !== 200 && response.status !== 503) {
    console.error(`Health check: unexpected HTTP ${response.status}`);
    return { kind: "unreachable", reason: `Unexpected HTTP ${response.status}.` };
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch (error) {
    console.error("Health check: response was not JSON", error);
    return { kind: "unreachable", reason: "The API sent an unreadable reply." };
  }
  if (!isHealthOut(body)) {
    console.error("Health check: response had an unexpected shape", body);
    return { kind: "unreachable", reason: "The API sent an unexpected reply." };
  }

  return body.db === "ok"
    ? { kind: "healthy", health: body }
    : { kind: "db-down", health: body };
}

// --- Scans, reports and the list of checks (M5) ----------------------------------------

/**
 * A scan's status. `recent_pages` (the paths of the last 5 pages read, newest first, only
 * while the scan runs) is being added to the API (round-2 plan §1 row 2a). Until
 * `make types` picks it up it is added here as optional, so the scan page works with an
 * API that has it and one that doesn't. Once the generated type has it, this adds nothing.
 */
export type ScanOut = components["schemas"]["ScanOut"] & { recent_pages?: string[] };
export type ReportOut = components["schemas"]["ReportOut"];
export type FindingOut = components["schemas"]["FindingOut"];
export type PageOut = components["schemas"]["PageOut"];
export type DeductionOut = components["schemas"]["DeductionOut"];
export type CheckMetaOut = components["schemas"]["CheckMetaOut"];

/**
 * Every call below answers with either the data or a plain-language problem the page can
 * show as is. The API's own `detail` message is used when it sends one (it is written for
 * people, e.g. "This web address is too long."); otherwise we say what went wrong.
 */
export type ApiResult<T> =
  | { ok: true; data: T; status: number }
  // status is 0 when nothing answered (network error or timeout): worth retrying.
  | { ok: false; message: string; status: number };

const NO_ANSWER = "Adrian's server didn't answer. Check your connection and try again.";

async function call<T>(path: string, init?: RequestInit, timeoutMs = 15000): Promise<ApiResult<T>> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
      ...init,
    });
  } catch (error) {
    console.error(`API ${path}: no response`, error);
    return { ok: false, message: NO_ANSWER, status: 0 };
  }
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    // An empty or non-JSON body; handled below.
  }
  if (!response.ok) {
    const detail = (body as { detail?: unknown } | null)?.detail;
    // FastAPI validation errors are a list; only a plain string is shown to people.
    const message =
      typeof detail === "string" ? detail : `Something went wrong (error ${response.status}).`;
    return { ok: false, message, status: response.status };
  }
  return { ok: true, data: body as T, status: response.status };
}

/** Start a scan of `url` (or get back a recent one of the same site). */
export function createScan(url: string): Promise<ApiResult<ScanOut>> {
  // Finding the site's real address follows its redirects, so allow a little longer.
  return call<ScanOut>(
    "/api/scans",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    },
    20000,
  );
}

/** Status and progress of one scan. */
export function getScan(scanId: string): Promise<ApiResult<ScanOut>> {
  return call<ScanOut>(`/api/scans/${encodeURIComponent(scanId)}`);
}

/** The full report of a finished scan (the API answers 409 until it is done). */
export function getReport(scanId: string): Promise<ApiResult<ReportOut>> {
  return call<ReportOut>(`/api/scans/${encodeURIComponent(scanId)}/report`);
}

/** Every check Adrian runs, for the home page. */
export function listChecks(): Promise<ApiResult<CheckMetaOut[]>> {
  return call<CheckMetaOut[]>("/api/checks");
}

/**
 * Every check, for pages rendered on the server (/checks, the home page). Next.js keeps
 * the answer for an hour, so the API is asked at most once an hour, not on every visit.
 * While the site is built the API isn't running: this fails fast (5 s) and the page uses
 * its built-in list until the next refresh (round-2 plan §7).
 */
export function listChecksCached(): Promise<ApiResult<CheckMetaOut[]>> {
  return call<CheckMetaOut[]>("/api/checks", { cache: undefined, next: { revalidate: 3600 } }, 5000);
}

/** A screenshot or other media link from the API, as a full URL. */
export function mediaUrl(path: string): string {
  return `${API_URL}${path}`;
}

// --- Monitoring (M6) -------------------------------------------------------------------

export type MonitorOut = components["schemas"]["MonitorOut"];
export type DiffOut = components["schemas"]["DiffOut"];

/** Start watching a site (from its report). Re-scans begin once the owner verifies. */
export function createMonitor(siteId: string): Promise<ApiResult<MonitorOut>> {
  return call<MonitorOut>(`/api/sites/${encodeURIComponent(siteId)}/monitors`, { method: "POST" });
}

/** A monitor: verification state, the steps to verify, recent scans. */
export function getMonitor(monitorId: string): Promise<ApiResult<MonitorOut>> {
  return call<MonitorOut>(`/api/monitors/${encodeURIComponent(monitorId)}`);
}

/** Look for the verification tag or DNS record now (can take a few seconds). */
export function verifyMonitor(monitorId: string): Promise<ApiResult<MonitorOut>> {
  return call<MonitorOut>(
    `/api/monitors/${encodeURIComponent(monitorId)}/verify`,
    { method: "POST" },
    30000,
  );
}

/**
 * Start a fresh scan of a verified monitor's site, skipping the "finished a few minutes ago"
 * reuse of createScan so an owner who just fixed something sees new evidence. If a scan of
 * the site is already queued or running, the API hands that one back instead.
 */
export function scanMonitorNow(monitorId: string): Promise<ApiResult<ScanOut>> {
  return call<ScanOut>(`/api/monitors/${encodeURIComponent(monitorId)}/scan`, { method: "POST" });
}

/** What changed between the site's last two finished scans (409 until there are two). */
export function getDiff(monitorId: string): Promise<ApiResult<DiffOut>> {
  return call<DiffOut>(`/api/monitors/${encodeURIComponent(monitorId)}/diff`);
}
