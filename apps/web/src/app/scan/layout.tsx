/**
 * Layout for /scan/…: one scan's live progress and report.
 *
 * Big picture: a report belongs to whoever ran the scan, so search engines are asked never
 * to list it (round-2 plan §1 row 7). robots.txt deliberately doesn't block the folder:
 * a crawler has to be able to open the page to read this "noindex".
 */
import type { Metadata } from "next";
import type { ReactNode } from "react";
import { NOINDEX } from "@/lib/site";

export const metadata: Metadata = { title: "Scan report", robots: NOINDEX };

export default function ScanLayout({ children }: { children: ReactNode }) {
  return children;
}
