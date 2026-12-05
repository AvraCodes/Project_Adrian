/**
 * ScanProgress and ScanFailed: what the scan page shows before the report is ready.
 *
 * Big picture: while a scan runs, the page shows, top to bottom: the site's name; the
 * stage line ("Finding pages → Reading pages 7 of 18 → Checking → Scoring", worked out
 * from the API's counts in lib/scan-stage.ts) with a progress bar; the last five pages
 * read; and a reassurance line: it usually takes a few minutes, it is safe to leave, and
 * the report will be at this page's link (with a button to copy it). Beside it, Adrian's
 * lens moves slowly over a page. While the scan waits its turn, the page says so and the
 * lens rests. Screen readers hear each stage once, when it changes.
 *
 * If a scan fails, a calm note gives the API's reason and two ways on: try the same site
 * again, or check another one.
 */
"use client";

import type { ScanOut } from "@/lib/api";
import { siteName } from "@/lib/report";
import { scanStage, STAGE_STEPS, stageAnnouncement, stageIndex, tickerPages } from "@/lib/scan-stage";
import { Button, ButtonLink } from "./Button";
import { Callout } from "./Callout";
import { CopyButton } from "./CopyButton";
import { PageTicker } from "./PageTicker";
import { ProgressBar } from "./ProgressBar";
import { HairlineFigure } from "./HairlineFigure";
import { StepList } from "./StepList";

export function ScanProgress({ scan, pageUrl }: { scan: ScanOut | null; pageUrl: string }) {
  const site = scan ? siteName(scan.origin) : "the website";
  // Before the first answer arrives we know nothing yet: show the first step.
  const stage = scan ? scanStage(scan) : "finding";
  const found = scan?.pages_found ?? 0;
  const read = scan?.pages_scanned ?? 0;
  const pages = scan ? tickerPages(scan) : null;
  const steps = STAGE_STEPS.map((label) => ({
    label,
    detail: label === "Reading pages" && found > 0 ? `${read} of ${found}` : undefined,
  }));

  return (
    <section
      aria-labelledby="scan-heading"
      className="mx-auto grid max-w-[70rem] gap-x-16 gap-y-10 md:grid-cols-[minmax(0,1fr)_minmax(0,22rem)] md:items-center"
    >
      <div className="min-w-0 space-y-10">
        <header className="space-y-4">
          <h1 id="scan-heading" className="text-title-1 break-words">
            Checking <span translate="no">{site}</span>
          </h1>
          {/* Said once per stage change, quietly, for screen readers. */}
          <p aria-live="polite" className="sr-only">
            {stageAnnouncement(stage)}
          </p>
          {stage === "queued" ? (
            <p className="text-text-2">Waiting for another scan to finish.</p>
          ) : null}
        </header>

        <div className="space-y-5">
          <StepList steps={steps} current={stageIndex(stage)} />
          <ProgressBar done={read} total={found} label={`Pages read on ${site}`} />
        </div>

        {/* Only when the API sends the last pages read (older APIs don't). */}
        {pages !== null && stage !== "queued" ? (
          <div className="space-y-3">
            <h2 className="text-label text-text-2">Pages just read</h2>
            <PageTicker pages={pages} />
          </div>
        ) : null}

        <div className="flex flex-col gap-4 border-t border-line pt-6 sm:flex-row sm:items-center sm:justify-between">
          <p className="max-w-[44ch] text-body-sm text-pretty text-text-2">
            Usually a few minutes. Safe to leave: your report will be at this link.
          </p>
          <CopyButton text={pageUrl} label="Copy link" size="sm" />
        </div>
      </div>

      {/* Cropped to the drawing itself (it only fills the middle of its frame) and centred
          on the progress column beside it, so it reads as part of the page, not a corner icon. */}
      <HairlineFigure
        name="reader"
        crop="84 79 236 209"
        label="A line drawing of pages being read one by one."
        value={scan ? Math.min(10, Math.round((10 * scan.pages_scanned) / Math.max(1, scan.pages_found))) : 0}
        className="order-first mx-auto w-64 md:order-none md:w-full"
      />
    </section>
  );
}

type ScanFailedProps = {
  message: string;
  onTryAgain?: () => void;
  tryingAgain?: boolean;
  // Why trying again didn't start a new scan, e.g. "We checked this site a few minutes ago".
  tryAgainMessage?: string | null;
};

export function ScanFailed({ message, onTryAgain, tryingAgain = false, tryAgainMessage = null }: ScanFailedProps) {
  return (
    <section aria-labelledby="failed-heading" className="mx-auto max-w-content space-y-8">
      <h1 id="failed-heading" className="text-title-1">
        We couldn&rsquo;t finish this scan
      </h1>
      <Callout tone="warning" role="alert">
        {message}
      </Callout>
      <div className="flex flex-wrap gap-3">
        {onTryAgain ? (
          <Button type="button" onClick={onTryAgain} disabled={tryingAgain}>
            {tryingAgain ? "Starting…" : "Try again"}
          </Button>
        ) : null}
        <ButtonLink href="/" variant={onTryAgain ? "secondary" : "primary"}>
          Check another site
        </ButtonLink>
      </div>
      <p aria-live="polite" className="text-body-sm empty:hidden">
        {tryAgainMessage ?? ""}
      </p>
    </section>
  );
}
