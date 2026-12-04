/**
 * Root layout: the frame around every page.
 *
 * Big picture: sets the page language and title, loads the global styles (tokens +
 * Tailwind), and draws the same header (Adrian wordmark), main column and footer
 * (the "not legal advice" disclaimer) around whatever page is being shown.
 */
import type { Metadata, Viewport } from "next";
import Link from "next/link";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: "Adrian — DPDP website checks",
  description:
    "Adrian scans a public website for gaps against India's Digital Personal Data Protection Act 2023 and DPDP Rules 2025.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col bg-background text-text antialiased">
        {/* Lets keyboard and screen-reader users jump past the header. Hidden until focused. */}
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:rounded-base focus:bg-surface focus:px-3 focus:py-2"
        >
          Skip to content
        </a>

        <header className="border-b border-border bg-surface">
          <div className="mx-auto flex max-w-content items-center justify-between px-4 py-4">
            <Link
              href="/"
              className="text-lg font-semibold tracking-tight text-text no-underline hover:text-text"
            >
              Adrian
            </Link>
            <Link href="/monitors" className="text-sm">
              Watched sites
            </Link>
          </div>
        </header>

        <main id="main" className="mx-auto w-full max-w-content flex-1 px-4 py-10">
          {children}
        </main>

        <footer className="border-t border-border">
          <p className="mx-auto max-w-content px-4 py-6 text-sm text-muted">
            Adrian finds compliance gaps. It is not legal advice.
          </p>
        </footer>
      </body>
    </html>
  );
}
