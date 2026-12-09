/**
 * ScanProgress and ScanFailed: what the scan page shows before the report is ready.
 *
 * Big picture: while a scan runs, the page shows the site's name; the stage line
 * ("Finding pages → Reading pages 7 of 18 → Checking → Scoring", worked out from the API's
 * counts in lib/scan-stage.ts) with a progress bar and running totals (pages, forms,
 * trackers, cookies); a site map that draws itself as pages are read (SiteMap); the latest
 * things we noticed, in plain words (NotesFeed); and a reassurance line: it usually takes
 * a few minutes, it is safe to leave, and the report will be at this page's link (with a
 * button to copy it). While the scan waits its turn, the page says so and the map holds
 * still. Screen readers hear each stage once, when it changes.
 *
 * An older API sends no page notes: then the page shows the last five pages read
 * (PageTicker) beside Adrian's line drawing, as before.
 *
 * If a scan fails, a calm note gives the API's reason and two ways on: try the same site
 * again, or check another one.
 */
"use client";

import type { ScanOut } from "@/lib/api";
import { FALLBACK_CHECKS } from "@/lib/checks";
import { feedLines, noteTallies, pageNotes, type PageNote } from "@/lib/page-notes";
import { siteName } from "@/lib/report";
import { scanStage, STAGE_STEPS, stageAnnouncement, stageIndex, tickerPages, type ScanStage } from "@/lib/scan-stage";
import { Button, ButtonLink } from "./Button";
import { Callout } from "./Callout";
import { CopyButton } from "./CopyButton";
import { HairlineFigure } from "./HairlineFigure";
import { NotesFeed } from "./NotesFeed";
import { PageGlyph, type GlyphMarks } from "./PageGlyph";
import { PageTicker } from "./PageTicker";
import { ProgressBar } from "./ProgressBar";
import { SiteMap } from "./SiteMap";
import { StepList } from "./StepList";

export function ScanProgress({ scan, pageUrl }: { scan: ScanOut | null; pageUrl: string }) {
  const site = scan ? siteName(scan.origin) : "the website";
  // Before the first answer arrives we know nothing yet: show the first step.
  const stage = scan ? scanStage(scan) : "finding";
  const found = scan?.pages_found ?? 0;
  const read = scan?.pages_scanned ?? 0;
  // Page notes drive the map and the feed; null means an older API that doesn't send them.
  // Before the first answer we expect them, so the map's waiting state shows from the start.
  const notes = scan ? pageNotes(scan) : [];
  const pages = scan ? tickerPages(scan) : null;
  const steps = STAGE_STEPS.map((label) => ({
    label,
    detail: label === "Reading pages" && found > 0 ? `${read} of ${found}` : undefined,
  }));

  return (
    <section
      aria-labelledby="scan-heading"
      className="mx-auto grid max-w-[70rem] gap-x-16 gap-y-10 md:grid-cols-[minmax(0,1fr)_minmax(0,24rem)]"
    >
      <div className="min-w-0 space-y-10 md:col-start-1">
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
          {notes !== null && notes.length > 0 ? <Tallies notes={notes} /> : null}
        </div>
      </div>

      {notes !== null ? (
        <figure className="mx-auto w-full max-w-[24rem] space-y-4 md:col-start-2 md:row-span-3 md:row-start-1 md:self-center">
          <SiteMap notes={notes} stage={stage} seed={scan?.origin ?? ""} />
          <MapCaption stage={stage} hasPages={notes.length > 0} />
        </figure>
      ) : (
        // Cropped to the drawing itself (it only fills the middle of its frame) and centred
        // on the progress column beside it, so it reads as part of the page, not a corner icon.
        <HairlineFigure
          name="reader"
          crop="84 79 236 209"
          label="A line drawing of pages being read one by one."
          value={scan ? Math.min(10, Math.round((10 * scan.pages_scanned) / Math.max(1, scan.pages_found))) : 0}
          className="order-first mx-auto w-64 md:order-none md:col-start-2 md:row-span-3 md:row-start-1 md:w-full md:self-center"
        />
      )}

      {/* What we've seen so far: the notes when the API sends them, else the last pages read. */}
      {notes !== null && notes.length > 0 ? (
        <div className="min-w-0 space-y-4 md:col-start-1">
          <h2 className="text-label text-text-2">What we noticed</h2>
          <NotesFeed lines={feedLines(notes)} />
        </div>
      ) : notes === null && pages !== null && stage !== "queued" ? (
        <div className="min-w-0 space-y-3 md:col-start-1">
          <h2 className="text-label text-text-2">Pages just read</h2>
          <PageTicker pages={pages} />
        </div>
      ) : null}

      <div className="flex min-w-0 flex-col gap-4 border-t border-line pt-6 sm:flex-row sm:items-center sm:justify-between md:col-start-1 md:self-start">
        <p className="max-w-[44ch] text-body-sm text-pretty text-text-2">
          Usually a few minutes. Safe to leave: your report will be at this link.
        </p>
        <CopyButton text={pageUrl} label="Copy link" size="sm" />
      </div>
    </section>
  );
}

