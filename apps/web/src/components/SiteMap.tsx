/**
 * SiteMap: the scan page's live drawing of the site, growing one page at a time.
 *
 * Big picture: home sits in the middle; every page read joins it as a small page outline
 * on a branch for its section (positions from lib/site-map.ts, the same shape every time
 * for the same site). Each outline's marks say what we saw there (components/PageGlyph.tsx).
 * A new page draws itself on and settles in; the page just read wears a soft accent halo.
 *
 * Before any page is read, home waits in the middle while faint seeds blink around it
 * (still while the scan waits its turn). While the checks run, a quiet highlight sweeps
 * round the finished map. All motion is CSS (globals.css, "Scan page: site map") and is
 * off for reduced motion, leaving the same complete drawing.
 *
 * Hovering, focusing or tapping a page shows its path, title and what we saw. Screen
 * readers get each page's note as its label; the notes feed beside the map says the same.
 */
"use client";

import type React from "react";
import { useId, useMemo, useState } from "react";
import { pageFacts, type PageNote } from "@/lib/page-notes";
import type { ScanStage } from "@/lib/scan-stage";
import { hash01, layoutSiteMap, MAP_SIZE, type MapNode } from "@/lib/site-map";
import { HatchPattern, PageGlyph, type GlyphMarks } from "./PageGlyph";

const TAU = Math.PI * 2;
const CENTER = MAP_SIZE / 2;
// The faint dotted rings behind the map, like a plotter's guides.
const GUIDE_RINGS = [78, 124, 170];

function marksOf(note: PageNote | null): GlyphMarks {
  if (!note) return {};
  return {
    fields: note.forms > 0 ? Math.max(1, note.fields) : 0,
    trackers: note.trackers.length,
    banner: note.cookie_banner,
    notice: note.notice_link,
    blocked: note.blocked,
  };
}

/** Where a node sits, as a share of the frame, for the HTML labels and the hover note. */
const percent = (value: number) => `${(value / MAP_SIZE) * 100}%`;

type SiteMapProps = { notes: PageNote[]; stage: ScanStage; seed: string };

export function SiteMap({ notes, stage, seed }: SiteMapProps) {
  const hatchId = `hatch-${useId().replace(/:/g, "")}`;
  const layout = useMemo(() => layoutSiteMap(notes), [notes]);
  // The pointer and the keyboard each have their own page; the pointer wins while it is over one.
  const [pointed, setPointed] = useState<Record<"hover" | "focus", string | null>>({ hover: null, focus: null });
  const active = pointed.hover ?? pointed.focus;
  const newest = notes.at(-1)?.path ?? null;
  const activeNode = layout.nodes.find((node) => node.id === active && node.note) ?? null;
  const idle = notes.length === 0;

  return (
    <div className={`relative aspect-square w-full select-none ${stage === "checking" ? "map-checking" : ""}`}>
      <svg
        viewBox={`0 0 ${MAP_SIZE} ${MAP_SIZE}`}
        role="group"
        aria-label="Map of the pages read so far. The notes list says the same in words."
        className="absolute inset-0 size-full overflow-visible"
      >
        <defs>
          <HatchPattern id={hatchId} />
        </defs>
        <g aria-hidden="true">
          {GUIDE_RINGS.map((r) => (
            <circle key={r} cx={CENTER} cy={CENTER} r={r} strokeWidth="1" strokeDasharray="1 6" strokeLinecap="round" className="fill-none stroke-line-control opacity-40" />
          ))}
          {idle ? <IdleSeeds seed={seed} moving={stage !== "queued"} /> : null}
          {layout.edges.map((edge) => (
            <path key={edge.id} d={edge.d} pathLength={1} strokeWidth="1" className="map-edge fill-none stroke-line-control" />
          ))}
        </g>
        {layout.nodes.map((node) => (
          <MapNodeMark
            key={node.id}
            node={node}
            scale={layout.glyphScale}
            hatchId={hatchId}
            newest={stage === "reading" && node.note?.path === newest}
            onActive={(how, id) => setPointed((now) => ({ ...now, [how]: id }))}
          />
        ))}
      </svg>

      {/* Section names, as real text so they stay sharp and at a readable size. */}
      {layout.labels.map((label) => (
        <span
          key={label.section}
          aria-hidden="true"
          translate="no"
          style={{
            left: percent(label.x),
            top: percent(label.y),
            transform: `translate(${label.align === "start" ? "0" : label.align === "end" ? "-100%" : "-50%"}, -50%)`,
          }}
          className="map-label pointer-events-none absolute max-w-[9rem] truncate font-mono text-label font-normal text-text-2"
        >
          {label.section}
        </span>
      ))}

      {activeNode?.note ? <NodeNote node={activeNode} note={activeNode.note} /> : null}
    </div>
  );
}

