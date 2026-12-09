/**
 * Site map layout: where each page read sits in the scan page's live map.
 *
 * Big picture: the home page sits in the middle. Every other page belongs to a section,
 * its first path segment ("/products/sofa" is in "products"), and each section is a branch
 * growing out from home. The branch's direction and each page's small offsets come from a
 * hash of the names, not from chance or arrival order, so the same site always draws the
 * same shape. A few rounds of gentle pushing keep pages from overlapping, then the whole
 * drawing is shrunk if needed to stay inside the frame.
 *
 * Input:  the scan's page notes (lib/page-notes.ts)
 * Output: nodes, edges and section labels in a 400 × 400 frame (components/SiteMap.tsx)
 */
import type { PageNote } from "./page-notes";

export const MAP_SIZE = 400;
const CENTER = MAP_SIZE / 2;
const TAU = Math.PI * 2;
// The furthest a page may sit from home; the rest of the frame is room for labels.
const MAX_RADIUS = 160;
// How close two page outlines may get before they are pushed apart.
const MIN_GAP = 38;

export type MapNode = {
  id: string;
  note: PageNote | null; // null for home before it is read, and for a section's junction
  kind: "home" | "page" | "junction";
  x: number;
  y: number;
  angle: number; // the branch's direction from home, used to time the checking sweep
};
export type MapEdge = { id: string; d: string };
export type MapLabel = { section: string; x: number; y: number; align: "start" | "middle" | "end" };
// glyphScale: how big to draw each page; smaller when a big site had to be shrunk to fit.
export type MapLayout = { nodes: MapNode[]; edges: MapEdge[]; labels: MapLabel[]; glyphScale: number };

/** A stable number in [0, 1) from a string, so layouts repeat exactly. FNV-1a, then a
 *  final mix so names differing only in their last letter ("item-1", "item-2") still land
 *  far apart. */
export function hash01(text: string): number {
  let hash = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    hash ^= text.charCodeAt(i);
    hash = Math.imul(hash, 0x01000193);
  }
  hash ^= hash >>> 16;
  hash = Math.imul(hash, 0x85ebca6b);
  hash ^= hash >>> 13;
  hash = Math.imul(hash, 0xc2b2ae35);
  hash ^= hash >>> 16;
  return (hash >>> 0) / 2 ** 32;
}

/** "/products/sofa" → "products"; "/" → null (home). */
function sectionOf(path: string): string | null {
  if (path === "/") return null;
  return path.split(/[/?#]/)[1] || "/";
}

type Point = { x: number; y: number };
const polar = (angle: number, radius: number): Point => ({ x: Math.cos(angle) * radius, y: Math.sin(angle) * radius });

export function layoutSiteMap(notes: PageNote[]): MapLayout {
  // Pages sharing a path (masked paths can collide) each get their own node.
  const ids = new Map<string, number>();
  const pages = notes
    .map((note) => {
      const copy = ids.get(note.path) ?? 0;
      ids.set(note.path, copy + 1);
      return { id: copy ? `${note.path}#${copy}` : note.path, note };
    })
    .sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));

  const home = pages.find((page) => page.note.path === "/");
  const sections = new Map<string, typeof pages>();
  for (const page of pages) {
    const section = sectionOf(page.note.path);
    if (section !== null && page !== home) sections.set(section, [...(sections.get(section) ?? []), page]);
  }

  // Each section takes a share of the circle that grows with its page count, in an order
  // and rotation set by the hash of its name. The rotation is the average of the hashed
  // angles, so a new section only nudges the others instead of spinning the whole map.
  const total = pages.length - (home ? 1 : 0) || 1;
  let before = 0;
  const branches = [...sections.entries()]
    .sort(([a], [b]) => hash01(a) - hash01(b))
    .map(([name, members]) => {
      const share = (members.length / total) * TAU;
      const centre = before + share / 2;
      before += share;
      return { name, members, share, centre };
    });
  const offsets = branches.map((branch) => hash01(branch.name) * TAU - branch.centre);
  const rotation = Math.atan2(
    offsets.reduce((s, a) => s + Math.sin(a), 0),
    offsets.reduce((s, a) => s + Math.cos(a), 0),
  );
  // Many one-page sections need a wider first ring so they fit side by side.
  const firstRing = Math.max(78, (branches.length * 40) / TAU);

  type Placed = MapNode & { parent: string; fixed?: boolean };
  const placed: Placed[] = [
    { id: "/", note: home?.note ?? null, kind: "home", x: 0, y: 0, angle: 0, parent: "", fixed: true },
  ];

  branches.forEach(({ name, members, share, centre }, i) => {
    const angle = rotation + centre;
    // The section's own page ("/blog" for "/blog/post") is its hub; without one, a small
    // junction dot stands in, so the branch still forks from one point.
    const hubPage = members.find((page) => page.note.path === `/${name}`);
    const children = members.filter((page) => page !== hubPage);
    // Alternate rings in and out a little when there are many sections, so they interleave.
    const hubRadius = firstRing + (branches.length > 8 && i % 2 ? 26 : 0);
    const hubId = hubPage ? hubPage.id : `section:${name}`;
    placed.push({
      id: hubId,
      note: hubPage?.note ?? null,
      kind: hubPage ? "page" : "junction",
      ...polar(angle, hubRadius),
      angle,
      parent: "/",
    });

    // The rest fan out beyond the hub in rows, each row holding as many as its arc allows.
    const wedge = Math.min(share * 0.85, 0.6 + 0.16 * children.length);
    let row = 0;
    let index = 0;
    while (index < children.length) {
      const radius = hubRadius + 46 * (row + 1);
      const fits = Math.max(1, Math.floor((radius * wedge) / MIN_GAP) + 1);
      const inRow = children.slice(index, index + fits);
      inRow.forEach((page, k) => {
        const spread = inRow.length > 1 ? (k / (inRow.length - 1) - 0.5) * wedge : 0;
        const jitter = hash01(page.id) - 0.5;
        placed.push({
          id: page.id,
          note: page.note,
          kind: "page",
          ...polar(angle + spread + jitter * 0.06, radius + jitter * 10),
          angle,
          parent: hubId,
        });
      });
      index += inRow.length;
      row += 1;
    }
  });

  relax(placed);

  // Shrink everything around home if the drawing grew past the frame; the pages shrink with
  // it (down to a floor), so they keep the room between them.
  const furthest = Math.max(...placed.map((node) => Math.hypot(node.x, node.y)));
  const scale = furthest > MAX_RADIUS ? MAX_RADIUS / furthest : 1;
  const at = (node: Point): Point => ({ x: round(CENTER + node.x * scale), y: round(CENTER + node.y * scale) });

  const byId = new Map(placed.map((node) => [node.id, node]));
  const nodes: MapNode[] = placed.map(({ id, note, kind, angle, ...point }) => ({ id, note, kind, angle, ...at(point) }));
  const edges: MapEdge[] = placed.flatMap((node) => {
    const parent = byId.get(node.parent);
    return parent ? [{ id: node.id, d: curve(at(parent), at(node), hash01(node.id) - 0.5) }] : [];
  });
  // With many sections, only those with more than one page are named; hovering names the rest.
  const labels = branches
    .filter((branch) => branches.length <= 8 || branch.members.length > 1)
    .map((branch) => sectionLabel(branch.name, rotation + branch.centre, placed, scale));
  return { nodes, edges, labels, glyphScale: round(Math.max(0.8, 1.3 * scale)) };
}

