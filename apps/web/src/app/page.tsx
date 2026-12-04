/**
 * Home page: say what Adrian does, prove it with a real-looking finding, and start a scan.
 *
 * Big picture (round-2 plan §1 rows 5 and 6): five sections, top to bottom.
 * 1. Hero: the deadline headline, one support line, the address field, and beside it one
 *    finding exactly as a report shows it (a sample on the made-up shop.example).
 * 2. What you get: the proof, the fix with a draft notice, and watching client sites,
 *    each shown with a small piece of the real report rather than an icon.
 * 3. What Adrian checks: every check's title in two groups, linking to its entry on /checks.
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
import { CertaintyTag } from "@/components/CertaintyTag";
import { CheckIcon } from "@/components/CheckIcon";
import { RecentScanChips } from "@/components/RecentScanChips";
import { ScanForm } from "@/components/ScanForm";
import { SeverityTag } from "@/components/SeverityTag";
import { listChecksCached } from "@/lib/api";
import { checkAnchor, type CheckSummary, FALLBACK_CHECKS, groupChecks } from "@/lib/checks";

export const metadata: Metadata = {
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
 * and form that rise once into place, and the sample finding beside them from 1024 px.
 */
function Hero() {
  return (
    <section
      aria-labelledby="home-heading"
      className="grid items-center gap-x-[clamp(3rem,7vw,8rem)] gap-y-16 pb-20 sm:pb-28 lg:grid-cols-[minmax(0,1fr)_minmax(0,31rem)] xl:grid-cols-[minmax(0,1fr)_minmax(0,34rem)] min-[1600px]:grid-cols-[minmax(0,1fr)_minmax(0,40rem)]"
    >
      <div className="space-y-8">
        {/* The one label above the headline: which law, in the accent's dot. */}
        <p className="inline-flex items-center gap-2.5 text-label text-text-2">
          <span aria-hidden="true" className="size-1.5 rounded-full bg-accent" />
          DPDP Act 2023 &middot; Rules 2025
        </p>
        <h1 id="home-heading" className="max-w-[17ch] text-display text-balance">
          Find the privacy gaps on your website before May 2027.
        </h1>
        <p className="rise max-w-[46ch] text-title-3 font-normal text-pretty text-text-2">
          Free during the pilot, no sign-up. We check your public pages against India&rsquo;s DPDP
          Act and show the proof and the fix for every gap.
        </p>
        <div className="rise rise-later max-w-[34rem] space-y-4">
          <ScanForm id="site-url" />
          <p className="text-body-sm text-text-2">
            Public pages only. We never fill in or submit your forms.{" "}
            <Link href="/privacy" className="text-text-2 hover:text-text">
              How Adrian handles data
            </Link>
          </p>
          {/* Last in the column: it appears after loading only for returning visitors, and
              nothing below it moves when it does. */}
          <RecentScanChips />
        </div>
      </div>
      <div className="rise-card">
        <HairlineFigure
          name="loupe"
          label="A line drawing of a checkout page under a magnifying loupe that follows your pointer."
        />
      </div>
    </section>
  );
}

/** A section's heading and its one-line introduction. */
function SectionHead({ id, title, children }: { id: string; title: string; children?: ReactNode }) {
  return (
    <div className="max-w-[46rem] space-y-3">
      <h2 id={id} className="text-title-1 text-balance">
        {title}
      </h2>
      {children ? <p className="text-text-2 text-pretty">{children}</p> : null}
    </div>
  );
}

/** A small piece of the report, raised off the grey band. Decoration: the text beside it says it. */
function Fragment({ children }: { children: ReactNode }) {
  return (
    <div aria-hidden="true" className="flex h-52 flex-col justify-center gap-3 overflow-hidden rounded-card bg-surface px-6 text-body-sm shadow-raised">
      {children}
    </div>
  );
}

