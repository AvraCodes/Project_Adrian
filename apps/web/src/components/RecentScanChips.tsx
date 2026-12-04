/**
 * RecentScanChips: the last few sites this browser scanned, under the home page's field.
 *
 * Big picture: the place you start a scan is the place you find it again (plan §6; Avra
 * scanned a site, closed the tab and couldn't get back to it). Shows up to three sites as
 * small links with their score, and "See all" when there are more. Shows nothing at all
 * until this browser has scanned something.
 */
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { type RecentScan, recentScans } from "@/lib/recent";
import { siteName } from "@/lib/report";

const SHOWN = 3;

/** What a chip or row says after the site: the score, or the scan's state. */
export function recentResult(entry: RecentScan): string {
  if (entry.status === "running") return "Checking";
  if (entry.status === "failed") return "Couldn't finish";
  return entry.score === null ? "No score" : String(entry.score);
}

export function RecentScanChips() {
  // null until the browser's list has been read (after the first render).
  const [entries, setEntries] = useState<RecentScan[] | null>(null);
  useEffect(() => {
    setEntries(recentScans());
  }, []);
  if (!entries || entries.length === 0) return null;

  return (
    <nav aria-label="Recent scans" className="flex flex-wrap items-center gap-2 text-body-sm">
      <span className="mr-1 text-text-2">Recent</span>
      {entries.slice(0, SHOWN).map((entry) => (
        <Link
          key={entry.scanId}
          href={`/scan/${entry.scanId}`}
          className="inline-flex min-h-9 items-center gap-2 rounded-full border border-line bg-surface px-4 text-text no-underline hover:border-line-control hover:text-text"
        >
          {siteName(entry.origin)}
          <span className="font-semibold tabular-nums">{recentResult(entry)}</span>
        </Link>
      ))}
      {entries.length > SHOWN ? (
        <Link href="/recent" className="ml-1 inline-flex min-h-9 items-center">
          See all {entries.length}
        </Link>
      ) : null}
    </nav>
  );
}
