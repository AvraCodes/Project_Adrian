/**
 * ScoreRing: the report's score as a ring that fills to the number, with the number inside.
 *
 * Big picture: the ring is the first thing the eye finds on a report. It is drawn in the
 * colour of the score's band (green, amber, orange or red, from the tokens), on a quiet
 * grey track. It fills once from empty when the report appears (.score-ring in
 * globals.css); with reduced motion, and on paper, it is simply full to the score. The
 * number is real text, so screen readers hear "41 out of 100"; the ring itself is hidden
 * from them because it says the same thing.
 */
import type { ScoreBand } from "@/lib/report";

// Listed in full so the styling tool sees every class name.
const BAND_STROKE: Record<ScoreBand, string> = {
  pass: "stroke-pass",
  medium: "stroke-medium",
  high: "stroke-high",
  critical: "stroke-critical",
};

export function ScoreRing({ score, band }: { score: number; band: ScoreBand }) {
  // Kept between 0 and 100, so a bad value can never draw past the start.
  const filled = Math.max(0, Math.min(100, score));
  return (
    <div className="relative grid size-32 shrink-0 place-items-center">
      <svg viewBox="0 0 120 120" aria-hidden="true" className="absolute inset-0 size-full -rotate-90">
        <circle cx="60" cy="60" r="53" fill="none" strokeWidth="7" className="stroke-bg-alt" />
        {/* pathLength="100" makes the circle 100 units round, so the dash is the score. */}
        <circle
          cx="60"
          cy="60"
          r="53"
          fill="none"
          strokeWidth="7"
          strokeLinecap="round"
          pathLength="100"
          strokeDasharray={`${filled} 100`}
          className={`score-ring ${BAND_STROKE[band]}`}
        />
      </svg>
      <p className="relative flex flex-col items-center tabular-nums">
        <span className="text-[2.75rem] leading-none font-semibold tracking-[-0.04em]">{score}</span>
        <span aria-hidden="true" className="mt-1 text-label font-normal text-text-2">
          of 100
        </span>
        <span className="sr-only">out of 100</span>
      </p>
    </div>
  );
}
