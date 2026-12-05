/**
 * ReportScore: the top of a report: the score object with "Fix these first" inside it.
 *
 * Big picture: turns a report into the score, its one-word verdict, the deadline line, the
 * score bar's segments (most costly first) and the three deductions to fix first, each with
 * its severity, certainty and where it was found. When a scan has no score, a plain note
 * says why instead. The report page links each row to its finding card; the home page shows
 * the same block with sample data and no links.
 */
import type { ReportOut } from "@/lib/api";
import {
  byPriority,
  deductionSeverity,
  findingFor,
  fixFirst,
  formatPoints,
  pagePath,
  pagesRead,
  type Severity,
  verdict,
} from "@/lib/report";
import { Callout } from "./Callout";
import { CertaintyTag } from "./CertaintyTag";
import { ScoreObject } from "./ScoreObject";
import { SeverityTag } from "./SeverityTag";

// A red score without its deadline alarms people: most duties are not in force yet.
function deadline(appliesFrom: string): string {
  return `Most of these duties apply from ${appliesFrom}. Fixing them now gives you time to do it properly.`;
}

/** The score object, or a plain note when there is no score to show. */
export function ReportScore({ report, sample = false }: { report: ReportOut; sample?: boolean }) {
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
      basis={`Score based on ${pagesRead(scan.pages_scanned, scan.pages_found)}`}
      segments={segments}
      headingId={sample ? undefined : "score-heading"}
      verdictAs={sample ? "p" : "h2"}
    >
      <FixFirst report={report} linkFindings={!sample} />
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
function FixFirst({ report, linkFindings }: { report: ReportOut; linkFindings: boolean }) {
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
                {card && linkFindings ? (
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
                    <span className="font-mono break-all">{where}</span>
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