/** A label and value as they appear in a report's evidence. */
function FragmentRow({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="grid grid-cols-[7.5rem_minmax(0,1fr)] gap-3">
      <span className="text-text-2">{label}</span>
      <span className={`truncate ${mono ? "font-mono" : ""}`}>{value}</span>
    </div>
  );
}

/** A tick or a diamond before a "what changed" row. */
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

const OFFERS: { title: string; text: string; fragment: ReactNode }[] = [
  {
    title: "Every gap, with proof",
    text: "Each finding names the page and shows what we saw: the field, the request or the wording, and a screenshot. What Adrian can prove is kept apart from what you confirm.",
    fragment: (
      <>
        <div className="flex items-center gap-2">
          <SeverityTag severity="critical" />
          <CertaintyTag result="fail" />
          <span className="font-mono text-text-2">/newsletter</span>
        </div>
        <p className="font-semibold">Sign-up form collects data without a notice</p>
        <div className="space-y-1.5 border-t border-line pt-3">
          <FragmentRow label="Form sends to" value="/subscribe" mono />
          <FragmentRow label="Fields" value="name; email; phone" />
        </div>
      </>
    ),
  },
  {
    title: "The fix in plain words, and a draft notice",
    text: "Every finding says what to change, in words a shop owner or a developer can act on. Adrian also drafts a privacy notice from what it saw, for you and your lawyer to finish.",
    fragment: (
      <>
        <div className="space-y-1">
          <p className="text-label text-text-2">How to fix</p>
          <p>Put a short notice next to the form, with a link to your privacy notice.</p>
        </div>
        <div className="space-y-2 border-t border-line pt-3">
          <p className="flex items-center justify-between gap-3 font-semibold">
            Draft privacy notice
            <span className="rounded-full bg-warning-tint px-2.5 py-0.5 text-label text-warning">AI draft</span>
          </p>
          <span className="block h-1.5 w-11/12 rounded-full bg-line" />
          <span className="block h-1.5 w-3/4 rounded-full bg-line" />
        </div>
      </>
    ),
  },
  {
    title: "Watch every client site",
    text: "For sites you or your client verify with a quick ownership check: scheduled re-scans, what changed since the last scan, and a PDF to send to clients.",
    fragment: (
      <>
        <p className="text-label text-text-2">Since the last scan</p>
        <div className="space-y-2">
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
        </div>
        <div className="flex items-center gap-3 border-t border-line pt-3">
          <span className="inline-flex min-h-8 items-center rounded-control bg-surface px-3 font-semibold shadow-[inset_0_0_0_1px_var(--color-line-control)]">
            Download PDF
          </span>
          <span className="text-text-2">Prepared by your agency</span>
        </div>
      </>
    ),
  },
];

