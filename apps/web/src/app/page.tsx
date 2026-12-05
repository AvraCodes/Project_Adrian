/**
 * Home page: say what Adrian does, prove it with a real-looking finding, and start a scan.
 *
 * Big picture (round-2 plan §1 rows 5 and 6): five sections, top to bottom, alternating
 * between the page colour and a grey band. Every line has to help a visitor decide to
 * type their address; anything else was cut (Avra, round 2).
 * 1. Hero: the deadline headline, one line on what Adrian does (naming the law), the
 *    address field with the terms under it, beside a line drawing of a page under a loupe.
 * 2. What you get: proof, the fix with a draft notice, and watching client sites, one
 *    sentence each over a small piece of a real report.
 * 3. What Adrian checks: every check as an icon and title in two groups, linking to /checks.
 * 4. Questions: six short answers, folded with <details> (no JavaScript).
 * 5. A closing call to action with the address field again.
 *
 * Rendered on the server; only the address form (ScanForm) and the recent-scan chips run
 * in the browser. The check list comes from GET /api/checks, refreshed at most hourly,
 * with the built-in list while the API is down (as during the build).
 */
import type { Metadata } from "next";
import Link from "next/link";
import { HairlineFigure } from "@/components/HairlineFigure";
import type { ReactNode } from "react";
import { CheckIcon } from "@/components/CheckIcon";
import { RecentScanChips } from "@/components/RecentScanChips";
import { ScanForm } from "@/components/ScanForm";
import { SeverityTag } from "@/components/SeverityTag";
import { listChecksCached } from "@/lib/api";
import { checkAnchor, type CheckSummary, FALLBACK_CHECKS, groupChecks } from "@/lib/checks";
import { canonical } from "@/lib/site";

export const metadata: Metadata = {
  ...canonical("/"),
  description:
    "Free during the pilot. Adrian checks your website's public pages against India's DPDP Act and shows the proof and the fix for every gap.",
};

// The check list is asked of the API at most once an hour.
export const revalidate = 3600;

export default async function HomePage() {
  const result = await listChecksCached();
  const checks: CheckSummary[] = result.ok ? result.data : FALLBACK_CHECKS;
  return (
    // Sections alternate between the page colour and a full-width grey band, so each one
    // reads as its own chapter without rules or boxes between them.
    <div>
      <Hero />
      <WhatYouGet />
      <ChecksGrid checks={checks} />
      <Questions />
      <ClosingCall />
    </div>
  );
}

/**
 * The headline (never animated: it is what the browser paints first), the support line
 * and form that rise once into place, and the loupe drawing beside them from 1024 px.
 */
function Hero() {
  return (
    <section
      aria-labelledby="home-heading"
      className="grid items-center gap-x-[clamp(3rem,5vw,6rem)] gap-y-12 pt-4 pb-20 sm:pt-10 sm:pb-28 lg:grid-cols-[minmax(0,1.12fr)_minmax(0,1fr)]"
    >
      <div>
        {/* Headline and intro sit close together (one thought); the form is a step away. The
            intro and the form share one width, so the column has one clean right edge. */}
        <h1 id="home-heading" className="max-w-[15ch] text-display text-balance lg:text-[clamp(3.25rem,1.6rem+2.6vw,4.5rem)]">
          Find the privacy gaps on your website before May 2027.
        </h1>
        <p className="rise mt-6 max-w-[36rem] text-title-3 font-normal text-pretty text-text-2">
          Adrian checks your public pages against India&rsquo;s DPDP Act&nbsp;2023 and
          Rules&nbsp;2025, then shows each gap with proof and a fix.
        </p>
        <div className="rise rise-later mt-10 max-w-[36rem]">
          <ScanForm id="site-url" />
          {/* The terms, right where a visitor decides whether to press the button. */}
          <p className="mt-3.5 text-body-sm text-text-2">Free during the pilot. No sign-up.</p>
          {/* Last in the column: it appears after loading only for returning visitors, and
              nothing below it moves when it does. */}
          <div className="mt-6 empty:hidden">
            <RecentScanChips />
          </div>
        </div>
      </div>
      <div className="rise-card">
        {/* Cropped to the drawing at rest, so the lines (not an empty frame) are centred on
            the text block beside them. When the pointer lifts the loupe it may rise a little
            past the crop; the figure lets it, rather than cutting it off. */}
        <HairlineFigure
          name="loupe"
          crop="40 81 320 205"
          label="A line drawing of a checkout page under a magnifying loupe that follows your pointer."
        />
      </div>
    </section>
  );
}

