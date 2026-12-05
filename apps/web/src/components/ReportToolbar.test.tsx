/**
 * ReportToolbar: "Check again" appears only when the page passes a handler, calls it,
 * shows that it is starting, and shows the reason when a recheck couldn't start.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ReportToolbar } from "./ReportToolbar";

describe("ReportToolbar", () => {
  it("starts a recheck", () => {
    const onCheckAgain = vi.fn();
    render(<ReportToolbar preparedBy="" onPreparedByChange={vi.fn()} onCheckAgain={onCheckAgain} />);
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    expect(onCheckAgain).toHaveBeenCalledOnce();
  });

  it("shows it is starting, and why it didn't", () => {
    const { rerender } = render(
      <ReportToolbar preparedBy="" onPreparedByChange={vi.fn()} onCheckAgain={vi.fn()} checkingAgain />,
    );
    expect(screen.getByRole("button", { name: "Starting…" })).toBeDisabled();
    rerender(
      <ReportToolbar preparedBy="" onPreparedByChange={vi.fn()} onCheckAgain={vi.fn()} checkAgainMessage="Try again in about 15 minutes." />,
    );
    expect(screen.getByRole("status")).toHaveTextContent("Try again in about 15 minutes.");
  });

  it("has no recheck button without a handler", () => {
    render(<ReportToolbar preparedBy="" onPreparedByChange={vi.fn()} />);
    expect(screen.queryByRole("button", { name: "Check again" })).not.toBeInTheDocument();
  });
});
