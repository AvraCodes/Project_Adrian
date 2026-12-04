/**
 * Layout for /recent: the scans this browser has run.
 *
 * Big picture: the list lives in the visitor's own browser, so there is nothing here for a
 * search engine; it is asked never to list the page (round-2 plan §1 row 7).
 */
import type { Metadata } from "next";
import type { ReactNode } from "react";
import { NOINDEX } from "@/lib/site";

export const metadata: Metadata = { title: "Recent scans", robots: NOINDEX };

export default function RecentLayout({ children }: { children: ReactNode }) {
  return children;
}
