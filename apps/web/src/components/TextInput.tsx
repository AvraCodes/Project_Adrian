/**
 * TextInput: a labelled single-line input with room for an error message.
 *
 * Big picture: the label is always visible (never only a placeholder), and an error is
 * linked to the input with aria-describedby so screen readers read it out.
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
      <label htmlFor={id} className="block font-medium">
        {label}
      </label>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        {...props}
        className={`block min-h-11 w-full rounded-base border bg-surface px-3 text-base ${
          error ? "border-error" : "border-border"
        } ${className}`}
      />
      {error ? (
        <p id={errorId} className="text-sm text-error">
          {error}
        </p>
      ) : null}
    </div>
  );
}
