/**
 * SiteFooter: the short line at the bottom of every page.
 *
 * Big picture: says once, everywhere, that Adrian finds gaps and is not legal advice
 * (CLAUDE.md rule 5), and links to how Adrian handles data. Reports repeat the full note in
 * their own "About this report" section, so the footer stays to one line.
 */
import Link from "next/link";
import { Mark } from "./Logo";

export function SiteFooter() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto flex max-w-wide flex-col gap-4 px-gutter py-8 text-body-sm text-text-2 sm:flex-row sm:items-center sm:justify-between">
        <p className="flex items-center gap-3">
          <Mark className="size-5 shrink-0 text-text" title="" />
          Adrian finds gaps. It is not legal advice.
        </p>
        <nav aria-label="Footer" className="flex flex-wrap gap-x-6 gap-y-2">
          <Link href="/checks" className="text-text-2 hover:text-text">
            What Adrian checks
          </Link>
          <Link href="/privacy" className="text-text-2 hover:text-text">
            How Adrian handles data
          </Link>
        </nav>
      </div>
    </footer>
  );
}
