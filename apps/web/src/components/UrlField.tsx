/**
 * UrlField: the home page's one job: a website address and the button that checks it.
 *
 * Big picture: the field and its button share one rounded shell, so they read as a single
 * control; on narrow phones they stack. The label is announced to screen readers (the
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
      <div
        className={`flex flex-col gap-2 rounded-field border bg-surface p-1.5 min-[480px]:flex-row min-[480px]:items-center ${
          error ? "border-critical" : "border-line-control"
        } focus-within:border-accent focus-within:shadow-[0_0_0_4px_var(--color-accent-tint)]`}
      >
        <label htmlFor={id} className="sr-only">
          {label}
        </label>
        <input
          id={id}
          type="text"
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          {...input}
          className="min-h-11 min-w-0 flex-1 rounded-control bg-transparent px-3 text-body text-text placeholder:text-text-2 focus-visible:outline-none"
        />
        <Button type="submit" disabled={busy} className="min-[480px]:shrink-0">
          {busy ? (busyLabel ?? buttonLabel) : buttonLabel}
        </Button>
      </div>
      <p id={errorId} role="alert" className="text-body-sm text-critical empty:hidden">
        {error ?? ""}
      </p>
    </div>
  );
}
