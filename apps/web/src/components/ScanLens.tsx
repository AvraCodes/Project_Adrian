/**
 * ScanLens: the picture on the scan page: Adrian's lens moving slowly over a page.
 *
 * Big picture: the lens from Adrian's mark (the circle in the "A") passes over the outline
 * of a web page (a heading, some text, a form with a button). Under the lens the page's
 * lines turn dark, as if being read. It moves only while a scan runs, slowly (one loop
 * every 12 seconds), rests while the scan waits in the queue, and stays still for people
 * who ask for reduced motion (globals.css). Drawn in SVG with the design tokens, so it
 * follows light and dark mode; it is decoration, so screen readers skip it.
 */
import { useId } from "react";

// The lens's resting place (over the heading); the animation moves it from here.
const LENS = { cx: 54, cy: 50, r: 17 };

/**
 * The page's contents as simple shapes in the current colour, drawn twice: faint, and in
 * the accent where the lens passes. Text is thin bars; the form's fields are outlines.
 */
function PageLines() {
  return (
    <>
      <rect x="16" y="42" width="76" height="8" rx="4" fill="currentColor" />
      <rect x="16" y="62" width="128" height="3.5" rx="1.75" fill="currentColor" />
      <rect x="16" y="71" width="118" height="3.5" rx="1.75" fill="currentColor" />
      <rect x="16" y="80" width="92" height="3.5" rx="1.75" fill="currentColor" />
      {/* A small form: two fields and a button. */}
      <rect x="16.75" y="100.75" width="126.5" height="14.5" rx="4" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <rect x="16.75" y="122.75" width="126.5" height="14.5" rx="4" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <rect x="16" y="146" width="44" height="14" rx="4" fill="currentColor" />
      <rect x="16" y="178" width="60" height="3.5" rx="1.75" fill="currentColor" />
      <rect x="84" y="178" width="40" height="3.5" rx="1.75" fill="currentColor" />
    </>
  );
}

export function ScanLens({ moving, className = "" }: { moving: boolean; className?: string }) {
  const clipId = useId();
  return (
    <svg viewBox="0 0 160 200" aria-hidden="true" className={`${moving ? "" : "lens-paused"} ${className}`}>
      <defs>
        <clipPath id={clipId}>
          <circle className="lens-move" cx={LENS.cx} cy={LENS.cy} r={LENS.r - 1.5} />
        </clipPath>
      </defs>
      {/* The page: a sheet with a browser's three dots and a rule under them. */}
      <rect x="0.75" y="0.75" width="158.5" height="198.5" rx="12" className="fill-surface stroke-line-control" strokeWidth="1.5" />
      <g className="fill-line-control">
        <circle cx="14" cy="14" r="2.5" />
        <circle cx="23" cy="14" r="2.5" />
        <circle cx="32" cy="14" r="2.5" />
      </g>
      <path d="M1 27h158" className="stroke-line" strokeWidth="1.5" />
      <g className="text-line-control opacity-60">
        <PageLines />
      </g>
      {/* What the lens is reading: a faint tint, and the page's shapes in the accent. */}
      <g clipPath={`url(#${clipId})`} className="text-accent">
        <rect width="160" height="200" className="fill-accent-tint" />
        <PageLines />
      </g>
      {/* The lens itself: a ring in the accent, the same circle as in the mark. */}
      <circle className="lens-move stroke-accent" cx={LENS.cx} cy={LENS.cy} r={LENS.r} fill="none" strokeWidth="3" />
    </svg>
  );
}
