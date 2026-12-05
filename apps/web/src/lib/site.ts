/**
 * The site's public address, and the search-engine rules that depend on it.
 *
 * Big picture (round-2 plan §1 row 7 and §7): Adrian has no domain of its own yet. Until
 * it does, search engines are asked not to list any page, and there is no canonical
 * address, sitemap or structured data, so nothing points at a temporary address. Once
 * SITE_URL is set (e.g. "https://adrian.example"), the marketing pages (/, /checks,
 * /privacy) become indexable with canonical links and a WebSite description.
 *
 * SITE_URL is read on the server while the site is built: the marketing pages are built
 * ahead of time, so changing it needs a rebuild (deploy/web.Dockerfile passes it in as a
 * build argument). Pages about one scan, recent scans and watched sites are never
 * listed, whatever SITE_URL says: their folders' layout.tsx files say so.
 */
import type { Metadata } from "next";

/** The public address without a trailing slash, or null while there is none. */
export const SITE_URL: string | null = process.env.SITE_URL?.trim().replace(/\/+$/, "") || null;

/** The robots rule for the whole site: listable only once there is a real address. */
export const SITE_ROBOTS: Metadata["robots"] = SITE_URL ? { index: true, follow: true } : { index: false, follow: true };

/** Never list this page (a scan, a browser's own list, a watched site). */
export const NOINDEX: Metadata["robots"] = { index: false, follow: false };

/** A page's canonical link, only once the site has its real address. */
export function canonical(path: string): Pick<Metadata, "alternates"> {
  return SITE_URL ? { alternates: { canonical: path } } : {};
}

/** The schema.org WebSite description for search engines, or null while there is no address. */
export function websiteJsonLd(): string | null {
  if (!SITE_URL) return null;
  return JSON.stringify({
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: "Adrian",
    url: `${SITE_URL}/`,
    description: "Website privacy checks for India's DPDP Act.",
  });
}