/** A section's heading. */
function SectionHead({ id, title }: { id: string; title: string }) {
  return (
    <h2 id={id} className="text-title-1 text-balance">
      {title}
    </h2>
  );
}

/** A small piece of the report, raised off the grey band. Decoration: the text below says it. */
function Fragment({ children }: { children: ReactNode }) {
  return (
    <div aria-hidden="true" className="flex h-44 flex-col justify-center gap-3 overflow-hidden rounded-card bg-surface px-6 text-body-sm shadow-raised">
      {children}
    </div>
  );
}

/** A tick or a triangle before a "what changed" row. */
function ChangeMark({ kind }: { kind: "fixed" | "new" }) {
  return kind === "fixed" ? (
    <svg viewBox="0 0 16 16" className="size-3.5 shrink-0">
      <path d="M3 8.5 6.5 12 13 4.5" fill="none" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="stroke-pass" />
    </svg>
  ) : (
    <svg viewBox="0 0 10 10" className="size-2.5 shrink-0 text-high">
      <path d="M5 .5 10 9.5H0z" fill="currentColor" />
    </svg>
  );
}

// Three promises, one sentence each (at most 14 words), each over a small piece of a real
// report so the claim is shown rather than told.
const OFFERS: { title: string; text: string; fragment: ReactNode }[] = [
  {
    title: "Every gap, with proof",
    text: "Each finding names the page and shows exactly what we saw.",
    fragment: (
      <>
        <div className="flex items-center gap-2">
          <SeverityTag severity="critical" />
          <span className="font-mono text-text-2">/newsletter</span>
        </div>
        <p className="font-semibold">Sign-up form collects data without a notice</p>
        <p className="flex gap-3 border-t border-line pt-3">
          <span className="w-16 shrink-0 text-text-2">Fields</span>
          <span className="truncate">name, email, phone</span>
        </p>
      </>
    ),
  },
  {
    title: "The fix, and a draft notice",
    text: "Plain steps for each gap, and a draft notice for your lawyer to finish.",
    fragment: (
      <>
        <p className="text-label text-text-2">How to fix</p>
        <p>Put a short notice next to the form, with a link to your privacy notice.</p>
        <p className="flex items-center justify-between gap-3 border-t border-line pt-3 font-semibold">
          Draft privacy notice
          <span className="rounded-full bg-warning-tint px-2.5 py-0.5 text-label text-warning">AI draft</span>
        </p>
      </>
    ),
  },
  {
    title: "Watch every client site",
    text: "Scheduled re-scans and what changed, for sites you or your client verify.",
    fragment: (
      <>
        <p className="text-label text-text-2">Since the last scan</p>
        <p className="flex items-center gap-2.5">
          <ChangeMark kind="fixed" />
          <span className="w-11 shrink-0 text-text-2">Fixed</span>
          <span className="truncate">Consent box was pre-ticked</span>
        </p>
        <p className="flex items-center gap-2.5">
          <ChangeMark kind="new" />
          <span className="w-11 shrink-0 text-text-2">New</span>
          <span className="truncate">Tracker loads before consent</span>
        </p>
      </>
    ),
  },
];

