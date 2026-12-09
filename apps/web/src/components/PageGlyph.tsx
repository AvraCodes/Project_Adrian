/**
 * PageGlyph: a tiny page outline whose marks say what Adrian saw on that page.
 *
 * Big picture: the scan page's site map draws every page read as one of these, and the
 * map's legend and the notes feed reuse it, so a mark means the same thing everywhere:
 * - field boxes: the page has a form (one box per field, up to three)
 * - dots beside the page, in the accent: trackers that loaded before any click
 * - a strip along the bottom: a cookie banner
 * - an accent line at the top: a link to the privacy notice
 * - dashed and hatched: we couldn't read the page
 * It draws SVG shapes around (0, 0) in a 20 × 26 box, for a parent <svg> or <g>.
 */
export type GlyphMarks = {
  fields?: number;
  trackers?: number;
  banner?: boolean;
  notice?: boolean;
  blocked?: boolean;
};

// The page's outline, drawn as one path so it can draw itself on (pathLength = 1).
const OUTLINE = "M-10 -13H10V13H-10Z";

export function PageGlyph({ marks, hatchId }: { marks: GlyphMarks; hatchId?: string }) {
  const { fields = 0, trackers = 0, banner = false, notice = false, blocked = false } = marks;
  if (blocked) {
    // A solid page under the hatch, so lines behind it don't show through.
    return (
      <>
        <path d={OUTLINE} className="fill-surface" />
        <path
          d={OUTLINE}
          pathLength={1}
          fill={hatchId ? `url(#${hatchId})` : "none"}
          strokeDasharray="0.04 0.03"
          strokeWidth="1.25"
          strokeLinejoin="round"
          className="map-outline stroke-text-2"
        />
      </>
    );
  }
  return (
    <>
      <path d={OUTLINE} pathLength={1} strokeWidth="1.25" strokeLinejoin="round" className="map-outline fill-surface stroke-text" />
      <g className="map-marks">
        {/* The top line: the accent when the page links to the privacy notice, else a plain title line. */}
        <path d="M-6 -8H2" strokeWidth="1.6" strokeLinecap="round" className={notice ? "stroke-accent" : "stroke-line-control"} />
        {fields > 0
          ? Array.from({ length: Math.min(3, fields) }, (_, i) => (
              <rect key={i} x="-6" y={-4 + i * 5} width="12" height="3" rx="0.8" strokeWidth="0.9" className="fill-none stroke-text-2" />
            ))
          : [-3, 1].map((y, i) => (
              <path key={y} d={`M-6 ${y}H${i ? 3 : 6}`} strokeWidth="1.2" strokeLinecap="round" className="stroke-line-control" />
            ))}
        {banner ? <rect x="-10" y="9" width="20" height="4" className="fill-text-2" /> : null}
        {Array.from({ length: Math.min(5, trackers) }, (_, i) => (
          <circle key={i} cx="14" cy={-10 + i * 5} r="1.9" className="fill-accent" />
        ))}
      </g>
    </>
  );
}

/** The hatch used to fill pages we couldn't read; give it a page-unique id. */
export function HatchPattern({ id }: { id: string }) {
  return (
    <pattern id={id} width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <path d="M0 0V4" strokeWidth="1" className="stroke-line-control" />
    </pattern>
  );
}
