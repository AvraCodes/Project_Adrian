/**
 * Report logic: turns the API's report into what the report page shows.
 *
 * Big picture: the API sends findings, score deductions and pages. This file decides the
 * plain things a reader needs first: a one-line verdict for the score, which problems to
 * fix first, how findings are grouped, and the words for severities and results. It has
 * no React in it, so the rules stay easy to read and change in one place.
 */
import type { DeductionOut, FindingOut, ReportOut } from "./api";

export type Severity = FindingOut["severity"];
export type Result = FindingOut["result"];

export const SEVERITY_LABEL: Record<Severity, string> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  low: "Low",
};

// Severity order for sorting: most serious first.
const SEVERITY_RANK: Record<Severity, number> = { critical: 0, high: 1, medium: 2, low: 3 };

/** A short headline for the score, so a number never stands alone ("Some gaps to fix"). */
export function verdict(score: number | null): string {
  if (score === null) return "No score for this scan";
  if (score >= 90) return "Few gaps found";
  if (score >= 70) return "Some gaps to fix";
  if (score >= 40) return "Serious gaps";
  return "Many serious gaps";
}

/**
 * The colour family a score is drawn in, on the same steps as its verdict: green for few
 * gaps, then amber, orange and red. Names a token (--color-pass, --color-medium, …).
 */
export type ScoreBand = "pass" | "medium" | "high" | "critical";
export function scoreBand(score: number): ScoreBand {
  if (score >= 90) return "pass";
  if (score >= 70) return "medium";
  if (score >= 40) return "high";
  return "critical";
}

/** "1 page" or "21 pages": a count with the right plural. */
export function plural(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`;
}

/** "21 of 24 pages": the pages a score is based on (M9 plan §11: shown with every score). */
export function pagesRead(scanned: number, found: number): string {
  return `${scanned} of ${plural(found, "page")}`;
}

/** "21 of 24 pages checked" for the report's meta line. */
export function pagesChecked(scanned: number, found: number): string {
  return `${pagesRead(scanned, found)} checked`;
}

/**
 * A scan that finished without reading any page (the site was down, too slow, or blocked
 * our scanner): there is no score, and the worker's note says why. The report shows a calm
 * "we couldn't check this site" state instead of an empty report.
 */
export function isBlocked(scan: ReportOut["scan"]): boolean {
  return scan.status === "done" && scan.score === null && Boolean(scan.error);
}

/** Findings in reading order within a group: most severe first, then by check id. */
function bySeverity(a: FindingOut, b: FindingOut): number {
  return SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity] || a.check_id.localeCompare(b.check_id);
}

export type FindingGroups = Record<Result, FindingOut[]>;

/** Findings split by result: problems, things to review, tips, and what passed. */
export function groupFindings(findings: FindingOut[]): FindingGroups {
  const groups: FindingGroups = { fail: [], needs_review: [], tip: [], pass: [] };
  for (const finding of findings) groups[finding.result].push(finding);
  for (const list of Object.values(groups)) list.sort(bySeverity);
  return groups;
}

/** The severity a deduction is drawn in: the most serious of that check's findings. */
export function deductionSeverity(deduction: DeductionOut, findings: FindingOut[]): Severity {
  const matching = findings.filter(
    (f) => f.check_id === deduction.check_id && f.result === deduction.result,
  );
  return matching.sort(bySeverity)[0]?.severity ?? "low";
}

/**
 * The deductions in priority order: most points first; on a tie, the more severe check
 * first, then a certain problem before one that needs review.
 */
export function byPriority(report: ReportOut): DeductionOut[] {
  return [...report.score_deductions].sort(
    (a, b) =>
      b.points - a.points ||
      SEVERITY_RANK[deductionSeverity(a, report.findings)] -
        SEVERITY_RANK[deductionSeverity(b, report.findings)] ||
      (a.result === "fail" ? 0 : 1) - (b.result === "fail" ? 0 : 1),
  );
}

/** The deductions that cost the most points: what to fix first (at most `count`). */
export function fixFirst(report: ReportOut, count = 3): DeductionOut[] {
  return byPriority(report).slice(0, count);
}

/** The first finding behind a deduction (its card is where "Fix these first" links to). */
export function findingFor(deduction: DeductionOut, findings: FindingOut[]): FindingOut | undefined {
  return findings
    .filter((f) => f.check_id === deduction.check_id && f.result === deduction.result)
    .sort(bySeverity)[0];
}

/** "-15" or "-7.5": a deduction as people read it. */
export function formatPoints(points: number): string {
  return `−${Number.isInteger(points) ? points : points.toFixed(1)}`;
}

/** The part of a URL a reader needs on a report: the path ("/signup.html"), or "/" . */
export function pagePath(url: string | null): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    return `${parsed.pathname}${parsed.search}` || "/";
  } catch {
    return url;
  }
}

/** The site's host without "www." ("shop.example.in"), for headings. */
export function siteName(origin: string): string {
  try {
    return new URL(origin).host.replace(/^www\./, "");
  } catch {
    return origin;
  }
}

/** "3 December 2026": a date written out, for a report someone may print. */
export function readableDate(iso: string | null): string {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}
