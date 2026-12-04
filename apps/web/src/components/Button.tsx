/**
 * Button and ButtonLink: every action in the app, in three weights and two sizes.
 *
 * Big picture: one look for every action, so people learn it once.
 * - primary:   iris fill. The one main action on a screen ("Check website", "Watch site").
 * - secondary: outlined with the control line. Supporting actions ("Download PDF").
 * - quiet:     text only. Low-stakes actions in lists ("Remove").
 * Size md is 44 px tall (a comfortable tap). Size sm is 36 px for toolbars, and still gets
 * a 44 px tap area from an invisible layer around it. ButtonLink looks the same but goes
 * somewhere (a link), so screen readers announce it correctly.
 */
import Link, { type LinkProps } from "next/link";
import type { AnchorHTMLAttributes, ButtonHTMLAttributes } from "react";

export type ButtonVariant = "primary" | "secondary" | "quiet";
export type ButtonSize = "md" | "sm";

const VARIANTS: Record<ButtonVariant, string> = {
  primary: "bg-accent text-on-accent hover:bg-accent-hover hover:text-on-accent",
  secondary:
    "bg-surface text-text shadow-[inset_0_0_0_1px_var(--color-line-control)] hover:bg-bg-alt hover:text-text",
  quiet: "bg-transparent text-accent hover:bg-accent-tint hover:text-accent-hover",
};

const SIZES: Record<ButtonSize, string> = {
  md: "min-h-11 px-5 text-body",
  // The ::before layer stretches the tap area to 44 px without making the button look bigger.
  sm: "min-h-9 px-4 text-body-sm before:absolute before:inset-x-0 before:-inset-y-1 before:content-['']",
};

/** The class list for a button-looking element; shared by Button and ButtonLink. */
export function buttonClasses(variant: ButtonVariant = "primary", size: ButtonSize = "md"): string {
  return [
    "relative inline-flex items-center justify-center gap-2 rounded-control font-semibold no-underline whitespace-nowrap",
    "transition-[background-color,color,transform] duration-(--dur-fast) ease-out",
    "motion-safe:active:scale-[.98] disabled:cursor-not-allowed disabled:opacity-50",
    VARIANTS[variant],
    SIZES[size],
  ].join(" ");
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
};

export function Button({ variant = "primary", size = "md", className = "", ...props }: ButtonProps) {
  return <button {...props} className={`${buttonClasses(variant, size)} ${className}`} />;
}

type ButtonLinkProps = LinkProps &
  Omit<AnchorHTMLAttributes<HTMLAnchorElement>, keyof LinkProps> & {
    variant?: ButtonVariant;
    size?: ButtonSize;
  };

export function ButtonLink({
  variant = "primary",
  size = "md",
  className = "",
  ...props
}: ButtonLinkProps) {
  return <Link {...props} className={`${buttonClasses(variant, size)} ${className}`} />;
}
