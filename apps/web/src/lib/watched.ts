/**
 * The watched-sites list, kept in this browser (ADR-0023).
 *
 * Big picture: there are no accounts yet, so an agency watching 25 client sites would
 * otherwise need 25 bookmarks. Every monitor page the browser opens is remembered here
 * (its id and site), and the "Watched sites" page lists them. Nothing is sent to our
 * server; clearing the browser's site data forgets the list.
 */

export const WATCHED_KEY = "adrian.watched";

export type WatchedSite = { monitorId: string; origin: string };

/** The remembered monitors, oldest first. A damaged entry is ignored, not fatal. */
export function watchedSites(): WatchedSite[] {
  try {
    const saved: unknown = JSON.parse(window.localStorage.getItem(WATCHED_KEY) ?? "[]");
    if (!Array.isArray(saved)) return [];
    return saved.filter(
      (item): item is WatchedSite =>
        typeof item?.monitorId === "string" && typeof item?.origin === "string",
    );
  } catch {
    return [];
  }
}

/** Remember a monitor (once; visiting it again doesn't add a duplicate). */
export function rememberWatched(site: WatchedSite): void {
  const sites = watchedSites();
  if (sites.some((s) => s.monitorId === site.monitorId)) return;
  window.localStorage.setItem(WATCHED_KEY, JSON.stringify([...sites, site]));
}

/** Forget a monitor in this browser. Re-scans continue; the monitor's own link still works. */
export function forgetWatched(monitorId: string): void {
  const sites = watchedSites().filter((s) => s.monitorId !== monitorId);
  window.localStorage.setItem(WATCHED_KEY, JSON.stringify(sites));
}
