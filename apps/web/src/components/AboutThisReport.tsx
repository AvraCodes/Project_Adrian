/**
 * AboutThisReport: the report's closing note, said once (audit M8).
 *
 * Big picture: what the report covers (only what is visible from outside, on public
 * pages), how to read the two certainty tags, when the duties apply, and that this is not
 * legal advice (CLAUDE.md rule 5). The disclaimer wording comes from the API, so it is the
 * same in every report and PDF.
 */
import { CertaintyTag } from "./CertaintyTag";

type AboutThisReportProps = { disclaimer: string; appliesFrom: string };

export function AboutThisReport({ disclaimer, appliesFrom }: AboutThisReportProps) {
  return (
    <section aria-labelledby="about-heading" className="space-y-4 border-t border-line pt-8 text-body-sm text-text-2 [&>p]:max-w-[72ch]">
      <h2 id="about-heading" className="text-title-3 text-text">
        About this report
      </h2>
      <p>{disclaimer}</p>
      <ul className="space-y-2">
        <li className="flex flex-wrap items-center gap-2">
          <CertaintyTag result="fail" /> We saw it on your public pages and can show the proof.
        </li>
        <li className="flex flex-wrap items-center gap-2">
          <CertaintyTag result="needs_review" /> We can&rsquo;t be sure from outside; the
          question on the card tells you how to decide.
        </li>
      </ul>
      <p>Most of these duties apply from {appliesFrom}.</p>
    </section>
  );
}
