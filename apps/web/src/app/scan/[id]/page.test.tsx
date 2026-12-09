/**
 * Scan page tests: the live view while a scan runs (round-2 plan §1 row 2).
 *
 * Big picture: the page asks the API for the scan every 2 seconds. With fake timers we
 * step through two answers and check what a visitor sees after each: the stage line, the
 * last five pages read (always five rows, so nothing jumps), and that each 2-second tick
 * makes exactly one request. We also check what is and isn't read out to screen readers:
 * the stage is announced politely; the list of pages is not a live region. With page notes,
 * the map and the plain-words feed replace the list; without them (older API) it stays.
 */
import { act, render, screen, within } from "@testing-library/react";
import { Suspense } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "@/lib/api";
import { scan } from "@/test/fixtures";
import ScanPage from "./page";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  getScan: vi.fn(),
  getReport: vi.fn(),
}));
const getScan = vi.mocked(api.getScan);

const running = { ...scan, status: "running" as const, score: null, finished_at: null };
const firstAnswer = { ...running, pages_found: 18, pages_scanned: 2, recent_pages: ["/contact", "/"] };
const secondAnswer = {
  ...running,
  pages_found: 18,
  pages_scanned: 7,
  recent_pages: ["/privacy", "/checkout", "/cart", "/contact", "/"],
};

async function renderPage() {
  await act(async () => {
    render(
      <Suspense fallback={null}>
        <ScanPage params={Promise.resolve({ id: scan.id })} />
      </Suspense>,
    );
  });
}

/** The path shown in each ticker row, top to bottom ("" for a row still empty). */
function tickerRows(): string[] {
  const list = screen.getByRole("list", { name: "Pages just read, newest first" });
  return [...list.querySelectorAll("li")].map((row) => row.querySelector(".font-mono")?.textContent ?? "");
}

describe("ScanPage while scanning", () => {
  beforeEach(() => {
    // Only the timers are fake; promises still settle, so the page's awaits run.
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    getScan.mockReset();
  });
  afterEach(() => vi.useRealTimers());

  it("shows each answer's pages in five fixed rows, with one request per tick", async () => {
    getScan.mockResolvedValueOnce({ ok: true, data: firstAnswer, status: 200 });
    getScan.mockResolvedValueOnce({ ok: true, data: secondAnswer, status: 200 });
    getScan.mockResolvedValue({ ok: true, data: secondAnswer, status: 200 });

    await renderPage();
    expect(getScan).toHaveBeenCalledTimes(1);
    expect(tickerRows()).toEqual(["/contact", "/", "", "", ""]);
    expect(screen.getByText("2 of 18")).toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(getScan).toHaveBeenCalledTimes(2);
    expect(tickerRows()).toEqual(["/privacy", "/checkout", "/cart", "/contact", "/"]);
    expect(screen.getByText("7 of 18")).toBeInTheDocument();
  });

  it("announces the stage politely, but never reads out the page list", async () => {
    getScan.mockResolvedValue({ ok: true, data: secondAnswer, status: 200 });
    await renderPage();

    const list = screen.getByRole("list", { name: "Pages just read, newest first" });
    expect(list.closest("[aria-live]")).toBeNull();
    const announcement = screen.getByText("Reading the pages.");
    expect(announcement).toHaveAttribute("aria-live", "polite");
    // The stage line marks "Reading pages" as the step happening now.
    const current = screen.getAllByRole("listitem").find((item) => item.getAttribute("aria-current") === "step");
    if (!current) throw new Error("no current step");
    expect(within(current).getByText("Reading pages")).toBeInTheDocument();
  });

  it("says an unknown or expired report link is no longer available", async () => {
    getScan.mockResolvedValue({ ok: false, message: "Scan not found.", status: 404 });
    await renderPage();

    expect(screen.getByRole("heading", { name: "This report is no longer available." })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Check a site" })).toHaveAttribute("href", "/");
    expect(getScan).toHaveBeenCalledTimes(1);
  });

  it("says it is waiting when the scan is queued", async () => {
    getScan.mockResolvedValue({ ok: true, data: { ...running, status: "queued", pages_found: 0, pages_scanned: 0 }, status: 200 });
    await renderPage();
    expect(screen.getAllByText("Waiting for another scan to finish.").length).toBeGreaterThan(0);
    expect(screen.queryByRole("list", { name: "Pages just read, newest first" })).not.toBeInTheDocument();
  });

  it("draws the map and says what it noticed when the API sends page notes", async () => {
    const page_notes = [
      { path: "/", title: "Home", forms: 0, fields: 0, trackers: ["Meta Pixel"], cookies: 3, cookie_banner: true, notice_link: false, blocked: false },
      { path: "/register", title: "Sign up", forms: 1, fields: 4, trackers: [], cookies: 0, cookie_banner: false, notice_link: true, blocked: false },
    ];
    getScan.mockResolvedValue({ ok: true, data: { ...secondAnswer, page_notes } as typeof running, status: 200 });
    await renderPage();

    const feed = screen.getByRole("list", { name: "What we noticed, newest first" });
    expect(feed.closest("[aria-live]")).toBeNull();
    expect(within(feed).getByText(/a form asking for 4 things/)).toBeInTheDocument();
    expect(within(feed).getByText(/Meta Pixel loaded before any click on/)).toBeInTheDocument();
    // Each page on the map carries its note for screen readers.
    expect(screen.getByRole("img", { name: "/register: A form asking for 4 things. Links to the privacy notice." })).toBeInTheDocument();
    expect(screen.getByText("tracker before a click").nextSibling).toHaveTextContent("1");
    // The notes replace the old list of pages and the line drawing.
    expect(screen.queryByRole("list", { name: "Pages just read, newest first" })).not.toBeInTheDocument();
  });

  it("waits calmly before the first page, then sweeps the map while checking", async () => {
    const finding = { ...running, pages_found: 0, pages_scanned: 0, page_notes: [] };
    getScan.mockResolvedValueOnce({ ok: true, data: finding as typeof running, status: 200 });
    const notes = [{ path: "/", title: null, forms: 0, fields: 0, trackers: [], cookies: 0, cookie_banner: false, notice_link: false, blocked: false }];
    const checking = { ...running, pages_found: 1, pages_scanned: 1, page_notes: notes };
    getScan.mockResolvedValue({ ok: true, data: checking as typeof running, status: 200 });

    await renderPage();
    expect(screen.getByText("Starting from the home page.")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "What we noticed, newest first" })).not.toBeInTheDocument();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(screen.getByText("Checking what we read against 13 rules.")).toBeInTheDocument();
  });

  it("works with an API that doesn't send the last pages yet", async () => {
    // An older API sends no recent_pages at all (the shared fixture now has the field).
    const withoutPages: Partial<typeof running> = { ...running, pages_found: 18, pages_scanned: 7 };
    delete withoutPages.recent_pages;
    getScan.mockResolvedValue({ ok: true, data: withoutPages as typeof running, status: 200 });
    await renderPage();
    expect(screen.getByText("7 of 18")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Pages just read, newest first" })).not.toBeInTheDocument();
    expect(screen.getByText(/Safe to leave: your report will be at this link\./)).toBeInTheDocument();
  });
});
