/**
 * Recent scans: every site this browser has scanned or opened in the last 90 days.
 *
 * Big picture: the list lives in localStorage (lib/recent.ts); this page shows it with the
 * site, when it was scanned and its score, a link to each report, "Check again" to scan a
 * site afresh, and ways to remove one entry or clear the list. The list itself is never
 * sent to our server, and the page says so; "Check again" sends only that one address.
 */
"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button, ButtonLink } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { recentResult } from "@/components/RecentScanChips";
import { Skeleton } from "@/components/Skeleton";
import { createScan } from "@/lib/api";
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

  // "Check again" starts a fresh scan of the row's site and opens it. If the site was checked
  // in the last few minutes the API hands back that scan instead, and we simply open it.
  // A refusal (e.g. the site can't be reached) is shown under that row.
  const router = useRouter();
  const [recheck, setRecheck] = useState<{ scanId: string; message: string | null } | null>(null);
  async function checkAgain(entry: RecentScan) {
    setRecheck({ scanId: entry.scanId, message: null });
    const result = await createScan(entry.origin);
    if (result.ok) return router.push(`/scan/${result.data.id}`);
    setRecheck({ scanId: entry.scanId, message: result.message });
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
              <RecentRow
                key={entry.scanId}
                entry={entry}
                onRemove={() => remove(entry.scanId)}
                onCheckAgain={() => checkAgain(entry)}
                checkingAgain={recheck?.scanId === entry.scanId && recheck.message === null}
                checkAgainMessage={recheck?.scanId === entry.scanId ? recheck.message : null}
              />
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

type RecentRowProps = {
  entry: RecentScan;
  onRemove: () => void;
  onCheckAgain: () => void;
  checkingAgain: boolean;
  checkAgainMessage: string | null;
};

function RecentRow({ entry, onRemove, onCheckAgain, checkingAgain, checkAgainMessage }: RecentRowProps) {
  const site = siteName(entry.origin);
  const scored = entry.status === "done" && entry.score !== null;
  // Every row is the same grid, so scores form one column: right-aligned, tabular figures,
  // "/ 100" always at the same edge. Phones: site | score, with the actions under the score.
  // Wider screens: site | score (fixed width) | actions.
  return (
    <li className="row-hover grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-6 gap-y-1 py-4 sm:grid-cols-[minmax(0,1fr)_11rem_auto]">
      <div className="min-w-0 space-y-1">
        <Link href={`/scan/${entry.scanId}`} className="text-title-3 break-words text-text decoration-line-control hover:text-accent">
          {site}
        </Link>
        <p className="text-body-sm text-text-2">Scanned {readableDate(entry.startedAt)}</p>
      </div>
      <div className="text-right tabular-nums">
        {scored ? (
          <>
            <p className="whitespace-nowrap">
              <span className="text-title-3">{entry.score}</span>
              <span className="text-body-sm text-text-2"> / 100</span>
            </p>
            {entry.pagesFound !== undefined && entry.pagesScanned !== undefined ? (
              <p className="text-label font-normal whitespace-nowrap text-text-2">
                based on {pagesRead(entry.pagesScanned, entry.pagesFound)}
              </p>
            ) : null}
          </>
        ) : (
          <p className="text-body-sm whitespace-nowrap text-text-2">{recentResult(entry)}</p>
        )}
      </div>
      <div className="col-start-2 flex items-center justify-self-end max-sm:-mr-4 sm:col-start-auto">
        <Button
          type="button"
          variant="quiet"
          size="sm"
          onClick={onCheckAgain}
          disabled={checkingAgain}
          aria-label={`Check ${site} again`}
        >
          {checkingAgain ? "Starting…" : "Check again"}
        </Button>
        <Button type="button" variant="quiet" size="sm" onClick={onRemove} aria-label={`Remove ${site} from this list`}>
          Remove
        </Button>
      </div>
      {checkAgainMessage ? (
        <p role="status" className="col-span-full text-body-sm text-text-2">
          {checkAgainMessage}
        </p>
      ) : null}
    </li>
  );
}
