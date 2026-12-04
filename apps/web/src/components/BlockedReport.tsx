/**
 * BlockedReport: what the report shows when Adrian couldn't read any page of the site.
 *
 * Big picture: some sites are down, very slow, or turn automated visitors away (a bot
 * shield or firewall). Then the scan finishes with no score and a note from the worker
 * saying why. Instead of an empty report with a missing number, we say so calmly, repeat
 * the note, show the exact name our scanner uses (so an owner can allow it through their
 * firewall), and offer to scan again.
 */
"use client";

import { Button } from "./Button";
import { CopyButton } from "./CopyButton";

/**
 * The user agent Adrian's scanner sends with every request. It mirrors the backend's
 * default (`scan_user_agent` in backend/src/adrian/config.py, SCAN_USER_AGENT in
 * .env.example). The API doesn't expose it, so if that setting changes, change this too.
 */
export const SCANNER_USER_AGENT = "AdrianBot/0.1 (+https://adrian.example/bot)";

type BlockedReportProps = {
  note: string;
  onScanAgain?: () => void;
  scanningAgain?: boolean;
  scanAgainMessage?: string | null;
};

export function BlockedReport({ note, onScanAgain, scanningAgain = false, scanAgainMessage = null }: BlockedReportProps) {
  return (
    <section
      aria-labelledby="blocked-heading"
      className="space-y-6 rounded-object border border-line bg-bg-alt px-6 py-8 sm:px-10 sm:py-10"
    >
      <div className="space-y-3">
        <h2 id="blocked-heading" className="text-title-2">
          We couldn&rsquo;t check this site
        </h2>
        <p className="max-w-prose">{note}</p>
      </div>

      <div className="space-y-3">
        <p className="max-w-prose text-body-sm text-text-2">
          If you run this site and use a bot shield or firewall, allow Adrian&rsquo;s scanner
          through, then scan again. It identifies itself as:
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <code className="rounded-control border border-line bg-surface px-3 py-2 break-all">
            {SCANNER_USER_AGENT}
          </code>
          <CopyButton text={SCANNER_USER_AGENT} label="Copy user agent" size="sm" />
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
