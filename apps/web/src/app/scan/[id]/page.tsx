/**
 * Scan page: live progress while Adrian scans, then the report.
 *
 * Big picture: the home page sends people here right after starting a scan. We ask the
 * API for the scan's status every 2 seconds (one request at a time: the next is timed
 * only after the last answer) until it is done or failed. Each answer redraws the stage
 * line, the site map and the notes on what we saw (ScanProgress). When done, we load the
 * full report once and stop polling. This page is also the one place that adds scans to Recent scans.
 */
"use client";

import { useRouter } from "next/navigation";
import { use, useEffect, useRef, useState } from "react";
import { ReportView } from "@/components/ReportView";
import { ScanFailed, ScanMissing, ScanProgress } from "@/components/ScanProgress";
import { createMonitor, createScan, getReport, getScan, type ReportOut, type ScanOut } from "@/lib/api";
import { recentScanMessage, recordScan } from "@/lib/recent";

const POLL_MS = 2000;
// A scan keeps running on the server even if one status check fails (a Wi-Fi blip), so we
// only give up after this many failures in a row, or at once if the scan doesn't exist.
const MAX_FAILED_POLLS = 3;

type View =
  | { kind: "loading" }
  | { kind: "scanning"; scan: ScanOut }
  | { kind: "report"; report: ReportOut }
  | { kind: "failed"; message: string; origin: string | null }
  // The API has no such scan: the link is incomplete, or the report expired (90 days).
  | { kind: "missing" };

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
        if (result.status === 404) {
          setView({ kind: "missing" });
          return;
        }
        if (failedPolls >= MAX_FAILED_POLLS) {
          setView({ kind: "failed", message: result.message, origin: null });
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
        setView({ kind: "failed", message: scan.error ?? "This scan couldn't be finished.", origin: scan.origin });
      } else if (scan.status === "done") {
        const report = await getReport(id);
        if (!active) return;
        setView(
          report.ok
            ? { kind: "report", report: report.data }
            : { kind: "failed", message: report.message, origin: scan.origin },
        );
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

  // The link to copy ("your report will be at this link"). Only known in the browser.
  const [pageUrl, setPageUrl] = useState("");
  useEffect(() => setPageUrl(window.location.href), []);

  // When a site couldn't be read, the report offers "Scan again". The API hands back the
  // same scan if it finished in the last few minutes, so then we say how recent it is
  // instead of reloading the same page. The API's reuse window is a server setting, so we
  // don't promise a number of minutes here.
  const [scanningAgain, setScanningAgain] = useState(false);
  const [scanAgainMessage, setScanAgainMessage] = useState<string | null>(null);
  async function scanAgain(origin: string, finishedAt: string | null = null) {
    setScanningAgain(true);
    setScanAgainMessage(null);
    const result = await createScan(origin);
    setScanningAgain(false);
    if (!result.ok) return setScanAgainMessage(result.message);
    if (result.data.id === id) {
      return setScanAgainMessage(recentScanMessage(finishedAt));
    }
    router.push(`/scan/${result.data.id}`);
  }

  if (view.kind === "report") {
    const { site_id: siteId, origin, finished_at: finishedAt } = view.report.scan;
    return (
      <ReportView
        report={view.report}
        onWatch={() => watch(siteId)}
        watching={watching}
        watchError={watchError}
        onScanAgain={() => scanAgain(origin, finishedAt)}
        scanningAgain={scanningAgain}
        scanAgainMessage={scanAgainMessage}
      />
    );
  }
  if (view.kind === "missing") return <ScanMissing />;
  if (view.kind === "failed") {
    const { origin } = view;
    return (
      <ScanFailed
        message={view.message}
        onTryAgain={origin ? () => scanAgain(origin) : undefined}
        tryingAgain={scanningAgain}
        tryAgainMessage={scanAgainMessage}
      />
    );
  }
  return <ScanProgress scan={view.kind === "scanning" ? view.scan : null} pageUrl={pageUrl} />;
}
