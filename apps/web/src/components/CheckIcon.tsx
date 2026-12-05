/**
 * CheckIcon: one small line drawing per check, used on /checks and the home page's grid.
 *
 * Big picture: thirteen check titles in a row read like a wall of text. A quiet icon for
 * each gives the eye a landmark: a page for the privacy notice, a ticked box for consent
 * boxes, a crosshair for trackers, a lock for secure sending, and so on. They are drawn
 * here as inline SVG on a 20-unit grid with a 1.5 stroke and rounded ends, in the
 * surrounding text colour (currentColor), so they follow light and dark mode and need no
 * download. They are decoration: the title next to them says the same thing, so screen
 * readers skip them. A check without a drawing (a new one) gets a plain circle.
 */
import type { ReactNode } from "react";

const DRAWINGS: Record<string, ReactNode> = {
  // C01 Privacy notice is published: a page with a folded corner and two lines.
  C01: (
    <>
      <path d="M11.25 2.75H6A1.25 1.25 0 0 0 4.75 4v12A1.25 1.25 0 0 0 6 17.25h8A1.25 1.25 0 0 0 15.25 16V6.75z" />
      <path d="M11.25 2.75v4h4M7.75 10.5h4.5M7.75 13.5h3" />
    </>
  ),
  // C02 Notice covers the key points: a short checklist.
  C02: <path d="m3.5 5.5 1.25 1.25L7 4.5M9.75 5.75h6.75M3.5 10.5l1.25 1.25L7 9.5m2.75 1.25h6.75M3.5 15.5l1.25 1.25L7 14.5m2.75 1.25h6.75" />,
  // C03 Notice shown where data is collected: a form field, with the notice line below.
  C03: (
    <>
      <rect x="2.75" y="4.75" width="14.5" height="6" rx="1.75" />
      <path d="M5.75 6.75v2M2.75 14.75h6.5M2.75 17.25h3.75" />
    </>
  ),
  // C04 Consent boxes are not pre-ticked: a checkbox.
  C04: (
    <>
      <rect x="3.25" y="3.25" width="13.5" height="13.5" rx="3" />
      <path d="m6.75 10.25 2.25 2.25 4.25-4.75" />
    </>
  ),
  // C05 No trackers before consent: a crosshair.
  C05: (
    <>
      <circle cx="10" cy="10" r="5.75" />
      <circle cx="10" cy="10" r="0.75" fill="currentColor" />
      <path d="M10 1.75v3M10 15.25v3M1.75 10h3M15.25 10h3" />
    </>
  ),
  // C06 Saying no is as easy as saying yes: two buttons of the same size.
  C06: (
    <>
      <rect x="1.75" y="6.75" width="7.5" height="6.5" rx="3.25" />
      <rect x="10.75" y="6.75" width="7.5" height="6.5" rx="3.25" />
    </>
  ),
  // C07 A way to withdraw consent: an arrow turning back.
  C07: <path d="M7 4.75 3.75 8 7 11.25M4 8h7.25a4.25 4.25 0 0 1 0 8.5H9" />,
  // C08 Contact for privacy questions: an envelope.
  C08: (
    <>
      <rect x="2.75" y="4.75" width="14.5" height="10.5" rx="1.75" />
      <path d="m3.5 5.75 6.5 5 6.5-5" />
    </>
  ),
  // C09 Children's data handled carefully: a grown-up and a child.
  C09: (
    <>
      <circle cx="7" cy="5.5" r="2.25" />
      <path d="M3 16.75v-1.5a4 4 0 0 1 8 0v1.5" />
      <circle cx="14.25" cy="9.5" r="1.75" />
      <path d="M11.75 16.75V16a2.5 2.5 0 0 1 5 0v.75" />
    </>
  ),
  // C10 Only asks for data it needs: a funnel.
  C10: <path d="M3 4h14l-5.25 6.25v5.25l-3.5 1.75v-7z" />,
  // C11 Data is sent securely: a padlock.
  C11: (
    <>
      <rect x="4.25" y="8.75" width="11.5" height="8.5" rx="1.75" />
      <path d="M6.75 8.75V6.5a3.25 3.25 0 0 1 6.5 0v2.25M10 12v2" />
    </>
  ),
  // C12 Notice explains tracking: an eye.
  C12: (
    <>
      <path d="M1.75 10S4.75 4.75 10 4.75 18.25 10 18.25 10 15.25 15.25 10 15.25 1.75 10 1.75 10" />
      <circle cx="10" cy="10" r="2.5" />
    </>
  ),
  // C13 Notice offered in Indian languages: a globe.
  C13: (
    <>
      <circle cx="10" cy="10" r="7.25" />
      <path d="M2.75 10h14.5M10 2.75c2 2 2.75 4.5 2.75 7.25S12 15.25 10 17.25C8 15.25 7.25 12.75 7.25 10S8 4.75 10 2.75" />
    </>
  ),
};

export function CheckIcon({ id, className = "size-5" }: { id: string; className?: string }) {
  return (
    <svg
      viewBox="0 0 20 20"
      aria-hidden="true"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
    >
      {DRAWINGS[id] ?? <circle cx="10" cy="10" r="6" />}
    </svg>
  );
}