function WhatYouGet() {
  return (
    <section aria-labelledby="get-heading" className="band space-y-12 py-20 sm:py-28">
      <SectionHead id="get-heading" title="What you get">
        A report you can act on today, and hand to a client tomorrow.
      </SectionHead>
      <div className="grid gap-x-10 gap-y-14 md:grid-cols-2 xl:grid-cols-3">
        {OFFERS.map((offer) => (
          <div key={offer.title} className="space-y-6">
            {offer.fragment ? <Fragment>{offer.fragment}</Fragment> : null}
            <div className="space-y-2">
              <h3 className="text-title-3">{offer.title}</h3>
              <p className="max-w-[60ch] text-pretty text-text-2">{offer.text}</p>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

/** Every check's title, in the two certainty groups, each linking to its entry on /checks. */
function ChecksGrid({ checks }: { checks: CheckSummary[] }) {
  return (
    <section aria-labelledby="checks-heading" className="space-y-12 py-20 sm:py-28">
      <div className="space-y-4">
        <SectionHead id="checks-heading" title="What Adrian checks">
          {checks.length} checks on the parts of India&rsquo;s privacy law you can see from outside
          a website.
        </SectionHead>
        <p>
          <Link href="/checks" className="link-draw inline-flex items-center gap-1.5 font-semibold">
            How each check works
            <svg viewBox="0 0 12 12" aria-hidden="true" className="size-3">
              <path d="M4.5 2.5 8 6l-3.5 3.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </Link>
        </p>
      </div>
      <div className="grid gap-x-16 gap-y-12 lg:grid-cols-2">
        {groupChecks(checks).map((group) => (
          <div key={group.certainty} className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="text-title-3">{group.title}</h3>
              <CertaintyTag result={group.certainty === "deterministic" ? "fail" : "needs_review"} />
            </div>
            <ul className="divide-y divide-line border-y border-line">
              {group.checks.map((check) => (
                <li key={check.id}>
                  <Link
                    href={`/checks#${checkAnchor(check.id)}`}
                    className="row-hover group flex min-h-12 items-center justify-between gap-4 py-2 text-text no-underline hover:text-text"
                  >
                    <span className="flex min-w-0 items-center gap-3">
                      <CheckIcon id={check.id} className="size-5 text-text-2 group-hover:text-accent" />
                      {check.title}
                    </span>
                    <span translate="no" className="font-mono text-label font-normal text-text-2">
                      {check.id}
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
 * VERIFY: compliance-analyst. All six answers are a DRAFT written by the frontend from
 * docs/03-compliance/DPDP_CHECKS.md, CLAUDE.md and the privacy page; none may go live
 * without sign-off (round-2 plan §7). The question about the deadline says "May 2027"
 * without a day, as DPDP_CHECKS.md asks until the start dates are verified (L10).
 */
const QUESTIONS: { question: string; answer: string }[] = [
  {
    question: "Does this law apply to my business?",
    answer:
      "If your website collects personal data, such as names, email addresses or phone numbers through a form, the duties Adrian checks are likely to apply to you. The government can exempt some kinds of business from parts of the law; we haven't seen any such exemption yet. A privacy lawyer can tell you for certain.",
  },
  {
    question: "Is this legal advice?",
    answer:
      "No. Adrian finds gaps you can see from outside your website and shows the proof. It can't see how your business handles data inside, and it isn't a lawyer. Use the report to fix what it finds and to brief your lawyer.",
  },
  {
    question: "Do you touch or submit my forms?",
    answer:
      "No. Adrian opens up to 30 of your public pages in a real browser and reads them, the way a visitor would. It never types into a form, submits one or logs in, and it skips pages your robots.txt asks bots to leave alone.",
  },
  {
    question: "Does it work on Shopify?",
    answer:
      "Yes. Adrian reads any public website, whether it runs on Shopify, WordPress or your own code. If a site turns automated visitors away, the report says so plainly instead of guessing.",
  },
  {
    question: "What does it cost?",
    answer: "Nothing during the pilot. There's no sign-up and no card.",
  },
  {
    question: "What happens after May 2027?",
    answer:
      "Most of the duties Adrian checks apply from May 2027, eighteen months after the DPDP Rules were published. Until then the gaps in your report are things to fix, not yet duties in force; fixing them now gives you time to do it properly.",
  },
];

function Questions() {
  return (
    <section aria-labelledby="faq-heading" className="band grid gap-x-16 py-20 sm:py-28 gap-y-10 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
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

/** The closing call to action, with the one line about what comes later. */
function ClosingCall() {
  return (
    <section
      aria-labelledby="cta-heading"
      className="grid items-end gap-x-16 gap-y-8 pt-20 sm:pt-28 lg:grid-cols-[minmax(0,1fr)_minmax(0,34rem)]"
    >
      <div className="space-y-3">
        <h2 id="cta-heading" className="text-title-1 text-balance">
          See your website&rsquo;s gaps in a few minutes.
        </h2>
        <p className="text-text-2">Adrian checks privacy today. Security checks are coming later.</p>
      </div>
      <ScanForm id="cta-url" />
    </section>
  );
}
