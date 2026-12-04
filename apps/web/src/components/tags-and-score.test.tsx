/**
 * Tests for the report's small signals (ADR-0025, plan §7): severity and certainty tags
 * never rely on colour alone, the score bar has a text version listing every deduction, and
 * the score ring fills to the score in its band's colour while the number stays real text.
 */
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CertaintyTag } from "./CertaintyTag";
import { scoreBand } from "@/lib/report";
import { ScoreBar, segmentWidths } from "./ScoreBar";
import { ScoreRing } from "./ScoreRing";
import { SeverityTag } from "./SeverityTag";

const segments = [
  { deduction: { check_id: "C05", title: "Trackers load before consent", result: "fail" as const, points: 20, pages: 1 }, severity: "critical" as const },
  { deduction: { check_id: "C09", title: "Children's data", result: "needs_review" as const, points: 5, pages: 1 }, severity: "high" as const },
];

describe("SeverityTag", () => {
  it("says the level in words, with a shape beside it", () => {
    const { container } = render(<SeverityTag severity="high" />);
    expect(screen.getByText("High")).toBeInTheDocument();
    expect(container.querySelector("svg[aria-hidden='true'] path")).not.toBeNull();
  });
});

describe("CertaintyTag", () => {
  it("names a proven problem and a review item differently, with solid and dashed outlines", () => {
    const { rerender } = render(<CertaintyTag result="fail" />);
    expect(screen.getByText("Problem")).toHaveClass("border-solid");
    rerender(<CertaintyTag result="needs_review" />);
    expect(screen.getByText("Needs review")).toHaveClass("border-dashed");
  });

  it("shows nothing for passes and tips", () => {
    const { container } = render(<CertaintyTag result="pass" />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("ScoreBar", () => {
  it("lists every deduction in a table for screen readers", () => {
    render(<ScoreBar score={75} segments={segments} />);
    const table = screen.getByRole("table", { name: /How the score of 75 out of 100 adds up/ });
    expect(within(table).getByText("Trackers load before consent")).toBeInTheDocument();
    expect(within(table).getByText("Needs review")).toBeInTheDocument();
    expect(within(table).getByText("−20")).toBeInTheDocument();
  });

  it("fills exactly the points the score didn't keep", () => {
    expect(segmentWidths(75, segments)).toEqual([20, 5]);
    // More than 100 points lost: the losses shrink to fit the bar.
    const widths = segmentWidths(0, [segments[0]!, segments[0]!, segments[0]!, segments[0]!, segments[0]!, segments[0]!]);
    expect(widths.reduce((a, b) => a + b, 0)).toBeCloseTo(100);
  });
});

describe("ScoreRing", () => {
  it("uses the same steps as the verdict for its colour", () => {
    expect([95, 90, 89, 70, 69, 40, 39, 0].map(scoreBand)).toEqual([
      "pass", "pass", "medium", "medium", "high", "high", "critical", "critical",
    ]);
  });

  it("fills to the score and reads as a number out of 100", () => {
    const { container } = render(<ScoreRing score={41} band="high" />);
    const ring = container.querySelector("circle.score-ring");
    expect(ring).toHaveAttribute("stroke-dasharray", "41 100");
    expect(ring).toHaveClass("stroke-high");
    expect(screen.getByText("41")).toBeInTheDocument();
    expect(screen.getByText("out of 100")).toHaveClass("sr-only");
  });
});
