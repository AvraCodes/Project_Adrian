/**
 * Watched sites: every monitor this browser has opened, on one page (ADR-0023).
 *
 * Big picture: the list itself lives in localStorage (lib/watched.ts). For each entry we
 * ask the API for the monitor, to show whether the site is verified and its latest score.
 * An agency can open this page to see all its clients' sites at a glance.
 */
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Button, ButtonLink } from "@/components/Button";
import { EmptyState } from "@/components/EmptyState";
import { Skeleton } from "@/components/Skeleton";
import { getMonitor, type MonitorOut } from "@/lib/api";
import { pagesRead, siteName } from "@/lib/report";
import { forgetWatched, watchedSites, type WatchedSite } from "@/lib/watched";

type Row = WatchedSite & { monitor: MonitorOut | null; problem: string | null };

export default function WatchedSitesPage() {
  const [rows, setRows] = useState<Row[] | null>(null);

  // localStorage only exists in the browser, so the list is read after the first render;
  // then every monitor is fetched at once.
  useEffect(() => {
    const sites = watchedSites();
    Promise.all(
      sites.map(async (site) => {
        const result = await getMonitor(site.monitorId);
        return result.ok
          ? { ...site, monitor: result.data, problem: null }
          : { ...site, monitor: null, problem: result.message };
      }),
    ).then(setRows);
  }, []);

  function forget(monitorId: string) {
    forgetWatched(monitorId);
    setRows((current) => current?.filter((row) => row.monitorId !== monitorId) ?? null);
  }

  return (
    <div className="mx-auto max-w-content space-y-8">
      <header className="space-y-2">
        <h1 className="text-title-1">Watched sites</h1>
        <p className="text-text-2">
          Every site you&rsquo;ve set up watching in this browser. The list is saved in this
          browser only: on another device, open each site&rsquo;s watch page link once.
        </p>
      </header>
      {rows === null ? (
        <Skeleton label="Loading your watched sites" lines={4} />
      ) : rows.length === 0 ? (
        <EmptyState action={<ButtonLink href="/">Check a site</ButtonLink>}>
          No watched sites yet. Check a site, then choose &ldquo;Watch this site&rdquo; on its
          report.
        </EmptyState>
      ) : (
        <ul className="divide-y divide-line border-y border-line">
          {rows.map((row) => (
            <li key={row.monitorId} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div className="space-y-1">
                <Link href={`/monitors/${row.monitorId}`} className="font-medium">
                  {siteName(row.origin)}
                </Link>
                <p className="text-body-sm text-text-2">{status(row)}</p>
              </div>
              <Button type="button" variant="secondary" onClick={() => forget(row.monitorId)}>
                Remove from this list
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** One plain line per site: verification state and the latest finished score. */
function status(row: Row): string {
  if (!row.monitor) return row.problem ?? "Couldn't load this watched site.";
  const latest = row.monitor.recent_scans.find((scan) => scan.status === "done");
  const score =
    latest?.score != null
      ? `Latest score ${latest.score} / 100, based on ${pagesRead(latest.pages_scanned, latest.pages_found)}`
      : "No score yet";
  if (row.monitor.verified) return `${score}. Verified, re-scanned automatically.`;
  if (row.monitor.verification_lost_at) return `${score}. Verification lost: re-scans paused.`;
  return `${score}. Not verified yet.`;
}
