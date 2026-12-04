/**
 * DeductionStrip: the score drawn as the maths behind it (ADR-0006).
 *
 * Big picture: a bar 100 points wide. Each check that cost points takes a segment in its
 * severity colour, as wide as the points it cost (a "needs review" item counts half, so it
 * is drawn lighter); whatever is left, unfilled, is the score. Under the bar, the same
 * segments as a list, so the picture is never the only way to read it.
 */
import type { DeductionOut } from "@/lib/api";
import { formatPoints, type Severity } from "@/lib/report";

const FILL: Record<Severity, string> = {
  critical: "bg-critical",
  high: "bg-high",
  medium: "bg-medium",
  low: "bg-low",
};

type Segment = { deduction: DeductionOut; severity: Severity };

export function DeductionStrip({ segments }: { segments: Segment[] }) {
  // If more than 100 points were deducted (the score floors at 0), scale to fit the bar.
  const total = segments.reduce((sum, s) => sum + s.deduction.points, 0);
  const scale = 100 / Math.max(100, total);
  return (
    <figure className="space-y-3">
      <div
        aria-hidden="true"
        className="flex h-6 w-full overflow-hidden rounded-control border border-line bg-surface"
      >
        {segments.map(({ deduction, severity }) => (
          <span
            key={`${deduction.check_id}-${deduction.result}`}
            title={`${formatPoints(deduction.points)} ${deduction.title}`}
            className={`h-full border-r border-surface last:border-r-0 ${FILL[severity]} ${
              deduction.result === "needs_review" ? "opacity-45" : ""
            }`}
            style={{ width: `${deduction.points * scale}%` }}
          />
        ))}
      </div>
      <figcaption className="text-body-sm text-text-2">
        Each coloured block is points lost to one check; the unfilled part is what is left.
        Paler blocks are items that need your review, counted at half weight.
      </figcaption>
    </figure>
  );
}
