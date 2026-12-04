/**
 * Disclosure: a button that shows or hides a block of detail, e.g. "Evidence (3)".
 *
 * Big picture: reports are long, so proof and passed checks are folded until wanted. This
 * is the accessible version of a fold: a real button that says whether it is open
 * (aria-expanded) and which region it controls, with a chevron that turns. When printing,
 * the stylesheet opens every panel, so a PDF always carries the full evidence.
 *
 * `heading` wraps the button in a heading of that level, for folds that are sections
 * (e.g. "Passed (9)"), so the page outline stays intact.
 */
"use client";

import { type ReactNode, useId, useState } from "react";

type DisclosureProps = {
  label: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
  heading?: "h2" | "h3";
  labelClassName?: string;
};

export function Disclosure({
  label,
  children,
  defaultOpen = false,
  heading,
  labelClassName = "text-body-sm font-semibold text-accent",
}: DisclosureProps) {
  const [open, setOpen] = useState(defaultOpen);
  const panelId = useId();

  const button = (
    <button
      type="button"
      aria-expanded={open}
      aria-controls={panelId}
      onClick={() => setOpen((was) => !was)}
      className={`group -mx-2 inline-flex min-h-11 items-center gap-2 rounded-control px-2 text-left hover:bg-bg-alt print:min-h-0 ${labelClassName}`}
    >
      {/* The chevron points right when closed and down when open. */}
      <svg
        viewBox="0 0 12 12"
        aria-hidden="true"
        className={`size-3 shrink-0 transition-transform duration-(--dur-fast) print:hidden ${open ? "rotate-90" : ""}`}
      >
        <path d="M4.5 2.5 8 6l-3.5 3.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      {label}
    </button>
  );

  return (
    <div>
      {heading === "h2" ? <h2>{button}</h2> : heading === "h3" ? <h3>{button}</h3> : button}
      <div id={panelId} hidden={!open} className="disclosure-panel pt-3">
        {children}
      </div>
    </div>
  );
}
