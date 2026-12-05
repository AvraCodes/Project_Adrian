/**
 * Root layout: the frame around every page.
 *
 * Big picture: sets the page language, title and sharing details, loads the global styles
 * (tokens + Tailwind) and the Inter font, and draws the same header (logo and main places),
 * main area and footer (the "not legal advice" line) around whatever page is shown. Each
 * page picks its own reading width inside the main area.
 *
 * The favicon, app icons, sharing image and web manifest are files next to this one
 * (icon.svg, apple-icon.tsx, opengraph-image.tsx, manifest.ts); Next.js adds
 * the right <link> and <meta> tags for them, so none are written by hand here.
 */
import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { SITE_ROBOTS, SITE_URL, websiteJsonLd } from "@/lib/site";
import { THEME_BAR_COLOURS, THEME_SCRIPT } from "@/lib/theme";
import "@/styles/globals.css";

// Inter for visitors without Apple's system font. next/font downloads it once at build
// time and serves it from our own site, so visitors make no request to Google (we practise
// what we sell: no third parties on our own pages).
const inter = Inter({ subsets: ["latin"], display: "swap", variable: "--font-inter" });

// The words are brand-neutral ("website checks") so they still fit when Security arrives;
// "privacy" stays in the description while it is the only module (ADR-0027).
// Until the site has its own address (SITE_URL), every page asks not to be listed
// (lib/site.ts); once it does, links and sharing images resolve against it.
export const metadata: Metadata = {
  ...(SITE_URL ? { metadataBase: new URL(SITE_URL) } : {}),
  robots: SITE_ROBOTS,
  title: { default: "Adrian: website privacy checks for India", template: "%s · Adrian" },
  description:
    "Paste a website address. Adrian reads up to 30 public pages and shows where the site falls short of India's DPDP Act, with proof and fixes.",
  applicationName: "Adrian",
  openGraph: { siteName: "Adrian", type: "website" },
  twitter: { card: "summary_large_image" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  // Matches --color-bg in tokens.css. The <head> script replaces both with the colour of
  // the theme actually shown, once the visitor has picked one with the toggle.
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: THEME_BAR_COLOURS.light },
    { media: "(prefers-color-scheme: dark)", color: THEME_BAR_COLOURS.dark },
  ],
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const jsonLd = websiteJsonLd();
  return (
    // suppressHydrationWarning: the <head> script sets data-theme before React loads, so
    // <html> differs from the server's copy on purpose.
    <html lang="en" className={inter.variable} suppressHydrationWarning>
      <head>
        {/* Picks light or dark before the first paint (lib/theme.ts), so there is no flash. */}
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="flex min-h-screen flex-col bg-bg text-text antialiased">
        {/* Lets keyboard and screen-reader users jump past the header. Hidden until focused. */}
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-20 focus:rounded-control focus:bg-surface focus:px-4 focus:py-2"
        >
          Skip to content
        </a>

        <SiteHeader />

        <main id="main" className="mx-auto w-full max-w-wide flex-1 px-gutter pt-12 pb-24 sm:pt-16">
          {children}
        </main>

        <SiteFooter />

        {/* What the site is, for search engines; only once it has its real address. */}
        {jsonLd ? <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd }} /> : null}
      </body>
    </html>
  );
}
