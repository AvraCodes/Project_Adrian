/**
 * The inline <head> theme script spells out the storage key and bar colours as literal text
 * (so it is fixed code, not built from values). These tests keep that text in step with the
 * constants the rest of the app uses, and run the script to prove it picks the right theme.
 */
import { afterEach, describe, expect, it, vi } from "vitest";
import { THEME_BAR_COLOURS, THEME_SCRIPT, THEME_STORAGE_KEY } from "./theme";

describe("THEME_SCRIPT", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it("uses the same storage key and colours as the constants", () => {
    expect(THEME_SCRIPT).toContain(`localStorage.getItem("${THEME_STORAGE_KEY}")`);
    expect(THEME_SCRIPT).toContain(`"${THEME_BAR_COLOURS.dark}"`);
    expect(THEME_SCRIPT).toContain(`"${THEME_BAR_COLOURS.light}"`);
  });

  it("applies a stored dark choice and recolours the browser bar", () => {
    vi.stubGlobal("matchMedia", () => ({ matches: false }));
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    document.head.innerHTML = '<meta name="theme-color" media="(prefers-color-scheme: light)" content="#FFFFFF">';
    new Function(THEME_SCRIPT)();
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.querySelector('meta[name="theme-color"]')?.getAttribute("content")).toBe(THEME_BAR_COLOURS.dark);
  });
});
