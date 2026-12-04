/**
 * EmptyState: what a section says when it has nothing to show, and what to do next.
 *
 * Big picture: an empty list is a moment to point somewhere, not a dead end. `neutral`
 * is a dashed outline ("nothing here yet"); `positive` is a pale green panel ("nothing
 * wrong found"). An optional action (usually a ButtonLink) sits under the words.
 */
import type { ReactNode } from "react";

type EmptyStateProps = {
  children: ReactNode;
  tone?: "neutral" | "positive";
  action?: ReactNode;
};

export function EmptyState({ children, tone = "neutral", action }: EmptyStateProps) {
  const look =
    tone === "positive"
      ? "bg-pass-tint text-text"
      : "border border-dashed border-line-control text-text-2";
  return (
    <div className={`space-y-4 rounded-card px-6 py-6 ${look}`}>
      <div>{children}</div>
      {action ? <div>{action}</div> : null}
    </div>
  );
}
