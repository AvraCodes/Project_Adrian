/**
 * Tests for the search-engine rules (round-2 plan §1 row 7): no address means nothing is
 * listed and nothing points anywhere; with an address, canonicals and the WebSite
 * description appear. SITE_URL is read when the module loads, so each case re-imports it.
 */
import { afterEach, describe, expect, it, vi } from "vitest";

async function load(siteUrl: string | undefined) {
  vi.resetModules();
  vi.stubEnv("SITE_URL", siteUrl);
  return import("./site");
}

describe("site rules", () => {
  afterEach(() => vi.unstubAllEnvs());

  it("asks not to be listed, with no canonical or JSON-LD, while SITE_URL is unset", async () => {
    const site = await load(undefined);
    expect(site.SITE_URL).toBeNull();
    expect(site.SITE_ROBOTS).toMatchObject({ index: false });
    expect(site.canonical("/")).toEqual({});
    expect(site.websiteJsonLd()).toBeNull();
  });

  it("is listable with canonicals and a WebSite description once SITE_URL is set", async () => {
    const site = await load("https://adrian.example/");
    expect(site.SITE_URL).toBe("https://adrian.example");
    expect(site.SITE_ROBOTS).toMatchObject({ index: true });
    expect(site.canonical("/checks")).toEqual({ alternates: { canonical: "/checks" } });
    expect(JSON.parse(site.websiteJsonLd() ?? "{}")).toMatchObject({ "@type": "WebSite", url: "https://adrian.example/" });
  });

  it("never lists private pages", async () => {
    const site = await load("https://adrian.example");
    expect(site.NOINDEX).toMatchObject({ index: false });
  });
});
