/**
 * ReportView: the whole report for one finished scan.
 *
 * Big picture: reads like an audit document, top to bottom: which site and when; the
 * score with the maths behind it; the few problems to fix first; then every problem, every
 * item that needs the owner's answer, tips, and (folded) what passed; the drafted privacy
 * notice to copy; the pages we looked at; and the "not legal advice" note.
 */
"use client";

import { useEffect } from "react";
import type { ReportOut } from "@/lib/api";
import { mediaUrl } from "@/lib/api";
import {
  byPriority,
  deductionSeverity,
  findingFor,
  fixFirst,
  formatPoints,
  groupFindings,
  pagePath,
  readableDate,
  siteName,
  verdict,
} from "@/lib/report";
import { Button } from "./Button";
import { CopyButton } from "./CopyButton";
import { DeductionStrip } from "./DeductionStrip";
import { Disclaimer } from "./Disclaimer";
import { EmptyState } from "./EmptyState";
import { FindingItem } from "./FindingItem";
import { MarkdownText } from "./MarkdownText";
import { SaveAsPdf } from "./SaveAsPdf";

export function ReportView({
  report,
  onWatch,
  watching = false,
  watchError = null,
}: {
  report: ReportOut;
  onWatch?: () => void;
  watching?: boolean;
  watchError?: string | null;
}) {
  const { scan } = report;
  const groups = groupFindings(report.findings);
  // Same order as "Fix these first", so the bar and the list read the same way.
  const segments = byPriority(report).map((deduction) => ({
    deduction,
    severity: deductionSeverity(deduction, report.findings),
  }));
  const first = fixFirst(report);

  // Printing a report should show everything, including folded sections.
  useEffect(() => {
    const openAll = () => document.querySelectorAll("details").forEach((d) => (d.open = true));
    window.addEventListener("beforeprint", openAll);
    return () => window.removeEventListener("beforeprint", openAll);
  }, []);

  return (
    <div className="space-y-12">
      <header className="space-y-2">
        <h1 className="text-3xl font-semibold tracking-tight break-words sm:text-4xl">
          {siteName(scan.origin)}
        </h1>
        <p className="text-muted">
          {scan.finished_at ? `Scanned on ${readableDate(scan.finished_at)}. ` : ""}We checked{" "}
          {scan.pages_scanned} of the{" "}
          {scan.pages_found} pages we found.
        </p>
        {/* A finished scan can still be incomplete (robots.txt, a bot shield, the time limit):
            the worker explains why in plain words, and it belongs above everything else. */}
        {scan.error ? (
          <p role="note" className="rounded-base border border-warning bg-surface px-3 py-2">
            {scan.error}
          </p>
        ) : null}
        <div className="pt-2">
          <SaveAsPdf />
        </div>
        {onWatch ? (
          <div className="pt-2">
            <Button type="button" variant="quiet" onClick={onWatch} disabled={watching}>
              {watching ? "Setting up…" : "Watch this site for changes"}
            </Button>
            {watchError ? (
              <p role="alert" className="pt-1 text-sm">
                {watchError}
              </p>
            ) : null}
          </div>
        ) : null}
      </header>

      <section aria-labelledby="score-heading" className="space-y-5">
        <h2 id="score-heading" className="sr-only">
          Score
        </h2>
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-2">
          <p className="text-6xl font-semibold leading-none tracking-tight tabular-nums">
            {scan.score ?? "No score"}
            {scan.score !== null ? <span className="text-2xl font-normal text-muted"> / 100</span> : null}
          </p>
          <p className="max-w-md text-lg">{verdict(scan.score, groups.fail.length)}</p>
        </div>
        {/* A red score without its deadline alarms people: most duties are not in force yet. */}
        <p className="text-muted">
          Most of these duties apply from {report.duties_apply_from}. Fixing them now gives you
          time to do it properly.
        </p>
        {segments.length > 0 ? <DeductionStrip segments={segments} /> : null}
        {report.checks_not_run.length > 0 ? (
          <p className="rounded-base border border-warning px-3 py-2 text-sm">
            These checks didn&rsquo;t run on this scan: {report.checks_not_run.join(", ")}. Run the
            scan again; if it keeps happening, tell us.
          </p>
        ) : null}
      </section>

      {first.length > 0 ? (
        <section aria-labelledby="first-heading" className="space-y-3">
          <h2 id="first-heading" className="text-xl font-semibold">
            Fix these first
          </h2>
          <ol className="space-y-2">
            {first.map((d) => {
              const card = findingFor(d, report.findings);
              const where = card ? pagePath(card.page_url) ?? "whole site" : null;
              return (
                <li key={`${d.check_id}-${d.result}`} className="flex gap-3">
                  <span className="w-20 shrink-0 text-right font-medium tabular-nums text-critical">
                    {formatPoints(d.points)} points
                  </span>
                  <span>
                    {card ? <a href={`#finding-${card.id}`}>{d.title}</a> : d.title}
                    {where ? (
                      <span className="text-muted">
                        {" "}
                        on <span className="font-mono text-sm">{where}</span>
                        {d.pages > 1 ? ` and ${d.pages - 1} more` : ""}
                      </span>
                    ) : null}
                  </span>
                </li>
              );
            })}
          </ol>
        </section>
      ) : null}

      <FindingSection id="problems" title="Problems" findings={groups.fail}
        empty="No certain problems found. Check the items that need your review below." />
      <FindingSection id="review" title="Needs your review" findings={groups.needs_review}
        intro="We can't be sure about these from the outside. Answer the question on each one."
        empty="Nothing needs your review." />
      {groups.tip.length > 0 ? (
        <FindingSection id="tips" title="Tips" findings={groups.tip}
          intro="Not legal gaps, but worth doing. They don't affect the score." empty="" />
      ) : null}

      {groups.pass.length > 0 ? (
        <section aria-labelledby="passed-heading">
          <details>
            <summary className="cursor-pointer">
              <h2 id="passed-heading" className="inline text-xl font-semibold">
                Passed ({groups.pass.length})
              </h2>
            </summary>
            <ul className="mt-4 space-y-2">
              {groups.pass.map((f) => (
                <li key={f.id}>
                  <span className="font-medium">{f.title}.</span>{" "}
                  <span className="text-muted">{f.summary}</span>
                </li>
              ))}
            </ul>
          </details>
        </section>
      ) : null}

      <section aria-labelledby="draft-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="draft-heading" className="text-xl font-semibold">
            Draft privacy notice
          </h2>
          {report.notice_draft ? <CopyButton text={report.notice_draft} label="Copy the draft" /> : null}
        </div>
        {report.notice_draft ? (
          <p role="note" className="rounded-base border border-warning px-3 py-2 text-sm">
            Drafted by AI from what we saw on your site. It has not been reviewed by a lawyer:
            fill in the gaps, check it matches what you really do, and have a lawyer look at it
            before you publish it.
          </p>
        ) : null}
        {report.notice_draft ? (
          <div className="draft-notice max-h-[36rem] overflow-auto rounded-base border border-border bg-surface p-4 sm:p-6">
            <MarkdownText markdown={report.notice_draft} />
          </div>
        ) : (
          <EmptyState>
            No draft this time. Drafts are written by Adrian&rsquo;s AI assistant, which was off or
            unavailable for this scan.
          </EmptyState>
        )}
      </section>

      <section aria-labelledby="pages-heading" className="space-y-3">
        <h2 id="pages-heading" className="text-xl font-semibold">
          Pages we checked
        </h2>
        <ul className="space-y-1">
          {report.pages.map((page) => (
            <li key={page.url} className="flex flex-wrap items-baseline gap-x-3">
              <a href={page.url} className="font-mono text-sm break-all">
                {pagePath(page.url)}
              </a>
              {page.capture_error ? (
                <span className="text-sm text-warning">couldn&rsquo;t be read</span>
              ) : page.screenshot_url ? (
                <a href={mediaUrl(page.screenshot_url)} className="text-sm">
                  screenshot
                </a>
              ) : null}
            </li>
          ))}
        </ul>
      </section>

      <Disclaimer text={report.disclaimer} appliesFrom={report.duties_apply_from} />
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
    <section aria-labelledby={`${props.id}-heading`} className="space-y-4">
      <div className="space-y-1">
        <h2 id={`${props.id}-heading`} className="text-xl font-semibold">
          {props.title}{" "}
          <span className="font-normal text-muted tabular-nums">({props.findings.length})</span>
        </h2>
        {props.intro ? <p className="text-muted">{props.intro}</p> : null}
      </div>
      {props.findings.length > 0 ? (
        <div className="space-y-4">
          {props.findings.map((f) => (
            <FindingItem key={f.id} finding={f} />
          ))}
        </div>
      ) : (
        <EmptyState>{props.empty}</EmptyState>
      )}
    </section>
  );
}