/** Running totals under the progress bar. */
function Tallies({ notes }: { notes: PageNote[] }) {
  const { pages, forms, trackers, cookies } = noteTallies(notes);
  const items = [
    { value: pages, label: pages === 1 ? "page read" : "pages read" },
    { value: forms, label: forms === 1 ? "form" : "forms" },
    { value: trackers, label: trackers === 1 ? "tracker before a click" : "trackers before a click" },
    { value: cookies, label: cookies === 1 ? "cookie before a click" : "cookies before a click" },
  ];
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-4 pt-1 sm:grid-cols-4">
      {items.map((item) => (
        <div key={item.label} className="flex flex-col-reverse gap-0.5">
          <dt className="text-label font-normal text-text-2">{item.label}</dt>
          <dd className="text-title-3 tabular-nums">{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}

const LEGEND: { label: string; marks: GlyphMarks }[] = [
  { label: "Form", marks: { fields: 2 } },
  { label: "Tracker before a click", marks: { trackers: 2 } },
  { label: "Cookie banner", marks: { banner: true } },
  { label: "Privacy notice link", marks: { notice: true } },
  { label: "Couldn't read", marks: { blocked: true } },
];

/** Under the map: what the marks mean once pages appear, and what is happening now. */
function MapCaption({ stage, hasPages }: { stage: ScanStage; hasPages: boolean }) {
  const line =
    stage === "checking"
      ? `Checking what we read against ${FALLBACK_CHECKS.length} rules.`
      : !hasPages && stage === "finding"
        ? "Starting from the home page."
        : null;
  return (
    <figcaption className="space-y-3">
      {line ? <p className="text-center text-body-sm text-text">{line}</p> : null}
      {hasPages ? (
        <ul className="flex flex-wrap justify-center gap-x-4 gap-y-2 text-label font-normal text-text-2">
          {LEGEND.map((item) => (
            <li key={item.label} className="flex items-center gap-1.5">
              <svg viewBox="-16 -16 34 32" aria-hidden="true" className="h-5 w-[1.3125rem] overflow-visible">
                <PageGlyph marks={item.marks} />
              </svg>
              {item.label}
            </li>
          ))}
        </ul>
      ) : null}
    </figcaption>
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

/** A link to a scan the API doesn't know: incomplete, or the report expired after 90 days. */
export function ScanMissing() {
  return (
    <section aria-labelledby="missing-heading" className="mx-auto max-w-content space-y-6">
      <h1 id="missing-heading" className="text-title-1">
        This report is no longer available.
      </h1>
      <p className="text-text-2">
        Reports are kept for 90 days, or the link may be incomplete. Check the site again for a
        fresh report.
      </p>
      <ButtonLink href="/">Check a site</ButtonLink>
    </section>
  );
}
