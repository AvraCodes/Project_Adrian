/**
 * ReportView component tests (ADR-0025).
 *
 * Big picture: the report is what people read and hand to clients, so these pin down the
 * parts that build trust: the score with its deadline, the incomplete-scan note, the
 * "couldn't check this site" state, the AI draft's "not reviewed by a lawyer" warning, the
 * sections, certainty shown apart from severity, and Save as PDF with "Prepared by".
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { finding, report, scan } from "@/test/fixtures";
import { SCANNER_TOKEN } from "./BlockedReport";
import { PREPARED_BY_KEY } from "./ReportToolbar";
import { ReportView } from "./ReportView";

const blocked = {
  ...report,
  scan: {
    ...scan,
    score: null,
    pages_found: 0,
    pages_scanned: 0,
    error: "We couldn't load any page of this site. It may be down, very slow, or blocking automated visitors.",
  },
  findings: [],
  pages: [],
  score_deductions: [],
  notice_draft: null,
};

/** The score section (the rail's index repeats the number in one line on wide screens). */
function scoreSection(): HTMLElement {
  const section = document.getElementById("score");
  if (!section) throw new Error("score section missing");
  return section;
}

describe("ReportView", () => {
  it("shows the score with its verdict and the date the duties apply from", () => {
    render(<ReportView report={report} />);
    expect(within(scoreSection()).getByText("22")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Many serious gaps" })).toBeInTheDocument();
    expect(
      screen.getByText(/Most of these duties apply from May 2027\. Fixing them now/),
    ).toBeInTheDocument();
  });

  it("shows a partial-scan note as a callout above the score", () => {
    const note = "1 page was too slow or failed to load, so this report covers the other 5.";
    render(<ReportView report={{ ...report, scan: { ...scan, error: note } }} />);
    const callout = screen.getAllByRole("note").find((el) => el.textContent?.includes(note));
    if (!callout) throw new Error("partial-scan note missing");
    const score = within(scoreSection()).getByText("22");
    expect(callout.compareDocumentPosition(score) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("shows a calm 'couldn't check' state, the scanner's name and Check again for a blocked site", () => {
    const scanAgain = vi.fn();
    render(<ReportView report={blocked} onScanAgain={scanAgain} onWatch={() => {}} />);
    const heading = screen.getByRole("heading", { name: "We couldn’t check this site" });
    // Focus lands on the explanation, not on an empty page.
    expect(heading).toHaveFocus();
    expect(screen.getByText(/We couldn't load any page of this site/)).toBeInTheDocument();
    // Only the token is shown and copied, never a full user-agent string.
    expect(screen.getByText(SCANNER_TOKEN)).toBeInTheDocument();
    expect(SCANNER_TOKEN).toBe("AdrianBot");
    expect(screen.getByRole("button", { name: /Copy name/ })).toBeInTheDocument();
    // No score, no empty sections, nothing to print or watch.
    expect(screen.queryByText("/ 100")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /Problems/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save as PDF" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Watch this site/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    expect(scanAgain).toHaveBeenCalledOnce();
  });

  it("keeps the pages we tried on a blocked report", () => {
    const tried = { ...blocked, pages: report.pages.slice(1) };
    render(<ReportView report={tried} />);
    expect(screen.getByRole("heading", { name: "Pages we checked (1)" })).toBeInTheDocument();
  });

  it("says how many pages the score is based on, on screen and on the PDF cover", () => {
    render(<ReportView report={report} />);
    expect(screen.getByText("Score based on 6 of 6 pages")).toBeInTheDocument();
    expect(screen.getByText("Score based on", { selector: "dt" }).nextSibling).toHaveTextContent("6 of 6 pages");
  });

  it("lists every page a repeated form was found on, with a count of the rest", () => {
    const repeated = finding({
      id: 7,
      check_id: "C03",
      title: "Sign-up form collects data without a notice",
      evidence: {
        pages: ["https://bad-shop.example.in/", "https://bad-shop.example.in/contact?ref=nav"],
        more_pages: 3,
      },
    });
    render(<ReportView report={{ ...report, findings: [repeated] }} />);
    const card = document.getElementById("finding-7");
    if (!card) throw new Error("finding card missing");
    expect(within(card).getByText("Found on")).toBeInTheDocument();
    expect(within(card).getByText("/contact?ref=nav")).toBeInTheDocument();
    expect(within(card).getByText("and 3 more pages")).toBeInTheDocument();
  });

  it("warns that the AI draft was not reviewed by a lawyer, below the copy button", () => {
    render(<ReportView report={report} />);
    const section = screen.getByRole("region", { name: "Draft privacy notice" });
    const warning = within(section).getByText(/It has not been reviewed by a lawyer/);
    const copy = within(section).getByRole("button", { name: /Copy the draft/ });
    expect(copy.compareDocumentPosition(warning) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("shows no warning when there is no draft", () => {
    render(<ReportView report={{ ...report, notice_draft: null }} />);
    expect(screen.queryByText(/not been reviewed by a lawyer/)).not.toBeInTheDocument();
    expect(screen.getByText(/No draft notice for this scan/)).toBeInTheDocument();
  });

  it("sorts findings into problems, needs review and passed", () => {
    render(<ReportView report={report} />);
    expect(screen.getByRole("heading", { name: "Problems (1)" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Needs your review (1)" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Passed (1)" })).toBeInTheDocument();
  });

  it("tells a certain problem apart from one that needs review", () => {
    render(<ReportView report={report} />);
    const problem = document.getElementById("finding-1");
    const review = document.getElementById("finding-2");
    if (!problem || !review) throw new Error("finding cards missing");
    expect(within(problem).getByText("Problem")).toBeInTheDocument();
    expect(within(review).getByText("Needs review")).toBeInTheDocument();
    expect(within(review).getByText("Can children use this form?")).toBeInTheDocument();
  });

  it("marks pages that couldn't be read", () => {
    render(<ReportView report={report} />);
    expect(screen.getByText("Couldn’t be read")).toBeInTheDocument();
  });

  it("downloads a PDF through the print dialog, with the 'Prepared by' name on the cover", () => {
    const print = vi.spyOn(window, "print").mockImplementation(() => {});
    render(<ReportView report={report} />);

    fireEvent.change(screen.getByLabelText(/Prepared by/), { target: { value: "BrewWeb" } });
    fireEvent.click(screen.getByRole("button", { name: "Save as PDF" }));

    expect(print).toHaveBeenCalledOnce();
    expect(window.localStorage.getItem(PREPARED_BY_KEY)).toBe("BrewWeb");
    // The print cover's title block carries the name.
    expect(screen.getByText("Prepared by", { selector: "dt" }).nextSibling).toHaveTextContent("BrewWeb");
  });

  it("offers 'Watch this site' only when the page passes a handler", () => {
    const { rerender } = render(<ReportView report={report} />);
    expect(screen.queryByRole("button", { name: /Watch this site/ })).not.toBeInTheDocument();
    rerender(<ReportView report={report} onWatch={() => {}} watchError="Too many requests." />);
    expect(screen.getByRole("button", { name: /Watch this site/ })).toBeEnabled();
    expect(screen.getByRole("alert")).toHaveTextContent("Too many requests.");
  });

  it("keeps the score in the section index, which marks no section until one is read", () => {
    render(<ReportView report={report} />);
    const index = screen.getByRole("navigation", { name: "Report sections" });
    expect(within(index).getByRole("link", { name: "Score 22 out of 100: Many serious gaps" })).toHaveAttribute("href", "#score");
    expect(within(index).getByRole("link", { name: /Problems/ })).not.toHaveAttribute("aria-current");
  });

  it("says Security checks are coming later", () => {
    render(<ReportView report={report} />);
    const modules = screen.getByRole("list", { name: "Checks in this report" });
    expect(within(modules).getByText("Coming later")).toBeInTheDocument();
  });
});
