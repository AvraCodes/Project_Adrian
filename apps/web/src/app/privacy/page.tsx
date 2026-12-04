/**
 * Adrian's own privacy notice (CLAUDE.md rule 13: we practise what we sell).
 *
 * Big picture: who runs Adrian, what it collects when someone uses it, why, how long it
 * keeps it, and how to ask questions. Plain language, matching how the code actually
 * behaves. Laid out as a short document at reading width, with a "Last updated" date.
 *
 * Until a company is registered, Adrian is run by Avra Paul as an individual; no company
 * name is printed (ADR-0027, Q5). The contact address is not set yet, so the page says
 * "coming soon" instead of showing a placeholder; this is a launch blocker in STATUS.md.
 */
import type { Metadata } from "next";
import type { ReactNode } from "react";
import { canonical } from "@/lib/site";

export const metadata: Metadata = {
  ...canonical("/privacy"),
  title: "How Adrian handles data",
  description: "Who runs Adrian, what it keeps when you scan a website, why, and for how long.",
};

// Change this date whenever the words below change.
const LAST_UPDATED = "4 December 2026";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-4">
      <h2 className="text-title-2">{title}</h2>
      {children}
    </section>
  );
}

export default function PrivacyPage() {
  return (
    <article className="mx-auto max-w-prose space-y-12">
      <header className="space-y-4">
        <h1 className="text-title-1">How Adrian handles data</h1>
        <p className="text-body-sm text-text-2">Last updated {LAST_UPDATED}</p>
        <p>
          Adrian checks public websites for gaps against India&rsquo;s privacy law. Here is what we
          collect when you use it, and why.
        </p>
      </header>

      <Section title="Who runs Adrian">
        <p>Adrian is run by Avra Paul, an individual, until a company is registered.</p>
      </Section>

      <Section title="What we collect">
        <ul className="list-disc space-y-3 pl-5 marker:text-text-2">
          <li>The website address you enter, so we can scan it.</li>
          <li>
            What we see on that site&rsquo;s public pages: forms and their labels (never what
            anyone typed), cookies&rsquo; names (not their values), the requests pages make, and
            screenshots.
          </li>
          <li>
            Your network address, kept only in our server&rsquo;s memory for an hour to stop
            abuse. It is never written to our database.
          </li>
        </ul>
      </Section>

      <Section title="AI assistance">
        <p>
          To grade a site&rsquo;s privacy notice and draft a better one, we send the notice text
          and form-field labels to our AI provider, Anthropic. We never send other page text,
          cookies or anything people typed.
        </p>
      </Section>

      <Section title="How long we keep it">
        <p>
          Screenshots are deleted after 30 days and scan results after 90 days, unless a
          verified site owner keeps a site under monitoring.
        </p>
      </Section>

      <Section title="Questions">
        <p>
          <span className="font-semibold">Contact:</span> coming soon. We&rsquo;ll publish an
          address for privacy questions here, and reply within 30 days.
        </p>
      </Section>
    </article>
  );
}
