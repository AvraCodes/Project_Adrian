/**
 * Light and dark theme: which one is showing, and how a visitor's choice is remembered.
 *
 * Big picture: the page follows the visitor's system setting until they press the toggle in
 * the header (components/ThemeToggle.tsx). Their choice is kept in this browser only
 * (localStorage, nothing sent anywhere). The chosen theme is written on <html> as
 * `data-theme="light"` or `"dark"`; tokens.css swaps the colours on that attribute.
 *
 * THEME_SCRIPT runs in <head> before the page paints (layout.tsx), so a dark-mode visitor
 * never sees a white flash. It and applyTheme() below must stay in step.
 */

export type Theme = "light" | "dark";

export const THEME_STORAGE_KEY = "adrian-theme";

// The browser bar's colour for each theme: the same as --color-bg in tokens.css.
export const THEME_BAR_COLOURS: Record<Theme, string> = { light: "#FFFFFF", dark: "#121214" };

/** The theme the visitor picked, or null when they never pressed the toggle. */
export function storedTheme(): Theme | null {
  try {
    const value = localStorage.getItem(THEME_STORAGE_KEY);
    return value === "light" || value === "dark" ? value : null;
  } catch {
    return null; // storage blocked (private mode, strict settings): just follow the system
  }
}

/** The system's setting, used until the visitor chooses. */
export function systemTheme(): Theme {
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

/** Show a theme: mark <html> and recolour the browser bar to match. */
export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme;
  document.querySelectorAll('meta[name="theme-color"]').forEach((meta) => {
    meta.removeAttribute("media");
    meta.setAttribute("content", THEME_BAR_COLOURS[theme]);
  });
}

/** Remember the visitor's choice and show it. */
export function chooseTheme(theme: Theme): void {
  try {
    localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Can't remember it, but still show it for this visit.
  }
  applyTheme(theme);
}

// The same steps as storedTheme() + systemTheme() + applyTheme(), as plain JavaScript text
// for the inline <head> script (it runs before React and before any module loads). The key
// and colours are written out literally rather than spliced in, so the script is fixed text;
// theme.test.ts checks they still match THEME_STORAGE_KEY and THEME_BAR_COLOURS.
export const THEME_SCRIPT =
  '(function(){try{var t=localStorage.getItem("adrian-theme");if(t!=="light"&&t!=="dark"){t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"}document.documentElement.dataset.theme=t;var c=t==="dark"?"#121214":"#FFFFFF";document.querySelectorAll(\'meta[name="theme-color"]\').forEach(function(m){m.removeAttribute("media");m.setAttribute("content",c)})}catch(e){}})();';
