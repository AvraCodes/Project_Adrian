/**
 * Recent scans: every site this browser has scanned or opened in the last 90 days.
 *
 * Big picture: the list lives in localStorage (lib/recent.ts); this page shows it with the
 * site, when it was scanned and its score, a link to each report, and ways to remove one
 * entry or clear the list. Nothing here is sent to our server, and the page says so.
 */
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Button, ButtonLink } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { recentResult } from "@/components/RecentScanChips";
import { Skeleton } from "@/components/Skeleton";
import { type RecentScan, clearRecent, forgetScan, recentScans } from "@/lib/recent";
import { pagesRead, readableDate, siteName } from "@/lib/report";

export default function RecentScansPage() {
  const [entries, setEntries] = useState<RecentScan[] | null>(null);
  // Clearing everything asks once more, in place, so one slip doesn't lose the list.
  const [confirmingClear, setConfirmingClear] = useState(false);

  useEffect(() => {
    setEntries(recentScans());
  }, []);

  function remove(scanId: string) {
    forgetScan(scanId);
    setEntries(recentScans());
  }

  function clearAll() {
    clearRecent();
    setEntries([]);
    setConfirmingClear(false);
  }

  return (
    <div className="mx-auto max-w-content space-y-10">
      <header className="space-y-3">
        <h1 className="text-title-1">Recent scans</h1>
        <p className="text-text-2">
          Saved in this browser only. Adrian doesn&rsquo;t keep a list of who scanned what.
        </p>
      </header>

      {entries === null ? (
        <Skeleton label="Loading your recent scans" lines={4} />
      ) : entries.length === 0 ? (
        <EmptyState action={<ButtonLink href="/">Check a site</ButtonLink>}>
          No scans in this browser yet. Check a site and it will be listed here, so you can open
          its report again later.
        </EmptyState>
      ) : (
        <>
          <ul className="divide-y divide-line border-y border-line">
            {entries.map((entry) => (
              <RecentRow key={entry.scanId} entry={entry} onRemove={() => remove(entry.scanId)} />
            ))}
          </ul>
          <div className="flex flex-wrap items-center gap-3" aria-live="polite">
            {confirmingClear ? (
              <>
                <p>Remove all {entries.length} sites from this list?</p>
                <Button type="button" variant="secondary" onClick={clearAll}>
                  Clear the list
                </Button>
                <Button type="button" variant="quiet" onClick={() => setConfirmingClear(false)}>
                  Keep it
                </Button>
              </>
            ) : (
              <Button type="button" variant="secondary" onClick={() => setConfirmingClear(true)}>
                Clear this list
              </Button>
            )}
          </div>
        </>
      )}
    </div>
  );
}

function RecentRow({ entry, onRemove }: { entry: RecentScan; onRemove: () => void }) {
  const site = siteName(entry.origin);
  return (
    <li className="row-hover flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-4">
      <div className="min-w-0 space-y-1">
        <Link href={`/scan/${entry.scanId}`} className="text-title-3 break-words text-text decoration-line-control hover:text-accent">
          {site}
        </Link>
        <p className="text-body-sm text-text-2">Scanned {readableDate(entry.startedAt)}</p>
      </div>
      <div className="flex items-center gap-4">
        <span className="tabular-nums">
          {entry.status === "done" && entry.score !== null ? (
            <>
              <span className="text-title-3">{entry.score}</span>
              <span className="text-body-sm text-text-2"> / 100</span>
              {entry.pagesFound !== undefined && entry.pagesScanned !== undefined ? (
                <span className="block text-right text-label font-normal text-text-2">
                  based on {pagesRead(entry.pagesScanned, entry.pagesFound)}
                </span>
              ) : null}
            </>
          ) : (
            <span className="text-body-sm text-text-2">{recentResult(entry)}</span>
          )}
        </span>
        <Button type="button" variant="quiet" size="sm" onClick={onRemove} aria-label={`Remove ${site} from this list`}>
          Remove
        </Button>
      </div>
    </li>
  );
}
