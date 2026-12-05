/**
 * SeverityTag: "Critical", "High", "Medium" or "Low", as a small tinted tag.
 *
 * Big picture: severity is never shown by colour alone. Each level has its own shape
 * (diamond, triangle, disc, ring), its word, and its colour, so it reads in black-and-white
 * print, for colour-blind readers and for screen readers (which hear the word). The shapes
 * are also exported for the score bar's legend and "Fix these first" rows.
 */
import { SEVERITY_LABEL, type Severity } from "@/lib/report";

// Text and background per level; both are tokens, so dark mode follows automatically.
const TONE: Record<Severity, string> = {
  critical: "bg-critical-tint text-critical",
  high: "bg-high-tint text-high",
  medium: "bg-medium-tint text-medium",
  low: "bg-low-tint text-low",
};

/** The shape for a severity level, drawn in the current text colour (10 × 10 units). */
export function SeverityShape({ severity, className = "size-2.5" }: { severity: Severity; className?: string }) {
  return (
    <svg viewBox="0 0 10 10" aria-hidden="true" className={`shrink-0 ${className}`}>
      {severity === "critical" ? <path d="M5 0 10 5 5 10 0 5z" fill="currentColor" /> : null}
      {severity === "high" ? <path d="M5 .5 10 9.5H0z" fill="currentColor" /> : null}
      {severity === "medium" ? <circle cx="5" cy="5" r="4.2" fill="currentColor" /> : null}
      {severity === "low" ? (
        <circle cx="5" cy="5" r="3.4" fill="none" stroke="currentColor" strokeWidth="1.6" />
      ) : null}
    </svg>
  );
}

export function SeverityTag({ severity }: { severity: Severity }) {
  return (
    <span
      className={`inline-flex min-h-6 items-center gap-1.5 rounded-full px-2.5 text-label ${TONE[severity]}`}
    >
      <SeverityShape severity={severity} />
      {SEVERITY_LABEL[severity]}
    </span>
  );
}
