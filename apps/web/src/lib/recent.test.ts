/**
 * The browser-saved Recent scans list (lib/recent.ts, plan §6).
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { scan } from "@/test/fixtures";
import {
  recentScanMessage,
  RECENT_KEY,
  type RecentScan,
  clearRecent,
  forgetScan,
  recentScans,
  recordScan,
  rememberScan,
  updateScan,
} from "./recent";

const now = Date.parse("2026-12-04T12:00:00Z");
const shop: RecentScan = { scanId: "s1", origin: "https://shop.example.in", startedAt: "2026-12-04T09:00:00Z", score: 72, status: "done" };
const blog: RecentScan = { scanId: "s2", origin: "https://blog.example.in", startedAt: "2026-12-04T10:00:00Z", score: null, status: "running" };

describe("recent scans", () => {
  // Pin the clock, so the 90-day expiry never depends on the day the tests run.
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(now);
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("lists the newest first", () => {
    rememberScan(shop);
    rememberScan(blog);
    expect(recentScans(now).map((s) => s.scanId)).toEqual(["s2", "s1"]);
  });

  it("keeps one entry per site: a newer scan replaces the older one", () => {
    rememberScan(shop);
    rememberScan(blog);
    rememberScan({ ...shop, scanId: "s3", startedAt: "2026-12-04T11:00:00Z", score: 80 });
    expect(recentScans(now).map((s) => s.scanId)).toEqual(["s3", "s2"]);
  });

  it("doesn't let an older scan of a site hide a newer one", () => {
    rememberScan({ ...shop, scanId: "new", startedAt: "2026-12-04T11:00:00Z" });
    rememberScan({ ...shop, scanId: "old", startedAt: "2026-12-01T11:00:00Z" });
    expect(recentScans(now).map((s) => s.scanId)).toEqual(["new"]);
  });

  it("keeps at most 20 sites", () => {
    for (let i = 0; i < 25; i += 1) {
      rememberScan({ ...shop, scanId: `s${i}`, origin: `https://site${i}.example.in` });
    }
    expect(recentScans(now)).toHaveLength(20);
    expect(recentScans(now)[0]?.scanId).toBe("s24");
  });

  it("updates a scan's score and state in place", () => {
    rememberScan(blog);
    rememberScan(shop);
    updateScan("s2", { status: "done", score: 64 });
    expect(recentScans(now)).toEqual([shop, { ...blog, status: "done", score: 64 }]);
  });

  it("forgets one scan, or all of them", () => {
    rememberScan(shop);
    rememberScan(blog);
    forgetScan("s1");
    expect(recentScans(now)).toEqual([blog]);
    clearRecent();
    expect(recentScans(now)).toEqual([]);
  });

  it("drops entries older than 90 days, like the API does", () => {
    rememberScan({ ...shop, startedAt: "2026-08-01T09:00:00Z" });
    expect(recentScans(now)).toEqual([]);
  });

  it("survives damaged saved data", () => {
    window.localStorage.setItem(RECENT_KEY, "{not json");
    expect(recentScans(now)).toEqual([]);
    window.localStorage.setItem(RECENT_KEY, JSON.stringify([{ scanId: 3 }, shop, { ...blog, status: "odd" }]));
    expect(recentScans(now)).toEqual([shop]);
  });

  it("records a scan from an API answer", () => {
    recordScan({ ...scan, status: "running", score: null });
    expect(recentScans(now)).toEqual([
      {
        scanId: scan.id,
        origin: scan.origin,
        startedAt: scan.created_at,
        score: null,
        status: "running",
        pagesScanned: scan.pages_scanned,
        pagesFound: scan.pages_found,
      },
    ]);
  });
});

describe("recentScanMessage", () => {
  const at = Date.parse("2026-12-05T10:00:00Z");
  it("says how many minutes ago the site was checked", () => {
    expect(recentScanMessage("2026-12-05T09:56:00Z", at)).toMatch(/^We checked this site 4 minutes ago/);
    expect(recentScanMessage("2026-12-05T09:59:00Z", at)).toMatch(/1 minute ago/);
    expect(recentScanMessage("2026-12-05T09:59:50Z", at)).toMatch(/less than a minute ago/);
  });
  it("never promises a number of minutes to wait", () => {
    expect(recentScanMessage("2026-12-05T09:56:00Z", at)).not.toMatch(/15/);
  });
  it("falls back to 'recently' without a usable time", () => {
    expect(recentScanMessage(null, at)).toMatch(/checked this site recently/);
    expect(recentScanMessage("not a date", at)).toMatch(/checked this site recently/);
  });
});
