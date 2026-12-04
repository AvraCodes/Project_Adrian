/**
 * BlockedReport: what the report shows when Adrian couldn't read any page of the site.
 *
 * Big picture: some sites are down, very slow, or turn automated visitors away (a bot
 * shield or firewall). Then the scan finishes with no score and a note from the worker
 * saying why. Instead of an empty report with a missing number, we say so calmly, repeat
 * the note (the worker's note carries the safe "how to allow Adrian" advice), name the word
 * our scanner's user agent contains (so an owner can find it in their firewall's log), and
 * offer to scan again. The heading takes focus when the state appears, so keyboard and
 * screen-reader users land on the explanation rather than on an empty report.
 */
"use client";

import { useEffect, useRef } from "react";
import { Button } from "./Button";
import { CopyButton } from "./CopyButton";

/**
 * The one word every Adrian scanner user agent contains. Only this token is shown and
 * copied, never the full string: the version and contact URL change with the deployment
 * (SCAN_USER_AGENT in .env.example), the token doesn't (M9 plan §11 F).
 */
export const SCANNER_TOKEN = "AdrianBot";

type BlockedReportProps = {
  note: string;
  onScanAgain?: () => void;
  scanningAgain?: boolean;
  scanAgainMessage?: string | null;
};

export function BlockedReport({ note, onScanAgain, scanningAgain = false, scanAgainMessage = null }: BlockedReportProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus();
  }, []);
  return (
    <section
      aria-labelledby="blocked-heading"
      className="space-y-6 rounded-object border border-line bg-bg-alt px-6 py-8 sm:px-10 sm:py-10"
    >
      <div className="space-y-3">
        <h2 id="blocked-heading" ref={heading} tabIndex={-1} className="text-title-2 focus:outline-none">
          We couldn&rsquo;t check this site
        </h2>
        <p className="max-w-prose">{note}</p>
      </div>

      <div className="space-y-3">
        <p className="max-w-prose text-body-sm text-text-2">
          If you run this site and use a bot shield or firewall, look for Adrian&rsquo;s
          scanner in its log, then scan again. Its user agent contains:
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <code translate="no" className="rounded-control border border-line bg-surface px-3 py-2">
            {SCANNER_TOKEN}
          </code>
          <CopyButton text={SCANNER_TOKEN} label="Copy name" size="sm" />
        </div>
      </div>

      {onScanAgain ? (
        <div className="space-y-2" aria-live="polite">
          <Button type="button" onClick={onScanAgain} disabled={scanningAgain}>
            {scanningAgain ? "Starting the scan…" : "Scan again"}
          </Button>
          {scanAgainMessage ? <p className="text-body-sm">{scanAgainMessage}</p> : null}
        </div>
      ) : null}
    </section>
  );
}
