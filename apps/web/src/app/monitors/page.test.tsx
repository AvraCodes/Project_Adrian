/**
 * Watched sites page (ADR-0023): lists the monitors saved in this browser with each
 * one's state, and can remove one from the list.
 */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "@/lib/api";
import { rememberWatched, watchedSites } from "@/lib/watched";
import { monitor, scan } from "@/test/fixtures";
import WatchedSitesPage from "./page";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  getMonitor: vi.fn(),
}));
const getMonitor = vi.mocked(api.getMonitor);

async function renderPage() {
  await act(async () => {
    render(<WatchedSitesPage />);
  });
}

describe("WatchedSitesPage", () => {
  beforeEach(() => getMonitor.mockReset());

  it("says how to start when nothing is watched", async () => {
    await renderPage();
    expect(screen.getByText(/No watched sites yet/)).toBeInTheDocument();
  });

  it("lists each saved monitor with its latest score and state", async () => {
    rememberWatched({ monitorId: monitor.id, origin: monitor.origin });
    rememberWatched({ monitorId: "gone", origin: "https://old.example.in" });
    getMonitor.mockImplementation(async (id) =>
      id === monitor.id
        ? { ok: true, data: { ...monitor, verified: true }, status: 200 }
        : { ok: false, message: "Monitor not found.", status: 404 },
    );

    await renderPage();

    expect(screen.getByRole("link", { name: "bad-shop.example.in" })).toHaveAttribute(
      "href",
      `/monitors/${monitor.id}`,
    );
    expect(
      screen.getByText(`Latest score ${scan.score} / 100, based on 6 of 6 pages. Verified, re-scanned automatically.`),
    ).toBeInTheDocument();
    expect(screen.getByText("Monitor not found.")).toBeInTheDocument();
  });

  it("flags a site whose verification was lost", async () => {
    rememberWatched({ monitorId: monitor.id, origin: monitor.origin });
    getMonitor.mockResolvedValue({
      ok: true,
      data: { ...monitor, verification_lost_at: "2026-12-01T10:00:00Z" },
      status: 200,
    });
    await renderPage();
    expect(screen.getByText(/Verification lost: re-scans paused\./)).toBeInTheDocument();
  });

  it("removes a site from this browser's list", async () => {
    rememberWatched({ monitorId: monitor.id, origin: monitor.origin });
    getMonitor.mockResolvedValue({ ok: true, data: monitor, status: 200 });
    await renderPage();

    fireEvent.click(screen.getByRole("button", { name: "Remove from this list" }));

    expect(watchedSites()).toEqual([]);
    expect(screen.getByText(/No watched sites yet/)).toBeInTheDocument();
  });
});
