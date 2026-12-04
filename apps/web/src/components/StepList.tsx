/**
 * StepList: a scan's stage line: "Finding pages → Reading pages 7 of 18 → Checking → Scoring".
 *
 * Big picture: a scan takes a few minutes. Naming the steps and marking where it is shows
 * that work is happening and how far along it is, which is calmer than a spinner. Each
 * step is done (a tick), happening now (a filled dot in the accent), or still to come (an
 * outline). On phones the steps sit two by two; from 640 px they run in one line, joined
 * by short rules. The current step carries aria-current="step". This list is not a live
 * region: the scan page announces stage changes once, separately, so screen readers aren't
 * told every page count.
 */
import type { ReactNode } from "react";

export type Step = { label: string; detail?: ReactNode };

type StepState = "done" | "current" | "todo";

/** The small circle before each step. */
function StepMarker({ state }: { state: StepState }) {
  if (state === "done") {
    return (
      <span className="grid size-5 shrink-0 place-items-center rounded-full bg-text text-bg">
        <svg viewBox="0 0 16 16" aria-hidden="true" className="size-2.5">
          <path d="M3 8.5 6.5 12 13 4.5" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
    );
  }
  if (state === "current") {
    return (
      <span className="grid size-5 shrink-0 place-items-center rounded-full border-2 border-accent">
        <span className="size-2 rounded-full bg-accent" />
      </span>
    );
  }
  return <span className="size-5 shrink-0 rounded-full border border-line-control" />;
}

/** `current` is the index of the step happening now; -1 means none has started. */
export function StepList({ steps, current }: { steps: Step[]; current: number }) {
  return (
    <ol className="grid grid-cols-2 gap-x-6 gap-y-3 sm:flex sm:flex-wrap sm:items-center sm:gap-x-3">
      {steps.map((step, index) => {
        const state: StepState = index < current ? "done" : index === current ? "current" : "todo";
        return (
          <li key={step.label} aria-current={state === "current" ? "step" : undefined} className="flex items-center gap-3">
            {/* The short rule joining this step to the one before (one line only). */}
            {index > 0 ? (
              <span aria-hidden="true" className={`hidden h-px w-6 sm:block ${index <= current ? "bg-text" : "bg-line-control"}`} />
            ) : null}
            <StepMarker state={state} />
            <span
              className={`min-w-0 text-body-sm sm:whitespace-nowrap ${
                state === "current" ? "font-semibold text-text" : state === "done" ? "text-text" : "text-text-2"
              }`}
            >
              {step.label}
              {state === "current" && step.detail ? <span className="font-normal text-text-2 tabular-nums"> {step.detail}</span> : null}
              {state === "done" ? <span className="sr-only"> (done)</span> : null}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
