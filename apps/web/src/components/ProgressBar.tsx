/**
 * ProgressBar: how far a scan has got, as "pages checked of pages found".
 *
 * Big picture: while the crawler is still finding pages there is no total yet, so the bar
 * shows a short moving segment instead of a fake percentage. Screen readers get the numbers.
 */
type ProgressBarProps = { done: number; total: number; label: string };

export function ProgressBar({ done, total, label }: ProgressBarProps) {
  const known = total > 0;
  const percent = known ? Math.min(100, Math.round((done / total) * 100)) : 0;
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={known ? total : undefined}
      aria-valuenow={known ? done : undefined}
      className="h-2 w-full overflow-hidden rounded-full border border-border bg-surface"
    >
      <div
        className={`h-full bg-accent ${known ? "transition-[width] duration-500" : "progress-unknown w-1/4"}`}
        style={known ? { width: `${percent}%` } : undefined}
      />
    </div>
  );
}
