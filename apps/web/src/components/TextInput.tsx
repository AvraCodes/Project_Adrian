/**
 * TextInput: a labelled single-line input with room for a hint and an error message.
 *
 * Big picture: the label is always visible (never only a placeholder), and an error is
 * linked to the input with aria-describedby so screen readers read it out. The border uses
 * the control line colour, which stays visible (3:1) on white and on black.
 */
import type { InputHTMLAttributes } from "react";

type TextInputProps = InputHTMLAttributes<HTMLInputElement> & {
  id: string;
  label: string;
  error?: string | null;
};

export function TextInput({ id, label, error, className = "", ...props }: TextInputProps) {
  const errorId = `${id}-error`;
  return (
    <div className="space-y-2">
      <label htmlFor={id} className="block text-body-sm font-semibold">
        {label}
      </label>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        {...props}
        className={`block min-h-12 w-full rounded-control border bg-surface px-4 text-body text-text placeholder:text-text-2 ${
          error ? "border-critical" : "border-line-control"
        } ${className}`}
      />
      {error ? (
        <p id={errorId} className="text-body-sm text-critical">
          {error}
        </p>
      ) : null}
    </div>
  );
}
