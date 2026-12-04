/**
 * ScoreBar: the score drawn as the maths behind it (ADR-0006).
 *
 * Big picture: a bar 100 points wide. The ink part on the left is the points the site
 * kept, i.e. the score. Each check that cost points follows as a segment in its severity
 * colour, as wide as the points it cost. Items that need the owner's review (counted at
 * half weight) are hatched rather than faded, so they stay visible (3:1) and read as
 * "not proven" in the same way as the dashed tags and card edges.
 *
 * The bar draws once from left to right when it appears (CSS only, skipped for reduced
 * motion). The picture is never the only way to read it: a visually hidden table lists
 * every deduction for screen readers, and a one-line legend explains the colours.
 */
import type { DeductionOut } from "@/lib/api";
import { formatPoints, type Severity } from "@/lib/report";
import { CERTAINTY_LABEL } from "./CertaintyTag";

export type ScoreSegment = { deduction: DeductionOut; severity: Severity };

/** The fill for one segment: solid for a proven problem, hatched for a review item. */
function segmentStyle({ deduction, severity }: ScoreSegment, width: number) {
  const colour = `var(--color-${severity})`;
  const background =
    deduction.result === "needs_review"
      ? `repeating-linear-gradient(135deg, ${colour} 0 3px, var(--color-surface) 3px 5px)`
      : colour;
  return { width: `${width}%`, background };
}

/**
 * Each segment's width in percent of the bar. Points lost fill exactly the part the score
 * didn't keep; if more than 100 points were lost (the score floors at 0), they shrink to fit.
 */
export function segmentWidths(score: number, segments: ScoreSegment[]): number[] {
  const lost = segments.reduce((sum, s) => sum + s.deduction.points, 0);
  const room = 100 - score;
  if (lost === 0) return segments.map(() => 0);
  return segments.map((s) => (s.deduction.points / lost) * room);
}

export function ScoreBar({ score, segments }: { score: number; segments: ScoreSegment[] }) {
  const widths = segmentWidths(score, segments);
  return (
    <figure className="space-y-2">
      <div
        aria-hidden="true"
        className="score-bar flex h-2.5 gap-0.5 overflow-hidden rounded-full bg-bg-alt"
      >
        <span className="h-full bg-text" style={{ width: `${score}%` }} />
        {segments.map((segment, i) => (
          <span
            key={`${segment.deduction.check_id}-${segment.deduction.result}`}
            className="h-full"
            style={segmentStyle(segment, widths[i] ?? 0)}
          />
        ))}
      </div>
      <div aria-hidden="true" className="flex justify-between text-label font-normal text-text-2 tabular-nums">
        <span>0</span>
        <span>50</span>
        <span>100</span>
      </div>
      <figcaption className="text-body-sm text-text-2">
        The solid part is the score kept. Colours are points lost, by severity. Hatched items
        need your review and count at half weight.
      </figcaption>

      {/* The same numbers as a table, for screen readers. The wrapper hides it: a table
          ignores the 1 px width that sr-only sets, and would widen the page on phones. */}
      <div className="sr-only">
        <table>
          <caption>How the score of {score} out of 100 adds up</caption>
          <thead>
            <tr>
              <th scope="col">Check</th>
              <th scope="col">Result</th>
              <th scope="col">Points lost</th>
            </tr>
          </thead>
          <tbody>
            {segments.map(({ deduction }) => (
              <tr key={`${deduction.check_id}-${deduction.result}`}>
                <td>{deduction.title}</td>
                <td>{CERTAINTY_LABEL[deduction.result]}</td>
                <td>{formatPoints(deduction.points)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}
