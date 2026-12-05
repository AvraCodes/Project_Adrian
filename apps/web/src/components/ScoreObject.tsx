/**
 * ScoreObject: the score, presented as one finished object (the heart of "Clarity").
 *
 * Big picture: the report opens with a single raised card: the score ring, what it means
 * in words, when the duties apply and what the score rests on, then the bar that shows how
 * the number adds up, and (as children) the few things to fix first. It is the only
 * element in the app with the deep "object" shadow, so the eye lands here first.
 */
import type { ReactNode } from "react";
import { scoreBand } from "@/lib/report";
import { ScoreBar, type ScoreSegment } from "./ScoreBar";
import { ScoreRing } from "./ScoreRing";

type ScoreObjectProps = {
  score: number;
  verdict: string;
  context: string;
  // "Score based on 22 of 24 pages": a score never appears without what it rests on.
  basis: string;
  segments: ScoreSegment[];
  children?: ReactNode;
  headingId?: string;
};

export function ScoreObject({ score, verdict, context, basis, segments, children, headingId }: ScoreObjectProps) {
  return (
    // A container: the ring and the verdict sit side by side when there is room (the rail,
    // a phone, the PDF), and stack only on the narrowest screens.
    <div className="rounded-object bg-surface px-6 pt-7 pb-6 shadow-object @container sm:px-8 print:border print:border-line print:shadow-none">
      <div className="grid items-center gap-x-6 gap-y-4 @min-[17rem]:grid-cols-[auto_minmax(0,1fr)]">
        <ScoreRing score={score} band={scoreBand(score)} />
        <div className="space-y-1.5">
          <h2 id={headingId} className="text-title-2 text-balance">
            {verdict}
          </h2>
          <p className="text-body-sm text-text-2 tabular-nums">{basis}</p>
        </div>
      </div>
      <p className="mt-5 max-w-[60ch] text-body-sm text-pretty text-text-2">{context}</p>
      <div className="mt-8">
        <ScoreBar score={score} segments={segments} />
      </div>
      {children ? <div className="mt-6 border-t border-line">{children}</div> : null}
    </div>
  );
}
