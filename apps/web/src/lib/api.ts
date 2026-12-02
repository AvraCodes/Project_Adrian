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
