/**
 * NotesFeed: what Adrian has noticed so far on a running scan, in plain sentences.
 *
 * Big picture: lib/page-notes.ts turns the scan's page notes into lines like "Read
 * /register: a form asking for 4 things" or "Meta Pixel loaded before any click on /".
 * The newest few are shown, each with the same small mark the site map uses, and a new
 * line slides in at the top. Older lines stay in the list for screen readers but are
 * hidden on screen, so the list is the map's full text version without growing the page.
 * It is deliberately not a live region: the scan page announces stage changes instead.
 */
import type { NoteKind, NoteLine } from "@/lib/page-notes";
import { PageGlyph, type GlyphMarks } from "./PageGlyph";

const VISIBLE = 6;

const MARKS: Record<Exclude<NoteKind, "cookies">, GlyphMarks> = {
  read: {},
  form: { fields: 2 },
  trackers: { trackers: 2 },
  banner: { banner: true },
  notice: { notice: true },
  blocked: { blocked: true },
};

/** The small mark before each line: the map's page glyph, showing only this line's mark. */
function LineMark({ kind }: { kind: NoteKind }) {
  return (
    <svg viewBox="-16 -16 34 32" aria-hidden="true" className="mt-px h-[1.125rem] w-[1.1875rem] shrink-0 overflow-visible">
      {kind === "cookies" ? (
        // Cookies have no mark of their own on the map; a small round crumb stands in here.
        <circle r="7" strokeWidth="1.6" className="fill-none stroke-text-2" />
      ) : (
        <PageGlyph marks={MARKS[kind]} />
      )}
    </svg>
  );
}

export function NotesFeed({ lines }: { lines: NoteLine[] }) {
  return (
    <ol aria-label="What we noticed, newest first" className="min-h-[13.5rem] space-y-3">
      {lines.map((line, index) => (
        <li
          key={line.key}
          className={index < VISIBLE ? "ticker-row flex gap-3 text-body-sm" : "sr-only"}
        >
          <LineMark kind={line.kind} />
          <span className="min-w-0 text-pretty">
            {line.before}
            <span translate="no" className="font-mono break-all">
              {line.path}
            </span>
            {line.after}
          </span>
        </li>
      ))}
    </ol>
  );
}
