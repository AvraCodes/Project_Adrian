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
 * If Adrian couldn't read any page (site down or blocking us), the score, sections and the
 * PDF and Watch actions are replaced by a calm "we couldn't check this site" state; the
 * pages we tried stay listed. Printing turns the header into the PDF's cover.
 */
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { ReportOut } from "@/lib/api";
import { mediaUrl } from "@/lib/api";
import { FALLBACK_CHECKS } from "@/lib/checks";
import {
  groupFindings,
  isBlocked,
  pagePath,
  pagesChecked,
  pagesRead,
  readableDate,
  siteName,
  verdict,
} from "@/lib/report";
import { AboutThisReport } from "./AboutThisReport";
import { BlockedReport } from "./BlockedReport";
import { buttonClasses } from "./Button";
import { Callout } from "./Callout";
import { CopyButton } from "./CopyButton";
import { Disclosure } from "./Disclosure";
import { EmptyState } from "./EmptyState";
import { FindingItem } from "./FindingItem";
import { Lockup } from "./Logo";
import { MarkdownText } from "./MarkdownText";
import { ModuleTabs } from "./ModuleTabs";
import { PrintCover } from "./PrintCover";
import { ReportToolbar, usePreparedBy } from "./ReportToolbar";
import { ReportScore } from "./ReportScore";

type ReportViewProps = {
  report: ReportOut;
  onWatch?: () => void;
  watching?: boolean;
  watchError?: string | null;
  onScanAgain?: () => void;
  scanningAgain?: boolean;
  scanAgainMessage?: string | null;
};

/** A check's title for people ("C05" → "No trackers before consent"); the ID if unknown. */
function checkTitle(id: string): string {
  return FALLBACK_CHECKS.find((check) => check.id === id)?.title ?? id;
}

export function ReportView(props: ReportViewProps) {
  const { report } = props;
  const { scan } = report;
  const [preparedBy, setPreparedBy] = usePreparedBy();
  const site = siteName(scan.origin);
  const scannedOn = readableDate(scan.finished_at);
  const pages = pagesChecked(scan.pages_scanned, scan.pages_found);
  const blocked = isBlocked(scan);

  // Each report gets its own tab title, which browsers also use as the saved PDF's name.
  useEffect(() => {
    document.title = `${site} privacy report${scannedOn ? `, ${scannedOn}` : ""} · Adrian`;
  }, [site, scannedOn]);

  return (
    <div className="mx-auto max-w-content min-[1100px]:max-w-none">
      {/* Where this report sits. The start page, not Recent scans: a client opening a
          shared link has no recent scans of their own. */}
      <nav aria-label="Breadcrumb" className="mb-4 text-body-sm print:hidden">
        <ol className="flex flex-wrap items-center gap-2 text-text-2">
          <li>
            <Link href="/">Adrian</Link>
          </li>
          <li aria-hidden="true">/</li>
          <li aria-current="page" className="break-all">{site}</li>
        </ol>
      </nav>

      {/* On paper the same header becomes the PDF's cover: the logo and "Website privacy
          report" appear above the site's name, the actions disappear, and the title block
          (date, pages, standard, who prepared it) appears below. Nothing is drawn twice. */}
      <header className="flex flex-col gap-6 md:flex-row md:items-end md:justify-between print:mb-10 print:block">
        <div className="min-w-0 space-y-2">
          <Lockup className="mb-6 hidden h-7 w-auto text-text print:block" />
          <p className="hidden text-body text-text-2 print:block">Website privacy report</p>
          <h1 className="text-title-1 break-words">{site}</h1>
          <p className="text-body-sm text-text-2 print:hidden">
            {scannedOn ? `Scanned ${scannedOn}. ` : ""}
            {blocked ? "No page could be read." : `${pages}.`}
          </p>
        </div>
        {/* A site we couldn't read has nothing to print or watch yet. */}
        {blocked ? null : (
          <ReportToolbar
            preparedBy={preparedBy}
            onPreparedByChange={setPreparedBy}
            onWatch={props.onWatch}
            watching={props.watching}
            watchError={props.watchError}
            onCheckAgain={props.onScanAgain}
            checkingAgain={props.scanningAgain}
            checkAgainMessage={props.scanAgainMessage}
          />
        )}
        <PrintCover
          scannedOn={scannedOn}
          pages={scan.score === null ? null : pagesRead(scan.pages_scanned, scan.pages_found)}
          preparedBy={preparedBy}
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
          {report.pages.length > 0 ? <PagesSection pages={report.pages} /> : null}
          <AboutThisReport disclaimer={report.disclaimer} appliesFrom={report.duties_apply_from} />
        </div>
      ) : (
        <ReportBody report={report} />
      )}
    </div>
  );
}

