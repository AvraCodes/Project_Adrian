/**
 * Button: the one button style in the app (accent fill), or a quiet outlined variant.
 *
 * Big picture: every action uses this, so buttons look and behave the same everywhere:
 * same size, same focus ring (from globals.css), a clear disabled state while busy.
 */
import type { ButtonHTMLAttributes } from "react";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "quiet" };

const VARIANTS = {
  primary: "bg-accent text-on-accent hover:bg-accent-hover border-accent",
  quiet: "bg-surface text-text hover:bg-background border-border",
};

export function Button({ variant = "primary", className = "", ...props }: ButtonProps) {
  return (
    <button
      {...props}
      className={`inline-flex min-h-11 items-center justify-center rounded-base border px-4 text-base font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${VARIANTS[variant]} ${className}`}
    />
  );
}
