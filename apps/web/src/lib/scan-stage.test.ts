/**
 * Tests for the scan stage worked out on the client (round-2 plan §1 row 2a).
 */
import { describe, expect, it } from "vitest";
import { scan } from "@/test/fixtures";
import { scanStage, stageIndex, tickerPages } from "./scan-stage";

describe("scanStage", () => {
  it("follows the page counts: finding, then reading, then checking", () => {
    expect(scanStage({ ...scan, status: "queued", pages_found: 0, pages_scanned: 0 })).toBe("queued");
    expect(scanStage({ ...scan, status: "running", pages_found: 0, pages_scanned: 0 })).toBe("finding");
    expect(scanStage({ ...scan, status: "running", pages_found: 18, pages_scanned: 7 })).toBe("reading");
    expect(scanStage({ ...scan, status: "running", pages_found: 18, pages_scanned: 18 })).toBe("checking");
  });

  it("puts the stages in the order of the stage line", () => {
    expect([stageIndex("queued"), stageIndex("finding"), stageIndex("reading"), stageIndex("checking")]).toEqual([
      -1, 0, 1, 2,
    ]);
  });
});

describe("tickerPages", () => {
  it("keeps at most five pages, newest first, and says when the API sends none", () => {
    const pages = ["/a", "/b", "/c", "/d", "/e", "/f"];
    expect(tickerPages({ recent_pages: pages })).toEqual(["/a", "/b", "/c", "/d", "/e"]);
    expect(tickerPages({ recent_pages: [] })).toEqual([]);
    expect(tickerPages({})).toBeNull();
  });
});