/**
 * The score, the findings and the rest. On screens 1100 px and wider this is two columns:
 * a rail on the left (the score object with "Fix these first", then an index of the
 * sections) and the findings on the right. The index, headed by the score in one line,
 * stays in view while you read and marks where you are. Only the index sticks, not the
 * whole rail: the score object alone is taller than many laptop windows, so a sticky rail
 * would hide the index inside its own scroll area. Narrower screens and paper get one
 * column in reading order; on paper the index is left out.
 */
function ReportBody({ report }: { report: ReportOut }) {
  const { scan } = report;
  const groups = groupFindings(report.findings);
  const sections = [
    { id: "problems", label: "Problems", count: groups.fail.length },
    { id: "review", label: "Needs your review", count: groups.needs_review.length },
    ...(groups.tip.length ? [{ id: "tips", label: "Tips", count: groups.tip.length }] : []),
    ...(groups.pass.length ? [{ id: "passed", label: "Passed", count: groups.pass.length }] : []),
    { id: "draft", label: "Draft privacy notice" },
    { id: "pages", label: "Pages we checked", count: report.pages.length },
  ];

  return (
    <div
      data-report-grid
      className="mt-10 grid gap-16 min-[1100px]:grid-cols-[minmax(21rem,26rem)_minmax(0,1fr)] min-[1100px]:gap-x-[clamp(3rem,5vw,6rem)] print:block"
    >
      {/* The rail: as tall as the findings column, so the index inside it can stick. */}
      <div className="min-w-0 space-y-10">
        <section id="score" aria-labelledby="score-heading" className="scroll-mt-8 space-y-4">
          {/* A finished scan can still be incomplete (robots.txt, a bot shield, the time
              limit): the worker explains why in plain words, above the score it affects. */}
          {scan.error ? (
            <Callout tone="info" role="note">
              {scan.error}
            </Callout>
          ) : null}
          <ReportScore report={report} />
          {report.checks_not_run.length > 0 ? (
            <Callout tone="warning">
              These checks didn&rsquo;t run on this scan, so the score leaves them out:{" "}
              {report.checks_not_run.map(checkTitle).join("; ")}. Check the site again to
              include them.
            </Callout>
          ) : null}
        </section>
        <SectionIndex sections={sections} score={scan.score} />
      </div>

      <div className="min-w-0 space-y-20 print:mt-16 print:space-y-16">
        <FindingSection id="problems" title="Problems" findings={groups.fail}
          empty={groups.needs_review.length > 0
            ? "No certain problems found. Check the items that need your review below."
            : "No certain problems found."} />
        <FindingSection id="review" title="Needs your review" findings={groups.needs_review}
          intro="We can't be sure about these from outside your site. Each one asks a yes/no question: if the answer is no, follow the fix."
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

type IndexEntry = { id: string; label: string; count?: number };

/** Which section is being read: the last one whose top has passed the upper third of the window. */
function useCurrentSection(ids: string[]): string | null {
  const [current, setCurrent] = useState<string | null>(null);
  const key = ids.join(",");
  useEffect(() => {
    if (!("IntersectionObserver" in window)) return;
    const elements = key.split(",").flatMap((id) => document.getElementById(id) ?? []);
    // The observer only says *when* a section crosses the band a third of the way down; on
    // each crossing we pick, by position, the last section whose top is above that line.
    // That also covers scrolling back up through a gap between sections.
    const observer = new IntersectionObserver(
      () => {
        const line = window.innerHeight / 3;
        const passed = elements.filter((el) => el.getBoundingClientRect().top <= line);
        setCurrent(passed.at(-1)?.id ?? null);
      },
      { rootMargin: "-33% 0px -66% 0px" },
    );
    elements.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, [key]);
  return current;
}

/** Whether the element with this id is on screen (assumed so until the browser says). */
function useInView(id: string): boolean {
  const [inView, setInView] = useState(true);
  useEffect(() => {
    const element = document.getElementById(id);
    // Without a way to tell (very old browsers), treat it as scrolled away: show the line.
    if (!element || !("IntersectionObserver" in window)) return setInView(false);
    const observer = new IntersectionObserver((entries) => setInView(entries.some((e) => e.isIntersecting)));
    observer.observe(element);
    return () => observer.disconnect();
  }, [id]);
  return inView;
}

/**
 * On wide screens, the index of the report's sections, with the one being read marked. It
 * sticks below the top of the window (scrolling on its own only if it ever outgrows it),
 * and starts with the score in one line, so the number stays in sight after the score
 * object has scrolled away.
 */
function SectionIndex({ sections, score }: { sections: IndexEntry[]; score: number | null }) {
  const current = useCurrentSection(sections.map((s) => s.id));
  const scoreInView = useInView("score");
  return (
    <nav
      data-report-rail
      aria-label="Report sections"
      className="sticky top-24 hidden max-h-[calc(100dvh-7rem)] overflow-y-auto overscroll-contain [scrollbar-width:thin] min-[1100px]:block print:hidden"
    >
      {score !== null ? (
        // Shown only once the score object has scrolled away (it would repeat it right
        // below otherwise). Its space is always kept, so the index never jumps.
        <a
          href="#score"
          aria-label={`Score ${score} out of 100: ${verdict(score)}`}
          aria-hidden={scoreInView || undefined}
          tabIndex={scoreInView ? -1 : undefined}
          className={`mb-4 flex items-baseline gap-3 border-b border-line pb-4 text-text no-underline transition-[opacity,translate] duration-(--dur-mid) ease-(--ease-out) hover:text-accent motion-reduce:transition-none ${
            scoreInView ? "invisible -translate-y-1 opacity-0" : "visible translate-y-0 opacity-100"
          }`}
        >
          <span className="text-title-2 tabular-nums">{score}</span>
          <span className="text-body-sm text-text-2">/ 100 &middot; {verdict(score)}</span>
        </a>
      ) : null}
      <ul className="space-y-0.5 border-l border-line">
        {sections.map((section) => {
          const here = section.id === current;
          return (
            <li key={section.id}>
              <a
                href={`#${section.id}`}
                aria-current={here ? "location" : undefined}
                className={`-ml-px flex items-baseline justify-between gap-4 border-l py-1.5 pr-2 pl-4 text-body-sm no-underline transition-colors duration-(--dur-fast) hover:border-text hover:text-text ${
                  here ? "border-accent font-semibold text-text" : "border-transparent text-text-2"
                }`}
              >
                {section.label}
                {section.count !== undefined ? (
                  <span className="font-normal text-text-2 tabular-nums">{section.count}</span>
                ) : null}
              </a>
            </li>
          );
        })}
      </ul>
    </nav>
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
        {props.intro ? <p className="max-w-[72ch] text-text-2">{props.intro}</p> : null}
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
            {/* The draft reads like a document: a comfortable line length on any screen. */}
            <div className="max-w-prose">
              <MarkdownText markdown={draft} />
            </div>
          </div>
        </>
      ) : (
        <EmptyState>
          No draft notice for this scan. The rest of the report is complete; check the site
          again later to get a draft.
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
          <li key={page.url} className="row-hover flex min-h-12 flex-wrap items-center justify-between gap-x-4 gap-y-1 py-1">
            <a href={page.url} className="font-mono text-body-sm break-all">
              {pagePath(page.url)}
            </a>
            {page.capture_error ? (
              <span className="inline-flex min-h-6 items-center rounded-full bg-warning-tint px-2.5 text-label text-warning">
                Couldn&rsquo;t be read
              </span>
            ) : page.screenshot_url ? (
              <a href={mediaUrl(page.screenshot_url)} target="_blank" rel="noopener" className={`${buttonClasses("quiet", "sm")} no-print`}>
                Screenshot
              </a>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
