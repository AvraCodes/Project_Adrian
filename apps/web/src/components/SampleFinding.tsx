/**
 * SampleFinding: the home page hero's proof: one finding, as a report shows it.
 *
 * Big picture: rather than describe Adrian, the hero shows what it hands you: a certain
 * "Problem" (a consent box ticked before the visitor chose) on the made-up shop.example,
 * with a picture of the page, the evidence and the fix. The picture is a small drawing in
 * SVG, not a screenshot file, so it costs nothing to load and the headline stays the
 * largest thing to paint (round-2 plan §7). In the drawing, Adrian's lens glides once from
 * the top of the page to the ticked box and stays there; with reduced motion it is simply
 * there. Beside the headline (from 1024 px) the card keeps a fixed minimum height, so
 * nothing moves as fonts load.
 */
import type { ReactNode } from "react";
import type { FindingOut } from "@/lib/api";
import { pagePath } from "@/lib/report";
import { CertaintyTag } from "./CertaintyTag";
import { SeverityTag } from "./SeverityTag";

/** A checkout page drawn in outline: two fields, a ticked box, a button and an order summary. */
function CheckoutThumbnail() {
  return (
    <svg viewBox="0 0 320 160" aria-hidden="true" className="block h-auto w-full">
      {/* Browser bar with the address. */}
      <rect width="320" height="22" className="fill-surface" />
      <g className="fill-line-control">
        <circle cx="12" cy="11" r="2.5" />
        <circle cx="20" cy="11" r="2.5" />
        <circle cx="28" cy="11" r="2.5" />
      </g>
      <rect x="44" y="6" width="120" height="10" rx="5" className="fill-bg-alt" />
      <path d="M0 22.5h320" className="stroke-line" />
      {/* The checkout form on the left. */}
      <g className="fill-line-control">
        <rect x="18" y="36" width="70" height="7" rx="3.5" />
      </g>
      <g className="fill-surface stroke-line-control">
        <rect x="18.5" y="52.5" width="171" height="17" rx="4" />
        <rect x="18.5" y="76.5" width="171" height="17" rx="4" />
      </g>
      {/* Adrian's lens, coming to rest on the ticked box (drawn first, so the box sits on top). */}
      <g className="lens-land">
        <circle cx="24" cy="109" r="15" className="fill-accent-tint stroke-accent" strokeWidth="2.5" />
      </g>
      {/* The pre-ticked consent box and its label. */}
      <rect x="18" y="103" width="12" height="12" rx="3" className="fill-text" />
      <path d="M21 109.2 23.4 111.6 27.2 106.6" fill="none" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="stroke-bg" />
      <rect x="37" y="106.5" width="92" height="5" rx="2.5" className="fill-line-control" />
      <rect x="18" y="128" width="72" height="18" rx="4" className="fill-accent" />
      {/* The order summary on the right. */}
      <rect x="206.5" y="36.5" width="97" height="109" rx="6" className="fill-surface stroke-line" />
      <g className="fill-line">
        <rect x="216" y="48" width="50" height="5" rx="2.5" />
        <rect x="216" y="62" width="78" height="4" rx="2" />
        <rect x="216" y="72" width="64" height="4" rx="2" />
        <rect x="216" y="82" width="70" height="4" rx="2" />
        <rect x="216" y="124" width="78" height="7" rx="3.5" />
      </g>
    </svg>
  );
}

/** A label-and-value row, as in a report's evidence. */
function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="contents">
      <dt className="text-text-2">{label}</dt>
      <dd className="min-w-0">{children}</dd>
    </div>
  );
}

export function SampleFinding({ finding, site }: { finding: FindingOut; site: string }) {
  const path = pagePath(finding.page_url) ?? "/";
  const label = typeof finding.evidence.label === "string" ? finding.evidence.label : null;
  return (
    <figure className="space-y-4">
      <div className="space-y-5 rounded-object bg-surface p-5 shadow-object sm:p-6 lg:min-h-[34rem]">
        <div className="overflow-hidden rounded-card border border-line bg-bg-alt">
          <CheckoutThumbnail />
        </div>
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <SeverityTag severity={finding.severity} />
            <CertaintyTag result={finding.result} />
            <span translate="no" className="font-mono text-body-sm text-text-2">
              {path}
            </span>
          </div>
          <p className="text-title-3">{finding.title}</p>
          <p className="text-body-sm text-pretty text-text-2">{finding.summary}</p>
        </div>
        <dl className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-x-4 gap-y-1.5 border-t border-line pt-4 text-body-sm">
          {label ? <Row label="Field label">{label}</Row> : null}
          <Row label="How to fix">{finding.fix}</Row>
        </dl>
      </div>
      <figcaption className="text-body-sm text-text-2">
        Sample report for <span translate="no">{site}</span>, a made-up shop.
      </figcaption>
    </figure>
  );
}
