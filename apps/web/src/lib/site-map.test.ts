/**
 * Tests for the live site map's layout (lib/site-map.ts): the same pages always draw the
 * same shape, whatever order they arrived in, and the drawing stays inside its frame and
 * readable from one page up to the 30 a scan can read.
 */
import { describe, expect, it } from "vitest";
import type { PageNote } from "./page-notes";
import { layoutSiteMap, MAP_SIZE } from "./site-map";

const note = (path: string): PageNote => ({
  path,
  title: null,
  forms: 0,
  fields: 0,
  trackers: [],
  cookies: 0,
  cookie_banner: false,
  notice_link: false,
  blocked: false,
});

const paths = ["/", "/about", "/contact", "/privacy", "/products", "/products/sofa", "/products/chair", "/blog/one", "/blog/two", "/cart"];
const thirty = [...paths, ...Array.from({ length: 12 }, (_, i) => `/products/item-${i}`), "/terms", "/faq", "/login", "/careers", "/returns", "/shipping", "/stores", "/blog/three"];

const positions = (notes: PageNote[]) =>
  Object.fromEntries(layoutSiteMap(notes).nodes.map((node) => [node.id, [node.x, node.y]]));

describe("layoutSiteMap", () => {
  it("draws the same shape for the same pages, whatever order they arrived in", () => {
    const notes = paths.map(note);
    expect(positions(notes)).toEqual(positions(notes));
    expect(positions([...notes].reverse())).toEqual(positions(notes));
  });

  it("puts home in the middle and joins every other page to a parent", () => {
    const layout = layoutSiteMap(paths.map(note));
    const home = layout.nodes.find((node) => node.kind === "home");
    expect(home).toMatchObject({ x: MAP_SIZE / 2, y: MAP_SIZE / 2 });
    // One edge per node except home; "/blog/…" pages hang off a junction for /blog.
    expect(layout.edges).toHaveLength(layout.nodes.length - 1);
    expect(layout.nodes.some((node) => node.id === "section:blog" && node.kind === "junction")).toBe(true);
    expect(layout.labels.map((label) => label.section).sort()).toEqual(["/about", "/blog", "/cart", "/contact", "/privacy", "/products"]);
  });

  it("works with a single page", () => {
    const layout = layoutSiteMap([note("/")]);
    expect(layout.nodes).toHaveLength(1);
    expect(layout.edges).toHaveLength(0);
  });

  it("keeps 30 pages inside the frame and apart from each other", () => {
    const layout = layoutSiteMap(thirty.map(note));
    expect(layout.nodes.filter((node) => node.kind !== "junction")).toHaveLength(30);
    for (const node of layout.nodes) {
      expect(Math.hypot(node.x - MAP_SIZE / 2, node.y - MAP_SIZE / 2)).toBeLessThanOrEqual(161);
    }
    const pages = layout.nodes.filter((node) => node.kind !== "junction");
    const closest = Math.min(
      ...pages.flatMap((a, i) => pages.slice(i + 1).map((b) => Math.hypot(a.x - b.x, a.y - b.y))),
    );
    // Page outlines are drawn 26 units wide at full size, scaled with the layout.
    expect(closest).toBeGreaterThan(26 * (layout.glyphScale / 1.3) * 0.9);
  });

  it("gives pages that share a masked path a node each", () => {
    const layout = layoutSiteMap([note("/"), note("/a"), note("/a")]);
    expect(layout.nodes.map((node) => node.id).sort()).toEqual(["/", "/a", "/a#1"]);
  });
});
