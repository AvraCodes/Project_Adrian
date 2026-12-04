/**
 * Layout for /monitors/…: the sites this browser watches, and each one's history.
 *
 * Big picture: watched sites are private to whoever verified them, so search engines are
 * asked never to list these pages (round-2 plan §1 row 7).
 */
import type { Metadata } from "next";
import type { ReactNode } from "react";
import { NOINDEX } from "@/lib/site";

export const metadata: Metadata = { title: "Watched sites", robots: NOINDEX };

export default function MonitorsLayout({ children }: { children: ReactNode }) {
  return children;
}
