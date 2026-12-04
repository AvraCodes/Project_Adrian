/**
 * ReportView: the whole report for one finished scan.
 *
 * Big picture: reads like an audit document, top to bottom: which site and when, with the
 * actions (PDF, watch) beside the title; which modules it covers; then the score object
 * (number, verdict, deadline, the bar that shows the maths, and the few things to fix
 * first); every problem, every item that needs the owner's answer, tips, and (folded) what
 * passed; the drafted privacy notice to copy; the pages we looked at; and one closing note
 * about what the report is and isn't. On wide screens a short index of those sections
 * stays in view on the left.
 *
 * If Adrian couldn't read any page (site down or blocking us), the score and sections are
 * replaced by a calm "we couldn't check this site" state. Printing adds a cover page.
 */
"use client";

import Link from "next/link";
import type { ReportOut } from "@/lib/api";
import { mediaUrl } from "@/lib/api";
import {
  byPriority,
  deductionSeverity,
  findingFor,
  fixFirst,
  formatPoints,
  groupFindings,
  isBlocked,
  pagePath,
  pagesChecked,
  readableDate,
  type Severity,
  siteName,
  verdict,
} from "@/lib/report";
import { AboutThisReport } from "./AboutThisReport";
import { BlockedReport } from "./BlockedReport";
import { buttonClasses } from "./Button";
import { Callout } from "./Callout";
import { CertaintyTag } from "./CertaintyTag";
import { CopyButton } from "./CopyButton";
import { Disclosure } from "./Disclosure";
import { EmptyState } from "./EmptyState";
import { FindingItem } from "./FindingItem";
import { MarkdownText } from "./MarkdownText";
import { ModuleTabs } from "./ModuleTabs";
import { PrintCover } from "./PrintCover";
import { ReportToolbar, usePreparedBy } from "./ReportToolbar";
import { ScoreObject } from "./ScoreObject";
import { SeverityTag } from "./SeverityTag";

type ReportViewProps = {
  report: ReportOut;
  onWatch?: () => void;
  watching?: boolean;
  watchError?: string | null;
  onScanAgain?: () => void;
  scanningAgain?: boolean;
  scanAgainMessage?: string | null;
};

// A red score without its deadline alarms people: most duties are not in force yet.
function deadline(appliesFrom: string): string {
  return `Most of these duties apply from ${appliesFrom}. Fixing them now gives you time to do it properly.`;
}

export function ReportView(props: ReportViewProps) {
  const { report } = props;
  const { scan } = report;
  const [preparedBy, setPreparedBy] = usePreparedBy();
  const site = siteName(scan.origin);
  const scannedOn = readableDate(scan.finished_at);
  const pages = pagesChecked(scan.pages_scanned, scan.pages_found);
  const blocked = isBlocked(scan);

  return (
    <div className="mx-auto max-w-content min-[1100px]:max-w-[63rem]">
      <PrintCover site={site} scannedOn={scannedOn} pages={pages} preparedBy={preparedBy} />

      {/* Where this report sits: under Recent scans, where people find it again. */}
      <nav aria-label="Breadcrumb" className="mb-4 text-body-sm print:hidden">
        <ol className="flex flex-wrap items-center gap-2 text-text-2">
          <li>
            <Link href="/recent">Recent scans</Link>
          </li>
          <li aria-hidden="true">/</li>
          <li aria-current="page" className="break-all">{site}</li>
        </ol>
      </nav>

      <header className="flex flex-col gap-6 md:flex-row md:items-end md:justify-between print:hidden">
        <div className="min-w-0 space-y-2">
          <h1 className="text-title-1 break-words">{site}</h1>
          <p className="text-body-sm text-text-2">
            {scannedOn ? `Scanned ${scannedOn}. ` : ""}
            {blocked ? "No page could be read." : `${pages}.`}
          </p>
        </div>
        <ReportToolbar
          preparedBy={preparedBy}
          onPreparedByChange={setPreparedBy}
          onWatch={props.onWatch}
          watching={props.watching}
          watchError={props.watchError}
        />
      </header>

      <div className="mt-8">
        <ModuleTabs />
      </div>

      {blocked ? (
        <div className="mt-10 max-w-content space-y-16">
          <BlockedReport
            note={scan.error ?? ""}
            onScanAgain={props.onScanAgain}
            scanningAgain={props.scanningAgain}
            scanAgainMessage={props.scanAgainMessage}
          />
          <AboutThisReport disclaimer={report.disclaimer} appliesFrom={report.duties_apply_from} />
        </div>
      ) : (
        <ReportBody report={report} />
      )}
    </div>
  );
}