/** One page on the map: its glyph, a focus ring, and (for the page just read) a halo. */
function MapNodeMark({
  node,
  scale,
  hatchId,
  newest,
  onActive,
}: {
  node: MapNode;
  scale: number;
  hatchId: string;
  newest: boolean;
  onActive: (how: "hover" | "focus", id: string | null) => void;
}) {
  if (node.kind === "junction") {
    return (
      <g aria-hidden="true" className="map-node" style={{ transform: `translate(${node.x}px, ${node.y}px)` }}>
        <circle r="2.5" className="map-enter fill-line-control" />
      </g>
    );
  }
  const { note } = node;
  // Pages further from home arrive a moment later when many appear at once.
  const distance = Math.hypot(node.x - CENTER, node.y - CENTER);
  const style = {
    transform: `translate(${node.x}px, ${node.y}px)`,
    "--enter-delay": `${Math.round(distance * 2)}ms`,
    "--sweep-delay": `${((((node.angle % TAU) + TAU) % TAU / TAU) * 3.2).toFixed(2)}s`,
  } as React.CSSProperties;
  const label = note ? `${note.path}: ${pageFacts(note).join(" ")}` : "The home page, not read yet.";
  return (
    <g
      className={`map-node ${note?.blocked ? "opacity-70" : ""}`}
      style={style}
      tabIndex={note ? 0 : -1}
      role="img"
      aria-label={label}
      onMouseEnter={() => onActive("hover", node.id)}
      onMouseLeave={() => onActive("hover", null)}
      onFocus={() => onActive("focus", node.id)}
      onBlur={() => onActive("focus", null)}
      // A tap on a touch screen opens the note too (not every phone focuses an SVG shape).
      onClick={() => onActive("focus", node.id)}
    >
      {/* Sized as the layout says (smaller on a crowded map). The scale sits on its own
          group, because the arrival animation moves `transform` and would undo it. */}
      <g transform={`scale(${scale})`}>
        <rect x="-15" y="-18" width="34" height="36" rx="6" strokeWidth="1.2" className="map-focus fill-none stroke-accent" />
        {newest ? <circle r="22" strokeWidth="1" className="map-halo fill-none stroke-accent" /> : null}
        <g transform={node.kind === "home" ? "scale(1.25)" : undefined}>
          <g className="map-enter">
            <PageGlyph marks={marksOf(note)} hatchId={hatchId} />
            <path d="M-10 -13H10V13H-10Z" strokeWidth="1.5" strokeLinejoin="round" className="map-sweep fill-none stroke-accent" />
          </g>
        </g>
      </g>
    </g>
  );
}

/** The note that opens over a page on hover, focus or tap. Hidden from screen readers:
 *  the page's own label already says all of it. */
function NodeNote({ node, note }: { node: MapNode; note: PageNote }) {
  // Opens above the page, or below it near the top edge, and leans inward near the sides.
  const below = node.y < 120;
  const shiftX = node.x < 130 ? "-12%" : node.x > 270 ? "-88%" : "-50%";
  return (
    <div
      aria-hidden="true"
      style={{
        left: percent(node.x),
        top: percent(node.y),
        transform: `translate(${shiftX}, ${below ? "28px" : "calc(-100% - 28px)"})`,
      }}
      className="pointer-events-none absolute z-10 w-max max-w-[16rem] rounded-control border border-line bg-surface px-3 py-2 shadow-raised"
    >
      <p translate="no" className="truncate font-mono text-body-sm text-text">
        {note.path}
      </p>
      {note.title ? <p className="truncate text-label font-normal text-text-2">{note.title}</p> : null}
      <ul className="mt-1.5 space-y-0.5 text-label font-normal text-text">
        {pageFacts(note).map((fact) => (
          <li key={fact}>{fact}</li>
        ))}
      </ul>
    </div>
  );
}

/** Before any page is read: home pulses gently and seeds blink on the guide rings, placed
 *  from the site's name so each site's waiting picture differs a little. */
function IdleSeeds({ seed, moving }: { seed: string; moving: boolean }) {
  const seeds = Array.from({ length: 9 }, (_, i) => {
    const angle = hash01(`${seed}#${i}`) * TAU;
    const r = GUIDE_RINGS[i % GUIDE_RINGS.length] ?? CENTER / 2;
    // Rounded, so the server and the browser write the same numbers (no hydration mismatch).
    return { x: Math.round(CENTER + Math.cos(angle) * r), y: Math.round(CENTER + Math.sin(angle) * r), delay: `${(i * 0.37).toFixed(2)}s` };
  });
  return (
    <g className={moving ? "map-idle-moving" : undefined}>
      <circle cx={CENTER} cy={CENTER} r="32" strokeWidth="1" className="map-pulse fill-none stroke-accent" />
      <circle cx={CENTER} cy={CENTER} r="32" strokeWidth="1" className="map-pulse map-pulse-late fill-none stroke-accent" />
      {seeds.map((dot, i) => (
        <circle key={i} cx={dot.x} cy={dot.y} r="2" style={{ animationDelay: dot.delay }} className="map-seed fill-text-2" />
      ))}
    </g>
  );
}
