/**
 * FindingItem: one card of the report: one problem, item to review, or tip.
 *
 * Big picture: a reader should get, top to bottom: how serious it is and how sure we are
 * (two separate tags), where it is, what is wrong; for a "needs review" item, the yes/no
 * question that settles it; how to fix it; the proof (a screenshot and the exact field,
 * request or quote we saw), folded away for review items; and the legal basis.
 *
 * One finding can stand for a form repeated across the site (M9 E1). Then its evidence
 * carries `pages` (up to 10 addresses) and `more_pages` (how many were left out), and the
 * proof lists those pages one per line instead of one card per page.
 *
 * The card's left edge repeats the certainty signal: a solid rule in the severity colour
 * for a proven problem, a dashed one for an item that needs review.
 */
import type { FindingOut } from "@/lib/api";
import { mediaUrl } from "@/lib/api";
import { pagePath, plural } from "@/lib/report";
import { CertaintyTag } from "./CertaintyTag";
import { Disclosure } from "./Disclosure";
import { SeverityTag } from "./SeverityTag";

// Evidence keys shown to people, with their labels. Others are internal and stay hidden.
const EVIDENCE_LABELS: Record<string, string> = {
  form_action: "Form sends to",
  request_url: "Request",
  company: "Company",
  category: "Type",
  field: "Field",
  label: "Field label",
  personal_fields: "Fields",
  missing_items: "Missing",
  quotes: "From your notice",
  wording_found: "Wording found",
  contact: "Contact found",
  seen_on: "Seen on",
  http_status: "HTTP status",
  trackers: "Trackers",
  reasoning: "Why we think so",
};

function evidenceRows(evidence: FindingOut["evidence"]): [string, string][] {
  return Object.entries(EVIDENCE_LABELS).flatMap(([key, label]) => {
    const value = evidence[key];
    if (value === undefined || value === null || value === "") return [];
    const text = Array.isArray(value) ? value.join("; ") : String(value);
    return text ? [[label, text] as [string, string]] : [];
  });
}

/** The left edge: solid for a proven problem, dashed for review, a hairline otherwise. */
function edgeStyle(finding: FindingOut) {
  const colour = `var(--color-${finding.severity})`;
  if (finding.result === "fail") return { background: colour };
  if (finding.result === "needs_review") {
    return { background: `repeating-linear-gradient(to bottom, ${colour} 0 6px, transparent 6px 10px)` };
  }
  return { background: "var(--color-line)" };
}

/** A small bold label over a block, e.g. "How to fix". */
function Labelled({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1">
      <p className="text-label text-text-2">{label}</p>
      <div>{children}</div>
    </div>
  );
}

/** The pages a repeated finding was seen on, as paths, plus how many more there were. */
function evidencePages(evidence: FindingOut["evidence"]): { paths: string[]; more: number } {
  const pages = evidence.pages;
  const paths = Array.isArray(pages)
    ? pages.flatMap((page) => (typeof page === "string" ? [pagePath(page) ?? page] : []))
    : [];
  const more = typeof evidence.more_pages === "number" && paths.length > 0 ? evidence.more_pages : 0;
  return { paths, more };
}

/** How many pieces of proof a finding has (rows, the page list, a screenshot). */
function evidenceCount(finding: FindingOut): number {
  const pages = evidencePages(finding.evidence);
  return evidenceRows(finding.evidence).length + (pages.paths.length > 0 ? 1 : 0) + (finding.screenshot_url ? 1 : 0);
}

