/**
 * The page people see when a link leads nowhere (a mistyped address, an old path).
 *
 * Big picture: Next.js shows this inside the normal header and footer whenever no route
 * matches, so a wrong link still looks like Adrian and offers a way on.
 */
import type { Metadata } from "next";
import Link from "next/link";
import { ButtonLink } from "@/components/Button";
import { NOINDEX } from "@/lib/site";

export const metadata: Metadata = { title: "Page not found", robots: NOINDEX };

export default function NotFound() {
  return (
    <section aria-labelledby="not-found-heading" className="mx-auto max-w-content space-y-6 py-8">
      <h1 id="not-found-heading" className="text-title-1">
        We couldn&rsquo;t find that page.
      </h1>
      <p className="text-text-2">The link may be mistyped, or the page has moved.</p>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <ButtonLink href="/">Check a site</ButtonLink>
        <Link href="/checks" className="text-body-sm">
          See what Adrian checks
        </Link>
      </div>
    </section>
  );
}
