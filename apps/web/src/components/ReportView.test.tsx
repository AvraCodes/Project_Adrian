/**
 * ReportView component tests (ADR-0025).
 *
 * Big picture: the report is what people read and hand to clients, so these pin down the
 * parts that build trust: the score with its deadline, the incomplete-scan note, the AI
 * draft's "not reviewed by a lawyer" warning, the sections, and Save as PDF.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { report, scan } from "@/test/fixtures";
import { ReportView } from "./ReportView";
import { PREPARED_BY_KEY } from "./SaveAsPdf";

describe("ReportView", () => {
  it("shows the score with the date the duties apply from", () => {
    render(<ReportView report={report} />);
    expect(screen.getByText("22")).toBeInTheDocument();
    expect(
      screen.getByText(/Most of these duties apply from 14 May 2027\. Fixing them now/),
    ).toBeInTheDocument();
  });

  it("puts the incomplete-scan note at the top when the worker wrote one", () => {
    const note = "1 page was too slow or failed to load, so this report covers the other 5.";
    render(<ReportView report={{ ...report, scan: { ...scan, error: note } }} />);
    expect(screen.getByText(note)).toHaveAttribute("role", "note");
  });

  it("warns that the AI draft was not reviewed by a lawyer, above the copy button", () => {
    render(<ReportView report={report} />);
    const section = screen.getByRole("region", { name: "Draft privacy notice" });
    const warning = within(section).getByText(/It has not been reviewed by a lawyer/);
    const copy = within(section).getByRole("button", { name: "Copy the draft" });
    expect(copy.compareDocumentPosition(warning) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("shows no warning when there is no draft", () => {
    render(<ReportView report={{ ...report, notice_draft: null }} />);
    expect(screen.queryByText(/not been reviewed by a lawyer/)).not.toBeInTheDocument();
    expect(screen.getByText(/No draft this time/)).toBeInTheDocument();
  });

  it("sorts findings into problems, needs review and passed", () => {
    render(<ReportView report={report} />);
    expect(screen.getByRole("heading", { name: "Problems (1)" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Needs your review (1)" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Passed (1)" })).toBeInTheDocument();
  });

  it("marks pages that couldn't be read", () => {
    render(<ReportView report={report} />);
    expect(screen.getByText("couldn’t be read")).toBeInTheDocument();
  });

  it("saves as PDF through the print dialog, with the 'Prepared by' name remembered", () => {
    const print = vi.spyOn(window, "print").mockImplementation(() => {});
    render(<ReportView report={report} />);

    fireEvent.change(screen.getByLabelText(/Prepared by/), { target: { value: "BrewWeb" } });
    fireEvent.click(screen.getByRole("button", { name: "Save as PDF" }));

    expect(print).toHaveBeenCalledOnce();
    expect(window.localStorage.getItem(PREPARED_BY_KEY)).toBe("BrewWeb");
    expect(screen.getByText("Prepared by BrewWeb")).toBeInTheDocument();
  });

  it("offers 'Watch this site' only when the page passes a handler", () => {
    const { rerender } = render(<ReportView report={report} />);
    expect(screen.queryByRole("button", { name: /Watch this site/ })).not.toBeInTheDocument();
    rerender(<ReportView report={report} onWatch={() => {}} watchError="Too many requests." />);
    expect(screen.getByRole("button", { name: /Watch this site/ })).toBeEnabled();
    expect(screen.getByRole("alert")).toHaveTextContent("Too many requests.");
  });
});
