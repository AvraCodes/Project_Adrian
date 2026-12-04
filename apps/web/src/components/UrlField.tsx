/**
 * UrlField: the home page's one job: a website address and the button that checks it.
 *
 * Big picture: the field and its button share one raised shell, so they read as a single
 * control, the main tool on the page; a globe says it wants a website. On narrow phones
 * the button drops under the field. The label is announced to screen readers (the
 * placeholder and the button already say what to type for sighted visitors). A problem,
 * such as an address Adrian won't scan or a site that can't be reached, appears right
 * under the field, is linked to it, and is read out as soon as it appears.
 */
import type { InputHTMLAttributes } from "react";
import { Button } from "./Button";

type UrlFieldProps = Omit<InputHTMLAttributes<HTMLInputElement>, "id"> & {
  id: string;
  label: string;
  buttonLabel: string;
  busy?: boolean;
  busyLabel?: string;
  error?: string | null;
};

export function UrlField({ id, label, buttonLabel, busy = false, busyLabel, error, ...input }: UrlFieldProps) {
  const errorId = `${id}-error`;
  return (
    <div className="space-y-3">
      {/* One raised shell holds a globe (this is a website address), the field and the
          button. The button's corners sit 6 px inside the shell's, so the two curves nest.
          The edge darkens on hover and turns iris with a soft halo while you type. */}
      <div
        className={`group flex flex-col gap-2 rounded-field border bg-surface p-1.5 shadow-raised transition-[border-color,box-shadow] duration-(--dur-fast) min-[480px]:flex-row min-[480px]:items-center ${
          error ? "border-critical" : "border-line hover:border-line-control"
        } focus-within:border-accent focus-within:shadow-[0_0_0_4px_var(--color-accent-tint)]`}
      >
        <label htmlFor={id} className="sr-only">
          {label}
        </label>
        <div className="flex min-w-0 flex-1 items-center">
          <svg
            viewBox="0 0 20 20"
            aria-hidden="true"
            className="ml-3 size-5 shrink-0 text-text-2 transition-colors duration-(--dur-fast) group-focus-within:text-accent"
          >
            <g fill="none" stroke="currentColor" strokeWidth="1.4">
              <circle cx="10" cy="10" r="7.25" />
              <path d="M2.75 10h14.5M10 2.75c2 2.1 3 4.5 3 7.25s-1 5.15-3 7.25c-2-2.1-3-4.5-3-7.25s1-5.15 3-7.25Z" />
            </g>
          </svg>
          <input
            id={id}
            type="text"
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? errorId : undefined}
            {...input}
            className="min-h-13 min-w-0 flex-1 bg-transparent px-3 text-title-3 font-normal text-text placeholder:text-text-2/70 focus-visible:shadow-none focus-visible:outline-none"
          />
        </div>
        <Button type="submit" disabled={busy} className="min-h-13 px-6 min-[480px]:shrink-0">
          {busy ? (busyLabel ?? buttonLabel) : buttonLabel}
        </Button>
      </div>
      <p id={errorId} role="alert" className="text-body-sm text-critical empty:hidden">
        {error ?? ""}
      </p>
    </div>
  );
}
