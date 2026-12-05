/**
 * PageTicker: the last five pages Adrian read on a running scan, newest at the top.
 *
 * Big picture: watching "/privacy", "/contact", "/checkout" go by shows that Adrian is
 * really reading the site, page by page. The list always has five rows, so the page
 * never jumps as pages arrive (no layout shift): empty rows hold a faint placeholder
 * until filled. A page that has just arrived slides in and draws its tick once. The list
 * is deliberately not a live region: reading out every page would drown a screen-reader
 * user; the scan page announces stage changes instead.
 */

const ROWS = 5;

/** A small tick in the pass colour, drawn once when its row arrives. */
function ReadTick() {
  return (
    <svg viewBox="0 0 16 16" aria-hidden="true" className="size-3.5 shrink-0">
      <path
        d="M3 8.5 6.5 12 13 4.5"
        pathLength={1}
        fill="none"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="ticker-tick stroke-pass"
      />
    </svg>
  );
}

export function PageTicker({ pages }: { pages: string[] }) {
  const rows = Array.from({ length: ROWS }, (_, index) => pages[index] ?? null);
  return (
    <ol aria-label="Pages just read, newest first" className="divide-y divide-line border-y border-line">
      {rows.map((path, index) =>
        path === null ? (
          <li key={`empty-${index}`} aria-hidden="true" className="flex h-10 items-center">
            <span className="h-1.5 w-24 rounded-full bg-bg-alt" />
          </li>
        ) : (
          // Keyed by the page (and which copy, if two pages share a path), not by row, so
          // when the list moves down only the newly arrived page mounts and animates.
          <li key={`${path}#${pages.slice(0, index).filter((p) => p === path).length}`} className="ticker-row flex h-10 items-center justify-between gap-4">
            <span translate="no" className="min-w-0 truncate font-mono text-body-sm">
              {path}
            </span>
            <span className="flex items-center gap-1.5 text-label font-normal text-text-2">
              <ReadTick />
              Read
            </span>
          </li>
        ),
      )}
    </ol>
  );
}
