/**
 * SiteHeader: the bar at the top of every page: the Adrian logo and the main places.
 *
 * Big picture: the logo goes home; the nav links go to the app's main places. The place
 * you are on is marked for everyone (darker text and an iris underline) and for screen
 * readers (aria-current="page"). On phones the links fold into a small "Menu" that opens
 * in place, closes with Escape, and closes by itself after you pick a page.
 *
 * The bar stays at the top while the page scrolls under it, translucent and blurred
 * (.header-glass in globals.css, with a solid fallback). At its right end, a sun / moon
 * button switches light and dark (ThemeToggle).
 */
"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";
import { Lockup } from "./Logo";
import { ThemeToggle } from "./ThemeToggle";

// The app's main places, in reading order. `match` says which paths count as "here".
const NAV = [
  { href: "/", label: "Check a site", match: (path: string) => path === "/" },
  { href: "/recent", label: "Recent scans", match: (path: string) => path === "/recent" },
  { href: "/monitors", label: "Watched sites", match: (path: string) => path.startsWith("/monitors") },
];

function NavLinks({ path, className }: { path: string; className: string }) {
  return (
    <ul className={className}>
      {NAV.map((item) => {
        const here = item.match(path);
        return (
          <li key={item.href}>
            <Link
              href={item.href}
              aria-current={here ? "page" : undefined}
              className={`inline-flex min-h-11 items-center text-body-sm no-underline transition-colors duration-(--dur-fast) hover:text-text ${
                here
                  ? "font-semibold text-text shadow-[inset_0_-2px_0_var(--color-accent)]"
                  : "text-text-2"
              }`}
            >
              {item.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

export function SiteHeader() {
  const path = usePathname() ?? "/";
  const menu = useRef<HTMLDetailsElement>(null);

  // Close the phone menu after navigating, and when Escape is pressed (then focus returns
  // to the "Menu" button, so keyboard users don't lose their place).
  useEffect(() => {
    if (menu.current) menu.current.open = false;
  }, [path]);
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Escape" || !menu.current?.open) return;
      menu.current.open = false;
      menu.current.querySelector("summary")?.focus();
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  return (
    <header className="header-glass sticky top-0 z-30 border-b border-line">
      <div className="mx-auto flex h-16 max-w-wide items-center justify-between px-gutter">
        <Link href="/" className="-m-2 inline-flex items-center p-2 text-text no-underline">
          <Lockup className="h-6 w-auto" title="Adrian, home" drawOnLoad />
        </Link>

        <div className="flex items-center gap-2 sm:gap-6">
          <nav aria-label="Main" className="hidden sm:block">
            <NavLinks path={path} className="flex items-center gap-8" />
          </nav>

          <ThemeToggle />

          <details ref={menu} className="relative sm:hidden">
            <summary className="group inline-flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-control px-3 text-body-sm font-semibold text-text [&::-webkit-details-marker]:hidden">
              Menu
              {/* A small chevron that turns over when the menu is open. */}
              <svg viewBox="0 0 12 12" aria-hidden="true" className="size-3 transition-transform duration-(--dur-fast) group-open:rotate-180">
                <path d="M2.5 4.5 6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </summary>
            <nav
              aria-label="Main"
              className="absolute right-0 z-10 mt-2 w-56 rounded-card border border-line bg-surface px-4 py-2 shadow-object"
            >
              <NavLinks path={path} className="flex flex-col" />
            </nav>
          </details>
        </div>
      </div>
    </header>
  );
}
