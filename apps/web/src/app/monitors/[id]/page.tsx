/**
 * Monitor page: prove you own the site, then see what changed between scans (M6).
 *
 * Big picture: an owner lands here after choosing "Watch this site" on a report. Until the
 * site is verified, the page shows the two ways to prove control (a meta tag or a DNS
 * record) and a button to check now. Once verified, Adrian re-scans on a schedule, and this
 * page shows what changed since the previous scan (new problems, fixed ones, ones still
 * open) and the scan history. There are no accounts yet, so this page's link is the way back.
 */
"use client";

import Link from "next/link";
import { use, useCallback, useEffect, useRef, useState } from "react";
import { Button, ButtonLink } from "@/components/Button";
import { CopyButton } from "@/components/CopyButton";
import { EmptyState } from "@/components/EmptyState";
import { FindingItem } from "@/components/FindingItem";
import { Skeleton } from "@/components/Skeleton";
import {
  type DiffOut,
  getDiff,
  getMonitor,
  type MonitorOut,
  scanMonitorNow,
  verifyMonitor,
} from "@/lib/api";
import { pagesRead, readableDate, siteName } from "@/lib/report";
import { rememberWatched } from "@/lib/watched";
import { useRouter } from "next/navigation";

export default function MonitorPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const [monitor, setMonitor] = useState<MonitorOut | null>(null);
  const [diff, setDiff] = useState<DiffOut | null>(null);
  // Set when the comparison failed for a reason other than "not two scans yet" (409).
  const [diffError, setDiffError] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  // "Scan now" always starts a fresh scan, so a double click must not queue two.
  const [startingScan, setStartingScan] = useState(false);
  const startingScanRef = useRef(false);
  const [notFound, setNotFound] = useState(false);

  const load = useCallback(async () => {
    const result = await getMonitor(id);
    if (!result.ok) {
      setNotFound(result.status === 404);
      return setProblem(result.message);
    }
    setMonitor(result.data);
    document.title = `Watching ${siteName(result.data.origin)} · Adrian`;
    // Every monitor this browser opens joins the "Watched sites" list (ADR-0023).
    rememberWatched({ monitorId: result.data.id, origin: result.data.origin });
    const changes = await getDiff(id);
    setDiff(changes.ok ? changes.data : null);
    setDiffError(changes.ok || changes.status === 409 ? null : changes.message);
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  async function checkNow() {
    setChecking(true);
    const result = await verifyMonitor(id);
    setChecking(false);
    if (!result.ok) return setMessage(result.message);
    setMonitor(result.data);
    setMessage(result.data.verification_message ?? null);
  }

  // "Scan now" always asks for a fresh scan (never a result from a few minutes ago), so an
  // owner who just fixed something sees it; then we follow the scan's progress page.
  async function scanNow() {
    if (startingScanRef.current) return;
    startingScanRef.current = true;
    setStartingScan(true);
    const result = await scanMonitorNow(id);
    // The scan page adds it to Recent scans on its first answer (the one place that writes).
    if (result.ok) return router.push(`/scan/${result.data.id}`);
    startingScanRef.current = false;
    setStartingScan(false);
    setMessage(result.message);
  }

  if (problem) {
    return (
      <section className="mx-auto max-w-content space-y-6">
        <h1 className="text-title-1">
          {notFound ? "We couldn’t find this watched site" : "We couldn’t open this watched site"}
        </h1>
        <p className="text-text-2">{notFound ? "The link may be incomplete." : problem}</p>
        <ButtonLink href="/">Check a site</ButtonLink>
      </section>
    );
  }
  if (!monitor) {
    return (
      <div className="mx-auto max-w-content">
        <Skeleton label="Loading this watched site" lines={4} />
      </div>
    );
  }

  const site = siteName(monitor.origin);
  const days = Math.round(monitor.rescan_every_hours / 24);
  return (
    <div className="mx-auto max-w-content space-y-12">
      <header className="space-y-2">
        <h1 className="text-title-1 break-words">Watching {site}</h1>
        <p className="text-text-2">
          {monitor.verified
            ? `Verified on ${readableDate(monitor.verified_at)}. Adrian re-scans the site every ${days} days and shows what changed.`
            : monitor.verification_lost_at
              ? "Re-scans are paused until you prove again that you run this site."
              : "Not verified yet. Re-scans start once you prove you run this site."}{" "}
          This site is now on your <Link href="/monitors">watched sites</Link> list in this
          browser. Without accounts, this page&rsquo;s link is how you come back from elsewhere.
        </p>
      </header>

      {!monitor.verified ? (
        <section aria-labelledby="verify-heading" className="space-y-5">
          <h2 id="verify-heading" className="text-title-2">
            Prove you run this site
          </h2>
          {/* Re-checks before scheduled scans failed twice in a row (ADR-0024). */}
          {monitor.verification_lost_at ? (
            <p role="alert" className="rounded-control border border-warning px-3 py-2">
              Verification lost on {readableDate(monitor.verification_lost_at)}. We couldn&rsquo;t
              find your tag or DNS record twice in a row, so re-scans are paused. Put one of them
              back and check again to resume.
            </p>
          ) : null}
          <p>Do one of these, then check. Either is enough.</p>
          <div className="space-y-2">
            <h3 className="font-medium">Add a tag to your home page</h3>
            <p className="text-text-2">Paste this inside the &lt;head&gt; of {site}&rsquo;s home page.</p>
            <pre className="overflow-x-auto rounded-control border border-line bg-surface p-3 text-body-sm">
              <code>{monitor.verification.meta_tag}</code>
            </pre>
            <CopyButton text={monitor.verification.meta_tag} label="Copy the tag" />
            {/* "Inside <head>" means nothing to most shop owners, so spell out the two most
                common platforms. */}
            <details>
              <summary className="cursor-pointer">On Shopify</summary>
              <ol className="mt-2 list-decimal space-y-1 pl-6 text-text-2">
                <li>In Shopify admin, open Online Store, then Themes.</li>
                <li>Next to your current theme, open the &ldquo;&hellip;&rdquo; menu and choose Edit code.</li>
                <li>Open <span className="font-mono">layout/theme.liquid</span>.</li>
                <li>Paste the tag on a new line just after <span className="font-mono">&lt;head&gt;</span>, then Save.</li>
              </ol>
            </details>
            <details>
              <summary className="cursor-pointer">On WordPress</summary>
              <ol className="mt-2 list-decimal space-y-1 pl-6 text-text-2">
                <li>
                  Install a plugin that adds code to the header, such as WPCode (&ldquo;Insert
                  Headers and Footers&rdquo;).
                </li>
                <li>Open its header and footer settings.</li>
                <li>Paste the tag into the Header box, then Save.</li>
              </ol>
              <p className="mt-2 text-body-sm text-text-2">
                If your theme has its own &ldquo;header code&rdquo; setting, that works too.
              </p>
            </details>
          </div>
          <div className="space-y-2">
            <h3 className="font-medium">Or add a DNS record</h3>
            <p className="text-text-2">
              Add a TXT record to <span className="font-mono">{monitor.verification.dns_txt_name}</span>{" "}
              with this value. DNS changes can take a while to show.
            </p>
            <pre className="overflow-x-auto rounded-control border border-line bg-surface p-3 text-body-sm">
              <code>{monitor.verification.dns_txt_value}</code>
            </pre>
            <CopyButton text={monitor.verification.dns_txt_value} label="Copy the value" />
          </div>
          <div className="space-y-2" aria-live="polite">
            <Button type="button" onClick={checkNow} disabled={checking}>
              {checking ? "Verifying…" : "Verify now"}
            </Button>
            {message ? <p>{message}</p> : null}
          </div>
        </section>
      ) : (
        <section className="space-y-2" aria-live="polite">
          <Button type="button" variant="secondary" onClick={scanNow} disabled={startingScan}>
            {startingScan ? "Starting…" : "Scan now"}
          </Button>
          {message ? <p>{message}</p> : null}
        </section>
      )}

      <section aria-labelledby="changes-heading" className="space-y-4">
        <h2 id="changes-heading" className="text-title-2">
          What changed
        </h2>
        {diff ? (
          <>
            <p className="text-text-2">
              Between the scan on {readableDate(diff.from_scan.finished_at)} and the one on{" "}
              {readableDate(diff.to_scan.finished_at)}.
            </p>
            {diff.ruleset_changed ? (
              <p className="rounded-control border border-warning px-3 py-2 text-body-sm">
                Our checks were updated between these two scans, so some items below may have
                changed because of us, not your site.
              </p>
            ) : null}
            <h3 className="text-title-3">New issues ({diff.new.length})</h3>
            {diff.new.length ? (
              <div className="space-y-4">
                {diff.new.map((f) => (
                  <FindingItem key={f.id} finding={f} />
                ))}
              </div>
            ) : (
              <EmptyState>No new issues since the previous scan.</EmptyState>
            )}
            <h3 className="text-title-3">Fixed ({diff.fixed.length})</h3>
            {diff.fixed.length ? (
              <ul className="list-disc space-y-1 pl-5">
                {diff.fixed.map((f) => (
                  <li key={f.id}>{f.title}</li>
                ))}
              </ul>
            ) : (
              <p className="text-text-2">Nothing fixed since the previous scan.</p>
            )}
            {diff.not_rechecked.length ? (
              <>
                <h3 className="text-title-3">
                  Not checked this time ({diff.not_rechecked.length})
                </h3>
                <p className="text-text-2">
                  The latest scan couldn&apos;t look at these again (a page didn&apos;t load or a
                  check didn&apos;t run), so we can&apos;t say whether they are fixed.
                </p>
                <ul className="list-disc space-y-1 pl-5">
                  {diff.not_rechecked.map((f) => (
                    <li key={f.id}>{f.title}</li>
                  ))}
                </ul>
              </>
            ) : null}
            <p className="text-text-2">Still open: {diff.unchanged.length}.</p>
          </>
        ) : diffError ? (
          <div className="space-y-2">
            <p>We couldn&rsquo;t load the comparison. {diffError}</p>
            <Button type="button" variant="secondary" onClick={load}>
              Try again
            </Button>
          </div>
        ) : (
          <EmptyState>
            After the next scan of this site, the differences from the previous one show here.
          </EmptyState>
        )}
      </section>

      <section aria-labelledby="history-heading" className="space-y-3">
        <h2 id="history-heading" className="text-title-2">
          Scan history
        </h2>
        <ul className="divide-y divide-line border-y border-line">
          {monitor.recent_scans.map((scan) => (
            <li key={scan.id} className="flex flex-wrap items-baseline justify-between gap-2 py-2">
              <Link href={`/scan/${scan.id}`}>{readableDate(scan.created_at)}</Link>
              <span className="text-text-2">
                {scan.status === "done"
                  ? scan.score === null
                    ? "No score"
                    : `Score ${scan.score}, based on ${pagesRead(scan.pages_scanned, scan.pages_found)}`
                  : scan.status === "failed"
                    ? "Couldn't finish"
                    : "In progress"}
                {scan.trigger === "scheduled" ? ", scheduled" : ""}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