function Evidence({ finding, path }: { finding: FindingOut; path: string | null }) {
  const rows = evidenceRows(finding.evidence);
  const pages = evidencePages(finding.evidence);
  const count = evidenceCount(finding);
  if (count === 0) return null;
  return (
    // A certain problem shows its proof straight away, so a report sent to a client
    // carries the evidence; review items keep it folded.
    <Disclosure label={`Evidence (${count})`} defaultOpen={finding.result === "fail"}>
      {/* Its own container: beside the text the labels sit over their values; with room
          (a full-width card), label and value share a row. */}
      <div className="print-urls space-y-4 @container">
        {finding.screenshot_url ? (
          <a href={mediaUrl(finding.screenshot_url)} target="_blank" rel="noopener" className="block w-fit">
            {/* eslint-disable-next-line @next/next/no-img-element -- served by our API */}
            <img
              src={mediaUrl(finding.screenshot_url)}
              alt={`Screenshot of ${path ?? "the page"}`}
              loading="lazy"
              className="max-h-64 w-auto max-w-full rounded-control border border-line"
            />
          </a>
        ) : null}
        {rows.length > 0 || pages.paths.length > 0 ? (
          <dl className="grid gap-x-6 gap-y-1 text-body-sm @min-[26rem]:grid-cols-[9rem_1fr] @min-[26rem]:gap-y-2">
            {rows.map(([label, value]) => (
              <div key={label} className="contents">
                <dt className="text-text-2">{label}</dt>
                <dd className="mb-2 break-words @min-[26rem]:mb-0">{value}</dd>
              </div>
            ))}
            {pages.paths.length > 0 ? (
              <div className="contents">
                <dt className="text-text-2">Found on</dt>
                <dd className="mb-2 @min-[26rem]:mb-0">
                  <ul className="space-y-0.5">
                    {pages.paths.map((pagePathText) => (
                      <li key={pagePathText} className="font-mono break-all">
                        {pagePathText}
                      </li>
                    ))}
                    {pages.more > 0 ? (
                      <li className="text-text-2">and {plural(pages.more, "more page")}</li>
                    ) : null}
                  </ul>
                </dd>
              </div>
            ) : null}
          </dl>
        ) : null}
      </div>
    </Disclosure>
  );
}

export function FindingItem({ finding }: { finding: FindingOut }) {
  const path = pagePath(finding.page_url);
  const tagged = finding.result === "fail" || finding.result === "needs_review";
  // The yes/no question already asks the reader to confirm, so the generic closing
  // sentence would only repeat it.
  const summary = finding.review_question
    ? finding.summary.replace(/\s*This needs a human to confirm\.\s*$/, "")
    : finding.summary;
  const hasProof = evidenceCount(finding) > 0;
  return (
    <article
      id={`finding-${finding.id}`}
      className="relative scroll-mt-8 space-y-4 overflow-hidden rounded-card border border-line bg-surface py-6 pr-6 pl-7 @container sm:pr-8 sm:pl-9"
    >
      <span aria-hidden="true" className="absolute inset-y-0 left-0 w-1" style={edgeStyle(finding)} />
      <header className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          {tagged ? <SeverityTag severity={finding.severity} /> : null}
          <CertaintyTag result={finding.result} />
          {path ? (
            <a href={finding.page_url ?? undefined} className="font-mono text-body-sm break-all text-text-2 hover:text-text">
              {path}
            </a>
          ) : (
            <span className="text-body-sm text-text-2">Whole site</span>
          )}
        </div>
        <h3 className="text-title-3">{finding.title}</h3>
      </header>

      {/* The claim on the left, the proof beside it when the card is wide enough (about
          800 px, so a two-column report on a big screen); otherwise one under the other.
          The text column stops at 72 characters either way. */}
      <div
        className={`grid gap-x-10 gap-y-4 ${
          hasProof ? "@min-[50rem]:grid-cols-[minmax(0,1fr)_minmax(16rem,20rem)]" : ""
        }`}
      >
        <div className="min-w-0 max-w-[72ch] space-y-4 text-pretty">
          <p>{summary}</p>

          {finding.review_question ? (
            <p className="rounded-control bg-accent-tint px-4 py-3">
              <span className="font-semibold">Question for you: </span>
              {finding.review_question}
            </p>
          ) : null}

          {finding.fix ? <Labelled label="How to fix">{finding.fix}</Labelled> : null}
        </div>

        {hasProof ? (
          <div className="min-w-0 @min-[50rem]:border-l @min-[50rem]:border-line @min-[50rem]:pl-8">
            <Evidence finding={finding} path={path} />
          </div>
        ) : null}
      </div>

      {finding.legal_basis ? (
        <p className="border-t border-line pt-3 text-body-sm text-text-2">
          <span className="font-semibold">Legal basis</span> {finding.legal_basis}
        </p>
      ) : null}
    </article>
  );
}