/** Push overlapping nodes apart a little at a time; home never moves. */
function relax(nodes: { x: number; y: number; kind: string; fixed?: boolean }[]) {
  for (let round = 0; round < 120; round++) {
    let moved = false;
    for (const [i, a] of nodes.entries()) {
      for (const b of nodes.slice(i + 1)) {
        const gap = a.kind === "junction" || b.kind === "junction" ? MIN_GAP / 2 : MIN_GAP;
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const distance = Math.hypot(dx, dy) || 0.01;
        if (distance >= gap) continue;
        moved = true;
        const push = (gap - distance) / 2 / distance;
        if (!a.fixed) {
          a.x -= dx * push * (b.fixed ? 2 : 1);
          a.y -= dy * push * (b.fixed ? 2 : 1);
        }
        if (!b.fixed) {
          b.x += dx * push * (a.fixed ? 2 : 1);
          b.y += dy * push * (a.fixed ? 2 : 1);
        }
      }
    }
    if (!moved) break;
  }
}

/** A gently bent line from parent to child; the bend's side and depth come from the hash. */
function curve(from: Point, to: Point, bend: number): string {
  const mx = (from.x + to.x) / 2;
  const my = (from.y + to.y) / 2;
  const length = Math.hypot(to.x - from.x, to.y - from.y) || 1;
  const cx = mx - ((to.y - from.y) / length) * bend * 18;
  const cy = my + ((to.x - from.x) / length) * bend * 18;
  return `M${from.x} ${from.y}Q${round(cx)} ${round(cy)} ${to.x} ${to.y}`;
}

/** The section's name sits just past its furthest page, in the direction its pages ended
 *  up (after the pushing apart), facing away from home. */
function sectionLabel(
  section: string,
  branchAngle: number,
  nodes: { x: number; y: number; angle: number; id: string }[],
  scale: number,
): MapLabel {
  const members = nodes.filter((node) => node.id !== "/" && node.angle === branchAngle);
  const reach = Math.max(...members.map((node) => Math.hypot(node.x, node.y)));
  const angle = Math.atan2(
    members.reduce((sum, node) => sum + node.y, 0),
    members.reduce((sum, node) => sum + node.x, 0),
  );
  const point = polar(angle, reach * scale + 28);
  const cos = Math.cos(angle);
  return {
    section: section === "/" ? "/" : `/${section}`,
    x: round(CENTER + point.x),
    y: round(CENTER + point.y),
    align: cos > 0.35 ? "start" : cos < -0.35 ? "end" : "middle",
  };
}

function round(value: number): number {
  return Math.round(value * 10) / 10;
}
