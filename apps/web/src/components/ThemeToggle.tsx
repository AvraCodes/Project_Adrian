/**
 * ThemeToggle: the sun / moon button in the header that switches light and dark.
 *
 * Big picture: until it is pressed the site follows the system setting (and keeps
 * following it if the system changes, e.g. at sunset). Pressing it picks the other theme
 * and remembers that in this browser (lib/theme.ts). The icon is chosen by CSS from
 * <html data-theme>, so the server-drawn button already shows the right one.
 */
"use client";

import { useEffect, useState } from "react";
import { applyTheme, chooseTheme, storedTheme, systemTheme, type Theme } from "@/lib/theme";

export function ThemeToggle() {
  // Unknown until the browser tells us (the server can't know the visitor's theme).
  const [theme, setTheme] = useState<Theme | null>(null);

  // Read the theme the <head> script picked, and follow system changes until the
  // visitor makes a choice of their own.
  useEffect(() => {
    setTheme(document.documentElement.dataset.theme === "dark" ? "dark" : "light");
    // Very old browsers (and test DOMs) have no matchMedia: then there is nothing to follow.
    if (typeof window.matchMedia !== "function") return;
    const system = window.matchMedia("(prefers-color-scheme: dark)");
    function onSystemChange() {
      if (storedTheme()) return;
      const next = systemTheme();
      applyTheme(next);
      setTheme(next);
    }
    system.addEventListener("change", onSystemChange);
    return () => system.removeEventListener("change", onSystemChange);
  }, []);

  function toggle() {
    const next: Theme = theme === "dark" ? "light" : "dark";
    chooseTheme(next);
    setTheme(next);
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
      title={theme === "dark" ? "Light mode" : "Dark mode"}
      className="inline-flex size-11 items-center justify-center rounded-control text-text-2 transition-colors duration-(--dur-fast) hover:text-text"
    >
      {/* Moon in light mode (press for dark), sun in dark mode (press for light). */}
      <svg viewBox="0 0 20 20" aria-hidden="true" className="theme-icon-moon size-5">
        <path
          d="M16.5 12.2A6.75 6.75 0 0 1 7.8 3.5a6.75 6.75 0 1 0 8.7 8.7Z"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinejoin="round"
        />
      </svg>
      <svg viewBox="0 0 20 20" aria-hidden="true" className="theme-icon-sun size-5">
        <g fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
          <circle cx="10" cy="10" r="3.5" />
          <path d="M10 1.75v1.5M10 16.75v1.5M1.75 10h1.5M16.75 10h1.5M4.17 4.17l1.06 1.06M14.77 14.77l1.06 1.06M4.17 15.83l1.06-1.06M14.77 5.23l1.06-1.06" />
        </g>
      </svg>
    </button>
  );
}
