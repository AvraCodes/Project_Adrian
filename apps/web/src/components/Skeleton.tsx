/**
 * Skeleton: quiet grey blocks that stand in for content while it loads.
 *
 * Big picture: instead of "Loading…" sentences that jump when the real content arrives,
 * we draw the rough shape of what is coming. The blocks breathe gently (globals.css) unless
 * the visitor prefers reduced motion. Screen readers hear the label once, not the blocks.
 */
type SkeletonProps = { label: string; lines?: number; className?: string };

export function Skeleton({ label, lines = 3, className = "" }: SkeletonProps) {
  return (
    <div role="status" aria-label={label} className={`space-y-3 ${className}`}>
      {Array.from({ length: lines }, (_, i) => (
        <div
          key={i}
          aria-hidden="true"
          // Every third line is shorter, so the block reads as text rather than a grid.
          className={`skeleton h-4 rounded-full bg-bg-alt ${i % 3 === 2 ? "w-2/3" : "w-full"}`}
        />
      ))}
    </div>
  );
}
