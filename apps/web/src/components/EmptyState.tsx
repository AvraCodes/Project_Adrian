/**
 * EmptyState: what a section says when it has nothing to show, and what to do next.
 */
export function EmptyState({ children }: { children: React.ReactNode }) {
  return <p className="rounded-base border border-dashed border-border px-4 py-6 text-muted">{children}</p>;
}
