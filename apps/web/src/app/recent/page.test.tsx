/**
 * Recent scans page tests (ADR-0025): lists what this browser scanned, removes one entry,
 * clears the list only after a second click, invites a first scan when empty, and
 * "Check again" starts a fresh scan of that site (or says why it couldn't).
 */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import * as api from "@/lib/api";
import { rememberScan } from "@/lib/recent";
import RecentScansPage from "./page";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  createScan: vi.fn(),
}));
const createScan = vi.mocked(api.createScan);

const startedAt = new Date().toISOString();

function seed() {
  rememberScan({ scanId: "s1", origin: "https://outbox.vc", startedAt, score: 96, status: "done" });
  rememberScan({ scanId: "s2", origin: "https://www.example.com", startedAt, score: null, status: "failed" });
}

describe("Recent scans page", () => {
  it("lists each site with a link to its report and its score or state", async () => {
    seed();
    render(<RecentScansPage />);
    expect(await screen.findByRole("link", { name: "outbox.vc" })).toHaveAttribute("href", "/scan/s1");
    expect(screen.getByText("96")).toBeInTheDocument();
    expect(screen.getByText("Couldn't finish")).toBeInTheDocument();
    expect(screen.getByText(/Saved in this browser only/)).toBeInTheDocument();
  });

  it("removes one site", async () => {
    seed();
    render(<RecentScansPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Remove outbox.vc from this list" }));
    expect(screen.queryByRole("link", { name: "outbox.vc" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "example.com" })).toBeInTheDocument();
  });

  it("clears the list only after confirming", async () => {
    seed();
    render(<RecentScansPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Clear this list" }));
    expect(screen.getByText("Remove all 2 sites from this list?")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear the list" }));
    expect(screen.getByText(/No scans in this browser yet/)).toBeInTheDocument();
  });

  it("invites a first scan when the list is empty", async () => {
    render(<RecentScansPage />);
    expect(await screen.findByRole("link", { name: "Check a site" })).toHaveAttribute("href", "/");
  });

  it("checks a site again and opens the new scan", async () => {
    seed();
    createScan.mockResolvedValueOnce({ ok: true, status: 201, data: { id: "s9" } as api.ScanOut });
    render(<RecentScansPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Check outbox.vc again" }));
    expect(createScan).toHaveBeenCalledWith("https://outbox.vc");
    await waitFor(() => expect(push).toHaveBeenCalledWith("/scan/s9"));
  });

  it("says why a recheck didn't start", async () => {
    seed();
    createScan.mockResolvedValueOnce({ ok: false, status: 422, message: "We couldn't reach this website." });
    render(<RecentScansPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Check outbox.vc again" }));
    expect(await screen.findByText("We couldn't reach this website.")).toBeInTheDocument();
  });
});
