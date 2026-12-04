/**
 * Callout: a short boxed note that needs to be seen, in one of three tones.
 *
 * Big picture: Adrian has a few messages people must not miss ("this scan is incomplete",
 * "this draft was written by AI", "our checks were updated"). They all use this one
 * component, so they look the same everywhere instead of six slightly different boxes.
 * - warning:  amber. Something limits how far you can trust what follows.
 * - info:     blue. Useful context, nothing wrong.
 * - positive: green. Good news, e.g. "nothing found".
 * The tone is carried by a small glyph and the left edge as well as colour. Pass `role`
 * ("note", "alert" or "status") when screen readers should treat it specially.
 */
import type { HTMLAttributes, ReactNode } from "react";

export type CalloutTone = "warning" | "info" | "positive";

const TONE: Record<CalloutTone, { box: string; glyph: ReactNode }> = {
  warning: {
    box: "border-l-warning bg-warning-tint",
    // A small triangle: "take care".
    glyph: <path d="M8 1.5 15 14H1z" className="fill-warning" />,
  },
  info: {
    box: "border-l-info bg-info-tint",
    // A plain disc: "for your information".
    glyph: <circle cx="8" cy="8" r="6.5" className="fill-info" />,
  },
  positive: {
    box: "border-l-pass bg-pass-tint",
    glyph: (
      <path
        d="M2.5 8.5 6.5 12 13.5 4"
        fill="none"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="stroke-pass"
      />
    ),
  },
};

type CalloutProps = HTMLAttributes<HTMLDivElement> & {
  tone?: CalloutTone;
  title?: string;
  children: ReactNode;
};

export function Callout({ tone = "info", title, children, className = "", ...props }: CalloutProps) {
  const { box, glyph } = TONE[tone];
  return (
    <div
      {...props}
      className={`flex gap-3 rounded-control border-l-4 px-4 py-3 text-body text-text ${box} ${className}`}
    >
      <svg viewBox="0 0 16 16" aria-hidden="true" className="mt-1.5 size-3.5 shrink-0">
        {glyph}
      </svg>
      <div className="min-w-0 space-y-1">
        {title ? <p className="font-semibold">{title}</p> : null}
        <div>{children}</div>
      </div>
    </div>
  );
}