function WhatYouGet() {
  return (
    <section aria-labelledby="get-heading" className="band space-y-12 py-20 sm:py-28">
      <SectionHead id="get-heading" title="What you get" />
      <div className="grid gap-x-10 gap-y-14 md:grid-cols-2 xl:grid-cols-3">
        {OFFERS.map((offer) => (
          <div key={offer.title} className="space-y-6">
            <Fragment>{offer.fragment}</Fragment>
            <div className="space-y-1.5">
              <h3 className="text-title-3">{offer.title}</h3>
              <p className="max-w-[44ch] text-pretty text-text-2">{offer.text}</p>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

/**
 * Every check as a small tile (its icon and title) in the two certainty groups, each
 * linking to its entry on /checks. The tile's surface lifts a little under a mouse.
 */
function ChecksGrid({ checks }: { checks: CheckSummary[] }) {
  return (
    <section aria-labelledby="checks-heading" className="space-y-12 py-20 sm:py-28">
      <div className="flex flex-wrap items-baseline justify-between gap-x-8 gap-y-3">
        <SectionHead id="checks-heading" title="What Adrian checks" />
        <Link href="/checks" className="link-draw inline-flex items-center gap-1.5 font-semibold">
          How each check works
          <svg viewBox="0 0 12 12" aria-hidden="true" className="size-3">
            <path d="M4.5 2.5 8 6l-3.5 3.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </Link>
      </div>
      <div className="grid gap-x-12 gap-y-12 lg:grid-cols-[minmax(0,5fr)_minmax(0,8fr)]">
        {groupChecks(checks).map((group) => (
          <div key={group.certainty} className="space-y-4">
            <h3 className="text-title-3">{group.title}</h3>
            {/* Two tiles a row; on wide screens the smaller group (in the narrower column)
                goes to one a row, so both groups end at about the same height. */}
            <ul className={`grid gap-3 sm:grid-cols-2 ${group.checks.length <= 5 ? "lg:grid-cols-1" : ""}`}>
              {group.checks.map((check) => (
                <li key={check.id}>
                  <Link
                    href={`/checks#${checkAnchor(check.id)}`}
                    className="lift group block rounded-card text-text no-underline hover:text-text"
                  >
                    <span className="lift-surface flex min-h-14 items-center gap-3 rounded-card border border-line bg-surface px-4 py-3">
                      <CheckIcon id={check.id} className="size-5 text-text-2 transition-colors duration-(--dur-fast) group-hover:text-accent" />
                      <span className="text-body-sm font-medium text-pretty">{check.title}</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}

/*
 * Signed off by the compliance-analyst against docs/03-compliance/DPDP_CHECKS.md and the
 * official Act text (Gazette, 11 Aug 2023). The deadline answer says "May 2027" without a
 * day, as DPDP_CHECKS.md asks until the start dates are verified (L10).
 */
const QUESTIONS: { question: string; answer: string }[] = [
  {
    question: "Does this law apply to my business?",
    answer:
      "If your business collects personal data through its website, such as names, emails or phone numbers, the Act most likely applies. Which duties apply depends on how you use the data; a privacy lawyer can confirm.",
  },
  {
    question: "Is this legal advice?",
    answer:
      "No. Adrian finds gaps visible from outside your website and shows the proof. A clean report doesn’t mean you comply. Use it to fix gaps and to brief your lawyer.",
  },
  {
    question: "Do you touch or submit my forms?",
    answer:
      "No. Adrian reads up to 30 public pages like a visitor. It never types into or submits a form, never logs in, and respects robots.txt.",
  },
  {
    question: "Does it work on Shopify?",
    answer:
      "Yes, and on WordPress or your own code. If a site turns automated visitors away, the report says so.",
  },
  {
    question: "What does it cost?",
    answer: "Nothing during the pilot. No sign-up, no card.",
  },
  {
    // VERIFY: compliance-analyst. The eighteen months is in the PIB explainer (17 Nov 2025);
    // the Act's own start dates (commencement notification, reported as G.S.R. 843(E)) have
    // not been read on an official host yet. Clear once a person checks eGazette or MeitY.
    question: "What happens after May 2027?",
    answer:
      "The Rules give businesses eighteen months to get ready, so most duties Adrian checks apply from May 2027. Until then, a gap is something to fix, not yet a breach.",
  },
];

function Questions() {
  return (
    <section aria-labelledby="faq-heading" className="band grid gap-x-16 gap-y-10 py-20 sm:py-28 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
      <SectionHead id="faq-heading" title="Questions" />
      {/* Plain <details>: opens and closes without any JavaScript. */}
      <div className="divide-y divide-line border-y border-line">
        {QUESTIONS.map(({ question, answer }) => (
          <details key={question} className="group">
            <summary className="flex min-h-16 cursor-pointer list-none items-center justify-between gap-6 py-4 text-title-3 [&::-webkit-details-marker]:hidden">
              {question}
              {/* A plus that turns into a cross when the answer is open. */}
              <svg viewBox="0 0 16 16" aria-hidden="true" className="size-4 shrink-0 text-text-2 transition-transform duration-(--dur-mid) ease-(--ease-out) group-open:rotate-45 motion-reduce:transition-none">
                <path d="M8 2.5v11M2.5 8h11" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
              </svg>
            </summary>
            <p className="max-w-[65ch] pb-6 text-pretty text-text-2">{answer}</p>
          </details>
        ))}
      </div>
    </section>
  );
}

/** The closing call to action: one line and the address field again. */
function ClosingCall() {
  return (
    <section
      aria-labelledby="cta-heading"
      className="grid items-center gap-x-16 gap-y-8 pt-20 sm:pt-28 lg:grid-cols-[minmax(0,1fr)_minmax(0,34rem)]"
    >
      <h2 id="cta-heading" className="text-title-1 text-balance">
        See your website&rsquo;s gaps in a few minutes.
      </h2>
      <ScanForm id="cta-url" />
    </section>
  );
}
