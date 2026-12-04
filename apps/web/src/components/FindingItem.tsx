/**
 * FindingItem: one row of the report, one problem (or tip, or pass).
 *
 * Big picture: a reader should get, top to bottom: what is wrong and where; for a "needs
 * review" item, the yes/no question that settles it; how to fix it; and the proof (a
 * screenshot and the exact field, request or quote we saw), folded away until wanted.
 * A coloured rule on the left carries the severity; the badge says it in words.
 */
import type { FindingOut } from "@/lib/api";
import { mediaUrl } from "@/lib/api";
import { pagePath, type Severity } from "@/lib/report";
import { SeverityBadge } from "./SeverityBadge";

const RULE: Record<Severity, string> = {
  critical: "border-l-critical",
  high: "border-l-high",
  medium: "border-l-medium",
  low: "border-l-low",
};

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

export function FindingItem({ finding }: { finding: FindingOut }) {
  const path = pagePath(finding.page_url);
  const rows = evidenceRows(finding.evidence);
  const showSeverity = finding.result === "fail" || finding.result === "needs_review";
  return (
    <article
      id={`finding-${finding.id}`}
      className={`scroll-mt-6 space-y-3 border-l-4 bg-surface py-4 pl-4 pr-4 sm:pl-5 ${
        showSeverity ? RULE[finding.severity] : "border-l-line"
      } border-y border-r border-y-line border-r-line rounded-r-control`}
    >
      <header className="space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          {showSeverity ? <SeverityBadge severity={finding.severity} /> : null}
          {path ? (
            <a href={finding.page_url ?? undefined} className="font-mono text-body-sm break-all">
              {path}
            </a>
          ) : (
            <span className="text-body-sm text-text-2">Whole site</span>
          )}
        </div>
        <h3 className="text-title-3">{finding.title}</h3>
      </header>

      {/* The yes/no question below already asks the reader to confirm, so the generic
          "This needs a human to confirm." would only repeat it. */}
      <p className="leading-relaxed">
        {finding.review_question
          ? finding.summary.replace(/\s*This needs a human to confirm\.\s*$/, "")
          : finding.summary}
      </p>

      {finding.review_question ? (
        <p className="rounded-control bg-bg-alt px-3 py-2 leading-relaxed">
          <span className="font-medium">Question for you: </span>
          {finding.review_question}
        </p>
      ) : null}

      {finding.fix ? (
        <div>
          <h4 className="font-medium">How to fix</h4>
          <p className="leading-relaxed">{finding.fix}</p>
        </div>
      ) : null}

      {rows.length > 0 || finding.screenshot_url ? (
        // A certain problem shows its proof straight away, so a report sent to a client
        // carries the evidence; other results keep it folded.
        <details className="group" open={finding.result === "fail"}>
          <summary className="cursor-pointer text-body-sm font-medium text-accent">
            What we saw
          </summary>
          <div className="mt-3 space-y-3">
            {finding.screenshot_url ? (
              <a href={mediaUrl(finding.screenshot_url)} className="block w-fit">
                {/* eslint-disable-next-line @next/next/no-img-element -- served by our API */}
                <img
                  src={mediaUrl(finding.screenshot_url)}
                  alt={`Screenshot of ${path ?? "the page"}`}
                  loading="lazy"
                  className="max-h-64 w-auto rounded-control border border-line"
                />
              </a>
            ) : null}
            {rows.length > 0 ? (
              <dl className="grid gap-x-4 gap-y-1 text-body-sm sm:grid-cols-[10rem_1fr]">
                {rows.map(([label, value]) => (
                  <div key={label} className="contents">
                    <dt className="text-text-2">{label}</dt>
                    <dd className="break-words">{value}</dd>
                  </div>
                ))}
              </dl>
            ) : null}
          </div>
        </details>
      ) : null}

      {finding.legal_basis ? (
        <p className="text-body-sm text-text-2">Legal basis: {finding.legal_basis}</p>
      ) : null}
    </article>
  );
}