/** The score, the findings and the rest, with the section index beside them. */
function ReportBody({ report }: { report: ReportOut }) {
  const { scan } = report;
  const groups = groupFindings(report.findings);
  const sections = [
    { id: "score", label: "Score" },
    { id: "problems", label: `Problems (${groups.fail.length})` },
    { id: "review", label: `Needs your review (${groups.needs_review.length})` },
    ...(groups.tip.length ? [{ id: "tips", label: `Tips (${groups.tip.length})` }] : []),
    ...(groups.pass.length ? [{ id: "passed", label: `Passed (${groups.pass.length})` }] : []),
    { id: "draft", label: "Draft notice" },
    { id: "pages", label: "Pages we checked" },
  ];

  return (
    <div className="mt-10 grid gap-12 min-[1100px]:grid-cols-[11rem_minmax(0,48rem)] min-[1100px]:gap-16">
      <SectionIndex sections={sections} />
      <div className="min-w-0 space-y-16">
        <section id="score" aria-labelledby="score-heading" className="scroll-mt-8 space-y-4">
          {/* A finished scan can still be incomplete (robots.txt, a bot shield, the time
              limit): the worker explains why in plain words, above the score it affects. */}
          {scan.error ? (
            <Callout tone="info" role="note">
              {scan.error}
            </Callout>
          ) : null}
          <ScoreBlock report={report} />
          {report.checks_not_run.length > 0 ? (
            <Callout tone="warning">
              These checks didn&rsquo;t run on this scan: {report.checks_not_run.join(", ")}. Run
              the scan again; if it keeps happening, tell us.
            </Callout>
          ) : null}
        </section>

        <FindingSection id="problems" title="Problems" findings={groups.fail}
          empty="No certain problems found. Check the items that need your review below." />
        <FindingSection id="review" title="Needs your review" findings={groups.needs_review}
          intro="We can't be sure about these from the outside. Answer the question on each one."
          empty="Nothing needs your review." />
        {groups.tip.length > 0 ? (
          <FindingSection id="tips" title="Tips" findings={groups.tip}
            intro="Not legal gaps, but worth doing. They don't affect the score." empty="" />
        ) : null}
        {groups.pass.length > 0 ? <PassedSection findings={groups.pass} /> : null}
        <DraftSection draft={report.notice_draft} />
        <PagesSection pages={report.pages} />
        <AboutThisReport disclaimer={report.disclaimer} appliesFrom={report.duties_apply_from} />
      </div>
    </div>
  );
}

