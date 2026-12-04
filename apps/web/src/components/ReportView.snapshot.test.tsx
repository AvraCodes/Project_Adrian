/**
 * Report regression snapshot (frontend round 2 plan §1 row 1, §7).
 *
 * Big picture: the round-2 layout work moves the report into two columns with a sticky
 * rail. Moving boxes must not lose or reorder anything a reader relies on, so this test
 * renders a full report and records three things in a snapshot taken BEFORE that change:
 * the outline (every heading, in order, with its level), how many finding cards there are,
 * and every evidence row (label and value) inside them. A layout PR must keep this
 * snapshot passing unchanged; a PR that changes it on purpose says why.
 */
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { ReportOut } from "@/lib/api";
import { finding, report, scan } from "@/test/fixtures";
import { ReportView } from "./ReportView";

const SITE = "https://bad-shop.example.in";

// A report with one of everything: a proven problem with evidence on several pages, items
// that need review (one with its proof folded), a tip, passes and an unreadable page.
const fullReport: ReportOut = {
  ...report,
  scan: { ...scan, pages_found: 8, pages_scanned: 7, score: 41 },
  findings: [
    finding({
      id: 11,
      check_id: "C03",
      result: "fail",
      severity: "critical",
      title: "Sign-up form collects data without a notice",
      summary: "The newsletter form asks for a name and email with no link to the privacy notice.",
      fix: "Add a short notice next to the form that links to your privacy notice.",
      page_url: `${SITE}/newsletter`,
      evidence: {
        form_action: `${SITE}/subscribe`,
        personal_fields: ["name", "email"],
        pages: [`${SITE}/newsletter`, `${SITE}/`, `${SITE}/blog?ref=nav`],
        more_pages: 2,
      },
      fingerprint: "c03-newsletter",
    }),
    finding({
      id: 12,
      check_id: "C04",
      result: "fail",
      severity: "high",
      title: "A consent box is ticked before the visitor chooses",
      summary: "The marketing box on the checkout form is ticked when the page loads.",
      fix: "Leave the box unticked so the visitor chooses.",
      page_url: `${SITE}/checkout`,
      evidence: { field: "marketing_opt_in", label: "Send me offers" },
      fingerprint: "c04-checkout",
    }),
    finding({
      id: 13,
      check_id: "C05",
      result: "needs_review",
      severity: "high",
      title: "An advertising tracker loads before the visitor chooses",
      summary: "Meta Pixel loaded before the cookie banner was answered.",
      review_question: "Does this tracker only run after the visitor agrees?",
      page_url: `${SITE}/`,
      evidence: { trackers: ["Meta Pixel"], request_url: "https://connect.facebook.net/en_US/fbevents.js" },
      fingerprint: "c05-meta",
    }),
    finding({
      id: 14,
      check_id: "C13",
      result: "needs_review",
      severity: "low",
      title: "Privacy notice is in English only",
      summary: "We found the notice in English only.",
      review_question: "Do many of your visitors read another Indian language?",
      page_url: `${SITE}/privacy`,
      evidence: {},
      fingerprint: "c13",
    }),
    finding({
      id: 15,
      check_id: "C11",
      result: "tip",
      severity: "low",
      title: "Turn on HSTS",
      summary: "The site works over HTTPS but doesn't tell browsers to always use it.",
      page_url: null,
      evidence: { http_status: 200 },
      fingerprint: "c11-hsts",
    }),
    finding({ id: 16, check_id: "C08", result: "pass", severity: "medium", title: "Grievance contact is published", fingerprint: "c08" }),
    finding({ id: 17, check_id: "C01", result: "pass", severity: "high", title: "Privacy notice is published", fingerprint: "c01" }),
  ],
  score_deductions: [
    { check_id: "C03", title: "Sign-up form collects data without a notice", result: "fail", points: 30, pages: 5 },
    { check_id: "C04", title: "A consent box is ticked before the visitor chooses", result: "fail", points: 15, pages: 1 },
    { check_id: "C05", title: "An advertising tracker loads before the visitor chooses", result: "needs_review", points: 10, pages: 1 },
    { check_id: "C13", title: "Privacy notice is in English only", result: "needs_review", points: 4, pages: 1 },
  ],
};

/** A cell's text; a list inside it is written one item after another, split by " | ". */
function cellText(cell: Element | null): string {
  if (!cell) return "";
  const items = [...cell.querySelectorAll("li")];
  const text = items.length ? items.map((li) => li.textContent ?? "").join(" | ") : (cell.textContent ?? "");
  return text.replace(/\s+/g, " ").trim();
}

/** The parts of the rendered report a layout change must not disturb. */
function outline(container: HTMLElement) {
  const headings = [...container.querySelectorAll("h1, h2, h3, h4")].map(
    (h) => `${h.tagName.toLowerCase()} ${h.textContent?.replace(/\s+/g, " ").trim()}`,
  );
  const cards = [...container.querySelectorAll("article[id^='finding-']")];
  const evidenceRows = cards.flatMap((card) =>
    [...card.querySelectorAll("dl > div")].map(
      (row) =>
        `${card.id}: ${row.querySelector("dt")?.textContent} = ${cellText(row.querySelector("dd"))}`,
    ),
  );
  return { headings, findingCount: cards.length, evidenceRows };
}

describe("report regression snapshot", () => {
  it("keeps the report's headings, finding cards and evidence rows", () => {
    const { container } = render(<ReportView report={fullReport} />);
    expect(outline(container)).toMatchSnapshot();
  });
});
