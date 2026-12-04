/**
 * SeverityBadge: "Critical", "High", "Medium" or "Low", in its severity colour.
 *
 * Big picture: severity is never shown by colour alone: the word is always there, and the
 * colour only reinforces it (critical red, high orange, medium amber, low slate).
 */
import { SEVERITY_LABEL, type Severity } from "@/lib/report";

const TEXT: Record<Severity, string> = {
  critical: "text-critical border-critical",
  high: "text-high border-high",
  medium: "text-medium border-medium",
  low: "text-low border-low",
};

export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-body-sm font-medium ${TEXT[severity]}`}
    >
      {SEVERITY_LABEL[severity]}
    </span>
  );
}