/** On wide screens, a short list of the report's sections that stays in view. */
function SectionIndex({ sections }: { sections: { id: string; label: string }[] }) {
  return (
    <nav aria-label="Report sections" className="hidden min-[1100px]:block print:hidden">
      <ul className="sticky top-8 space-y-1 border-l border-line">
        {sections.map((section) => (
          <li key={section.id}>
            <a
              href={`#${section.id}`}
              className="-ml-px block border-l border-transparent py-1.5 pl-4 text-body-sm text-text-2 no-underline hover:border-text hover:text-text"
            >
              {section.label}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/** The score object, or a plain note when there is no score to show. */
function ScoreBlock({ report }: { report: ReportOut }) {
  const { scan } = report;
  if (scan.score === null) {
    return (
      <Callout tone="warning" title={verdict(null)}>
        Some checks couldn&rsquo;t run, so a number would mislead. {deadline(report.duties_apply_from)}
      </Callout>
    );
  }
  // Same order as "Fix these first", so the bar and the list read the same way.
  const segments = byPriority(report).map((deduction) => ({
    deduction,
    severity: deductionSeverity(deduction, report.findings),
  }));
  return (
    <ScoreObject
      score={scan.score}
      verdict={verdict(scan.score)}
      context={deadline(report.duties_apply_from)}
      segments={segments}
      headingId="score-heading"
    >
      <FixFirst report={report} />
    </ScoreObject>
  );
}

// Points lost are written in their severity's colour (audit M4). Listed in full so the
// styling tool sees every class name.
const POINTS_COLOUR: Record<Severity, string> = {
  critical: "text-critical",
  high: "text-high",
  medium: "text-medium",
  low: "text-low",
};

/** The deductions that cost the most, each linked to its card, points in severity colour. */
function FixFirst({ report }: { report: ReportOut }) {
  const first = fixFirst(report);
  if (first.length === 0) return null;
  return (
    <div className="pt-6">
      <h3 className="text-label text-text-2">Fix these first</h3>
      <ol className="divide-y divide-line">
        {first.map((deduction) => {
          const card = findingFor(deduction, report.findings);
          const severity = deductionSeverity(deduction, report.findings);
          const where = card ? (pagePath(card.page_url) ?? "Whole site") : null;
          return (
            <li key={`${deduction.check_id}-${deduction.result}`} className="grid grid-cols-[1fr_auto] gap-x-6 gap-y-2 py-4">
              <span className="font-semibold">
                {card ? (
                  <a href={`#finding-${card.id}`} className="text-text decoration-line-control hover:text-accent hover:decoration-current">
                    {deduction.title}
                  </a>
                ) : (
                  deduction.title
                )}
              </span>
              <span className={`text-right font-semibold tabular-nums ${POINTS_COLOUR[severity]}`}>
                {formatPoints(deduction.points)} points
              </span>
              <span className="col-span-2 flex flex-wrap items-center gap-2 text-body-sm text-text-2">
                <SeverityTag severity={severity} />
                <CertaintyTag result={deduction.result} />
                {where ? (
                  <span>
                    <span className="font-mono">{where}</span>
                    {deduction.pages > 1 ? ` and ${deduction.pages - 1} more` : ""}
                  </span>
                ) : null}
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function FindingSection(props: {
  id: string;
  title: string;
  findings: ReportOut["findings"];
  intro?: string;
  empty: string;
}) {
  return (
    <section id={props.id} aria-labelledby={`${props.id}-heading`} className="scroll-mt-8 space-y-6">
      <div className="space-y-2">
        <h2 id={`${props.id}-heading`} className="text-title-2">
          {props.title}{" "}
          <span className="font-normal text-text-2 tabular-nums">({props.findings.length})</span>
        </h2>
        {props.intro ? <p className="text-text-2">{props.intro}</p> : null}
      </div>
      {props.findings.length > 0 ? (
        <div className="space-y-4">
          {props.findings.map((f) => (
            <FindingItem key={f.id} finding={f} />
          ))}
        </div>
      ) : (
        <EmptyState tone={props.id === "problems" ? "positive" : "neutral"}>{props.empty}</EmptyState>
      )}
    </section>
  );
}

/** What passed, folded by default: good to know, but not what people came for. */
function PassedSection({ findings }: { findings: ReportOut["findings"] }) {
  return (
    <section id="passed" className="scroll-mt-8">
      <Disclosure heading="h2" label={`Passed (${findings.length})`} labelClassName="text-title-2 text-text">
        <ul className="divide-y divide-line border-y border-line">
          {findings.map((f) => (
            <li key={f.id} className="flex gap-3 py-3">
              {/* A small tick in the pass colour; the section title already says "passed". */}
              <svg viewBox="0 0 16 16" aria-hidden="true" className="mt-1.5 size-3.5 shrink-0">
                <path d="M2.5 8.5 6.5 12 13.5 4" fill="none" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" className="stroke-pass" />
              </svg>
              <span>
                <span className="font-semibold">{f.title}.</span>{" "}
                <span className="text-text-2">{f.summary}</span>
              </span>
            </li>
          ))}
        </ul>
      </Disclosure>
    </section>
  );
}

/** The AI-drafted privacy notice, with its warning above the copy and the text. */
function DraftSection({ draft }: { draft: string | null }) {
  return (
    <section id="draft" aria-labelledby="draft-heading" className="scroll-mt-8 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2 id="draft-heading" className="text-title-2">
          Draft privacy notice
        </h2>
        {draft ? <CopyButton text={draft} label="Copy the draft" size="sm" /> : null}
      </div>
      {draft ? (
        <>
          <Callout tone="warning" role="note">
            Drafted by AI from what we saw on your site. It has not been reviewed by a lawyer:
            fill in the gaps, check it matches what you really do, and have a lawyer look at it
            before you publish it.
          </Callout>
          <div className="draft-notice rounded-card border border-line bg-surface px-6 py-6 sm:max-h-[36rem] sm:overflow-auto sm:px-10 sm:py-8">
            <MarkdownText markdown={draft} />
          </div>
        </>
      ) : (
        <EmptyState>
          No draft this time. Drafts are written by Adrian&rsquo;s AI assistant, which was off or
          unavailable for this scan.
        </EmptyState>
      )}
    </section>
  );
}

/** Every page we opened, with a link to its screenshot or a note that it couldn't be read. */
function PagesSection({ pages }: { pages: ReportOut["pages"] }) {
  return (
    <section id="pages" aria-labelledby="pages-heading" className="scroll-mt-8 space-y-4">
      <h2 id="pages-heading" className="text-title-2">
        Pages we checked <span className="font-normal text-text-2 tabular-nums">({pages.length})</span>
      </h2>
      <ul className="print-urls divide-y divide-line border-y border-line">
        {pages.map((page) => (
          <li key={page.url} className="flex min-h-12 flex-wrap items-center justify-between gap-x-4 gap-y-1 py-1">
            <a href={page.url} className="font-mono text-body-sm break-all">
              {pagePath(page.url)}
            </a>
            {page.capture_error ? (
              <span className="inline-flex min-h-6 items-center rounded-full bg-warning-tint px-2.5 text-label text-warning">
                Couldn&rsquo;t be read
              </span>
            ) : page.screenshot_url ? (
              <a href={mediaUrl(page.screenshot_url)} className={`${buttonClasses("quiet", "sm")} no-print`}>
                Screenshot
              </a>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
