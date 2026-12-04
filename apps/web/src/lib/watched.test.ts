/**
 * The browser-saved watched-sites list (lib/watched.ts).
 */
import { describe, expect, it } from "vitest";
import { WATCHED_KEY, forgetWatched, rememberWatched, watchedSites } from "./watched";

const shop = { monitorId: "m1", origin: "https://shop.example.in" };
const blog = { monitorId: "m2", origin: "https://blog.example.in" };

describe("watched sites", () => {
  it("remembers each monitor once, in the order first seen", () => {
    rememberWatched(shop);
    rememberWatched(blog);
    rememberWatched(shop);
    expect(watchedSites()).toEqual([shop, blog]);
  });

  it("forgets a monitor", () => {
    rememberWatched(shop);
    rememberWatched(blog);
    forgetWatched("m1");
    expect(watchedSites()).toEqual([blog]);
  });

  it("survives damaged saved data", () => {
    window.localStorage.setItem(WATCHED_KEY, "{not json");
    expect(watchedSites()).toEqual([]);
    window.localStorage.setItem(WATCHED_KEY, JSON.stringify([{ monitorId: 3 }, shop]));
    expect(watchedSites()).toEqual([shop]);
  });
});
