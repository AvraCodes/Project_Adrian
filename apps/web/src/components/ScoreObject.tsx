/**
 * ScoreObject: the score, presented as one finished object (the heart of "Clarity").
 *
 * Big picture: the report opens with a single raised card: the number, what it means in
 * words, when the duties apply, the bar that shows how the number adds up, and (as
 * children) the few things to fix first. It is the only element in the app with the soft
 * shadow, so the eye lands here first. The home page shows the same object with sample
 * data, so visitors see the outcome before they type anything.
 */
import type { ReactNode } from "react";
import { ScoreBar, type ScoreSegment } from "./ScoreBar";

type ScoreObjectProps = {
  score: number;
  verdict: string;
  context: string;
  // "Score based on 22 of 24 pages": a score never appears without what it rests on.
  basis: string;
  segments: ScoreSegment[];
  children?: ReactNode;
  headingId?: string;
  // The verdict is the report's score heading; on the home page's sample it is plain text.
  verdictAs?: "h2" | "p";
};

export function ScoreObject({ score, verdict, context, basis, segments, children, headingId, verdictAs: Verdict = "h2" }: ScoreObjectProps) {
  return (
    // A container: the number and the verdict sit side by side when the object is wide
    // (the report on a tablet, the PDF), and stack when it is narrow (a phone, the rail).
    <div className="rounded-object bg-surface px-6 pt-8 pb-6 shadow-object @container sm:px-8 print:border print:border-line print:shadow-none">
      <div className="grid items-end gap-x-8 gap-y-4 @min-[30rem]:grid-cols-[auto_1fr]">
        <div className="space-y-3">
          <p className="flex items-baseline gap-2 tabular-nums">
            <span className="text-score">{score}</span>
            <span aria-hidden="true" className="text-body font-medium text-text-2">/ 100</span>
            <span className="sr-only">out of 100</span>
          </p>
          <p className="text-label font-normal text-text-2 tabular-nums">{basis}</p>
        </div>
        <div className="space-y-1 pb-1">
          <Verdict id={headingId} className="text-title-3">
            {verdict}
          </Verdict>
          <p className="text-body-sm text-text-2">{context}</p>
        </div>
      </div>
      <div className="mt-8">
        <ScoreBar score={score} segments={segments} />
      </div>
      {children ? <div className="mt-6 border-t border-line">{children}</div> : null}
    </div>
  );
}
