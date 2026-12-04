/**
 * Scan page: live progress while Adrian scans, then the report.
 *
 * Big picture: the home page sends people here right after starting a scan. We ask the
 * API for the scan's status every 2 seconds (pages checked of pages found) until it is
 * done or failed. When done, we load the full report once and stop polling.
 */
"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useEffect, useRef, useState } from "react";
import { ProgressBar } from "@/components/ProgressBar";
import { ReportView } from "@/components/ReportView";
import { createMonitor, createScan, getReport, getScan, type ReportOut, type ScanOut } from "@/lib/api";
import { recordScan } from "@/lib/recent";
import { siteName } from "@/lib/report";

const POLL_MS = 2000;
// A scan keeps running on the server even if one status check fails (a Wi-Fi blip), so we
// only give up after this many failures in a row, or at once if the scan doesn't exist.
const MAX_FAILED_POLLS = 3;

type View =
  | { kind: "loading" }
  | { kind: "scanning"; scan: ScanOut }
  | { kind: "report"; report: ReportOut }
  | { kind: "failed"; message: string };

export default function ScanPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const [view, setView] = useState<View>({ kind: "loading" });

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let failedPolls = 0;
    let remembered = false;

    async function poll() {
      const result = await getScan(id);
      if (!active) return;
      if (!result.ok) {
        failedPolls += 1;
        if (result.status === 404 || failedPolls >= MAX_FAILED_POLLS) {
          setView({ kind: "failed", message: result.message });
        } else {
          timer = setTimeout(poll, POLL_MS);
        }
        return;
      }
      failedPolls = 0;
      const scan = result.data;
      // Remember the scan in this browser's Recent scans: on the first answer (this also
      // covers a shared link opened here) and again when it ends, with its score.
      if (!remembered || scan.status === "done" || scan.status === "failed") {
        recordScan(scan);
        remembered = true;
      }
      if (scan.status === "failed") {
        setView({ kind: "failed", message: scan.error ?? "This scan couldn't be finished." });
      } else if (scan.status === "done") {
        const report = await getReport(id);
        if (!active) return;
        setView(report.ok ? { kind: "report", report: report.data } : { kind: "failed", message: report.message });
      } else {
        setView({ kind: "scanning", scan });
        timer = setTimeout(poll, POLL_MS);
      }
    }

    poll();
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [id]);

  // From a report, an owner can start watching the site (M6 monitoring). The ref stops a
  // double click from creating two monitors; a failure is shown next to the button.
  const watchingRef = useRef(false);
  const [watching, setWatching] = useState(false);
  const [watchError, setWatchError] = useState<string | null>(null);
  async function watch(siteId: string) {
    if (watchingRef.current) return;
    watchingRef.current = true;
    setWatching(true);
    setWatchError(null);
    const result = await createMonitor(siteId);
    if (result.ok) return router.push(`/monitors/${result.data.id}`);
    watchingRef.current = false;
    setWatching(false);
    setWatchError(result.message);
  }

  // When a site couldn't be read, the report offers "Scan again". The API hands back the
  // same scan if it finished in the last few minutes, so then we say when to try instead
  // of reloading the same page.
  const [scanningAgain, setScanningAgain] = useState(false);
  const [scanAgainMessage, setScanAgainMessage] = useState<string | null>(null);
  async function scanAgain(origin: string) {
    setScanningAgain(true);
    setScanAgainMessage(null);
    const result = await createScan(origin);
    setScanningAgain(false);
    if (!result.ok) return setScanAgainMessage(result.message);
    if (result.data.id === id) {
      return setScanAgainMessage(
        "We checked this site a few minutes ago. Try again in about 15 minutes for a fresh scan.",
      );
    }
    router.push(`/scan/${result.data.id}`);
  }

  if (view.kind === "report") {
    const { site_id: siteId, origin } = view.report.scan;
    return (
      <ReportView
        report={view.report}
        onWatch={() => watch(siteId)}
        watching={watching}
        watchError={watchError}
        onScanAgain={() => scanAgain(origin)}
        scanningAgain={scanningAgain}
        scanAgainMessage={scanAgainMessage}
      />
    );
  }
  if (view.kind === "failed") {
    return (
      <section className="mx-auto max-w-content space-y-4" aria-live="polite">
        <h1 className="text-title-1">We couldn&rsquo;t finish this scan</h1>
        <p>{view.message}</p>
        <Link href="/">Start a new scan</Link>
      </section>
    );
  }

  const scan = view.kind === "scanning" ? view.scan : null;
  const site = scan ? siteName(scan.origin) : "the website";
  const progress =
    scan && scan.pages_found > 0
      ? `Checked ${scan.pages_scanned} of ${scan.pages_found} pages.`
      : "Finding the site's pages.";
  return (
    <section className="mx-auto max-w-content space-y-6" aria-live="polite">
      <div className="space-y-2">
        <h1 className="text-title-1 break-words">Scanning {site}</h1>
        <p className="text-text-2">
          {scan?.status === "queued" ? "Waiting for a free scanner." : progress} This usually
          takes two to three minutes. You can leave this page open.
        </p>
      </div>
      <ProgressBar
        done={scan?.pages_scanned ?? 0}
        total={scan?.pages_found ?? 0}
        label={`Scan progress for ${site}`}
      />
    </section>
  );
}
