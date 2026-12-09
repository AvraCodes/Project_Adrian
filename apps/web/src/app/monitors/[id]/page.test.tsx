/**
 * Monitor page tests (ADR-0025).
 *
 * Big picture: the page loads a monitor and its "what changed" comparison from the API.
 * We replace the API helpers with recorded answers and check what an owner sees: the
 * verification steps (including Shopify and WordPress), the comparison with its "not
 * checked this time" list, and a retry when the comparison fails.
 */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { Suspense } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "@/lib/api";
import { watchedSites } from "@/lib/watched";
import { diff, monitor } from "@/test/fixtures";
import MonitorPage from "./page";

// One shared push mock, so a test can see where the page sent the visitor.
const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  getMonitor: vi.fn(),
  getDiff: vi.fn(),
  scanMonitorNow: vi.fn(),
}));

const getMonitor = vi.mocked(api.getMonitor);
const getDiff = vi.mocked(api.getDiff);
const scanMonitorNow = vi.mocked(api.scanMonitorNow);

async function renderPage() {
  const params = Promise.resolve({ id: monitor.id });
  await act(async () => {
    render(
      <Suspense fallback={null}>
        <MonitorPage params={params} />
      </Suspense>,
    );
  });
}

describe("MonitorPage", () => {
  beforeEach(() => {
    getMonitor.mockReset();
    getDiff.mockReset();
    scanMonitorNow.mockReset();
    push.mockReset();
  });

  it("shows how to verify, with steps for Shopify and WordPress", async () => {
    getMonitor.mockResolvedValue({ ok: true, data: monitor, status: 200 });
    getDiff.mockResolvedValue({ ok: false, message: "Need two scans.", status: 409 });

    await renderPage();

    expect(screen.getByRole("heading", { name: "Prove you run this site" })).toBeInTheDocument();
    expect(screen.getByText(monitor.verification.meta_tag)).toBeInTheDocument();
    expect(screen.getByText("On Shopify")).toBeInTheDocument();
    expect(screen.getByText("layout/theme.liquid")).toBeInTheDocument();
    expect(screen.getByText("On WordPress")).toBeInTheDocument();
    // 409 just means "not two scans yet": no error, a friendly placeholder.
    expect(screen.getByText(/After the next scan of this site/)).toBeInTheDocument();
    // Opening a monitor adds it to this browser's watched-sites list.
    expect(watchedSites()).toEqual([{ monitorId: monitor.id, origin: monitor.origin }]);
  });

  it("lists new, fixed and not-rechecked issues for a verified site", async () => {
    const verified = { ...monitor, verified: true, verified_at: "2026-11-20T10:00:00Z" };
    getMonitor.mockResolvedValue({ ok: true, data: verified, status: 200 });
    getDiff.mockResolvedValue({ ok: true, data: diff, status: 200 });

    await renderPage();

    expect(screen.queryByText("On Shopify")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "New issues (1)" })).toBeInTheDocument();
    expect(screen.getByText("Notice link missing from the footer")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Not checked this time (1)" })).toBeInTheDocument();
    expect(screen.getByText("Form collects data without a notice")).toBeInTheDocument();
  });

  it("starts a fresh scan from the monitor and follows it", async () => {
    const verified = { ...monitor, verified: true, verified_at: "2026-11-20T10:00:00Z" };
    getMonitor.mockResolvedValue({ ok: true, data: verified, status: 200 });
    getDiff.mockResolvedValue({ ok: true, data: diff, status: 200 });
    const scan = { ...diff.to_scan, id: "scan-fresh" };
    scanMonitorNow.mockResolvedValue({ ok: true, data: scan, status: 201 });

    await renderPage();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Scan now" }));
    });

    expect(scanMonitorNow).toHaveBeenCalledWith(monitor.id);
    expect(push).toHaveBeenCalledWith("/scan/scan-fresh");
  });

  it("offers a retry when the comparison fails for another reason", async () => {
    getMonitor.mockResolvedValue({ ok: true, data: monitor, status: 200 });
    getDiff.mockResolvedValue({ ok: false, message: "The server had a problem.", status: 500 });

    await renderPage();

    expect(screen.getByText(/We couldn’t load the comparison/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("says when verification was lost and re-scans are paused", async () => {
    const lost = { ...monitor, verification_lost_at: "2026-12-01T10:00:00Z" };
    getMonitor.mockResolvedValue({ ok: true, data: lost, status: 200 });
    getDiff.mockResolvedValue({ ok: false, message: "Need two scans.", status: 409 });

    await renderPage();

    expect(screen.getByRole("alert")).toHaveTextContent(/Verification lost on/);
    expect(screen.getByText(/Re-scans are paused until you prove again/)).toBeInTheDocument();
    // The usual steps are right there to fix it.
    expect(screen.getByText(monitor.verification.meta_tag)).toBeInTheDocument();
  });

  it("says plainly when the watched site doesn't exist", async () => {
    getMonitor.mockResolvedValue({ ok: false, message: "Monitor not found.", status: 404 });

    await renderPage();

    expect(screen.getByRole("heading", { name: /couldn’t find this watched site/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Check a site" })).toHaveAttribute("href", "/");
  });

  it("shows the API's reason when the watched site can't be opened", async () => {
    getMonitor.mockResolvedValue({ ok: false, message: "The API is not answering.", status: 0 });

    await renderPage();

    expect(screen.getByRole("heading", { name: /couldn’t open this watched site/ })).toBeInTheDocument();
    expect(screen.getByText("The API is not answering.")).toBeInTheDocument();
  });

  it("starts only one scan on a double click", async () => {
    const verified = { ...monitor, verified: true, verified_at: "2026-11-20T10:00:00Z" };
    getMonitor.mockResolvedValue({ ok: true, data: verified, status: 200 });
    getDiff.mockResolvedValue({ ok: false, message: "Need two scans.", status: 409 });
    scanMonitorNow.mockReturnValue(new Promise(() => {}));

    await renderPage();
    const button = await screen.findByRole("button", { name: "Scan now" });
    fireEvent.click(button);
    fireEvent.click(button);

    expect(scanMonitorNow).toHaveBeenCalledTimes(1);
    expect(await screen.findByRole("button", { name: "Starting…" })).toBeDisabled();
  });
});
