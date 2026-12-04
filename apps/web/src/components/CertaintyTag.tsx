/**
 * CertaintyTag: "Problem" or "Needs review": how sure Adrian is about a finding.
 *
 * Big picture: certainty is a separate signal from severity (audit H4). A problem Adrian
 * can prove gets a solid outline; one that needs a person to confirm gets a dashed outline.
 * The same solid-or-dashed idea is used for the finding card's left edge and the score
 * bar's hatched segments, so a reader learns it once. The word is always there too.
 */
import type { Result } from "@/lib/report";

export const CERTAINTY_LABEL: Partial<Record<Result, string>> = {
  fail: "Problem",
  needs_review: "Needs review",
};

export function CertaintyTag({ result }: { result: Result }) {
  const label = CERTAINTY_LABEL[result];
  if (!label) return null;
  const outline = result === "fail" ? "border-solid" : "border-dashed";
  return (
    <span
      className={`inline-flex min-h-6 items-center rounded-full border border-line-control px-2.5 text-label font-medium text-text ${outline}`}
    >
      {label}
    </span>
  );
}
