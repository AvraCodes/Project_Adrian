/**
 * /checks: every check Adrian runs, explained the way a site owner thinks about it.
 *
 * Big picture: links from the home page land here (on the check's own anchor, e.g.
 * /checks#c04) instead of on a bare yes/no question. Each check reads left to right: what
 * we look for → what you'll see in your report → how to fix it, with the legal basis last
 * in small type. Checks are split into the ones Adrian proves from what it sees and the
 * ones it flags for you to confirm, so that is said once per group, not on every check.
 *
 * Rendered on the server. Titles, "what we look for" and the legal basis come from
 * GET /api/checks, refreshed at most hourly; if the API can't be reached (as during the
 * build), the built-in list is used and the legal basis is left out until the next
 * refresh. "What you'll see" and "how to fix" come from lib/check-guides.ts.
 */
import type { Metadata } from "next";
import { CertaintyTag } from "@/components/CertaintyTag";
import { CheckIcon } from "@/components/CheckIcon";
import { listChecksCached } from "@/lib/api";
import { checkGuide } from "@/lib/check-guides";
import { checkAnchor, type CheckSummary, FALLBACK_CHECKS, groupChecks } from "@/lib/checks";
import { canonical } from "@/lib/site";

export const metadata: Metadata = {
  ...canonical("/checks"),
  title: "What Adrian checks",
  description:
    "Every check Adrian runs on a website's public pages against India's DPDP Act: what it looks for, what your report shows, and how to fix it.",
};

// Ask the API again at most once an hour (round-2 plan §1 row 4).
export const revalidate = 3600;

/** One check: its name on the left, then look for → see → fix, and the legal basis. */
function CheckEntry({ check }: { check: CheckSummary }) {
  const guide = checkGuide(check.id);
  const parts: [string, string][] = [["What we look for", check.what_we_check]];
  if (guide) parts.push(["What you’ll see", guide.see], ["How to fix", guide.fix]);
  return (
    <li
      id={checkAnchor(check.id)}
      className="grid scroll-mt-8 gap-x-12 gap-y-5 border-t border-line py-10 lg:grid-cols-[minmax(0,15rem)_minmax(0,1fr)]"
    >
      <div className="space-y-2">
        <p className="flex items-center gap-2.5 text-text-2">
          <CheckIcon id={check.id} />
          <span translate="no" className="font-mono text-label font-normal">
            {check.id}
          </span>
        </p>
        <h3 className="text-title-3 text-balance">{check.title}</h3>
      </div>
      <div className="min-w-0 space-y-6">
        {/* VERIFY: compliance-analyst ("What you'll see" and "How to fix" are a draft). */}
        {/* From 640 px each part is a row: the label on the left, the text beside it. */}
        <dl className="grid gap-x-8 gap-y-5 sm:grid-cols-[9.5rem_minmax(0,60ch)]">
          {parts.map(([label, text]) => (
            <div key={label} className="contents">
              <dt className="text-label text-text-2 sm:pt-1">{label}</dt>
              <dd className="-mt-4 text-pretty sm:mt-0">{text}</dd>
            </div>
          ))}
        </dl>
        {check.legal_basis ? (
          <p className="max-w-[72ch] text-body-sm text-text-2 sm:pl-[calc(9.5rem+2rem)]">
            <span className="font-semibold">Legal basis</span> {check.legal_basis}
          </p>
        ) : null}
      </div>
    </li>
  );
}

export default async function ChecksPage() {
  const result = await listChecksCached();
  const checks: CheckSummary[] = result.ok ? result.data : FALLBACK_CHECKS;
  const groups = groupChecks(checks);

  return (
    <div className="space-y-16">
      <header className="max-w-[46rem] space-y-5">
        <h1 className="text-display text-balance">What Adrian checks</h1>
        <p className="text-title-3 font-normal text-pretty text-text-2">
          {checks.length} checks on the parts of India&rsquo;s DPDP Act and Rules that are
          visible from outside a website. For each: what we look for, what your report shows,
          and how to fix it.
        </p>
      </header>

      <div className="grid gap-16 min-[1100px]:grid-cols-[15rem_minmax(0,1fr)] min-[1100px]:gap-x-[clamp(3rem,5vw,6rem)]">
        {/* On wide screens, an index of both groups that stays in view. */}
        <nav aria-label="Checks" className="sticky top-24 hidden max-h-[calc(100dvh-7rem)] self-start overflow-y-auto min-[1100px]:block">
          {groups.map((group) => (
            <div key={group.certainty} className="mb-8">
              <p className="mb-2 text-label text-text">{group.title}</p>
              <ul className="space-y-0.5 border-l border-line">
                {group.checks.map((check) => (
                  <li key={check.id}>
                    <a
                      href={`#${checkAnchor(check.id)}`}
                      className="-ml-px block border-l border-transparent py-1 pl-4 text-body-sm text-text-2 no-underline transition-colors duration-(--dur-fast) hover:border-text hover:text-text"
                    >
                      {check.title}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <div className="min-w-0 space-y-24">
          {groups.map((group) => (
            <section key={group.certainty} aria-labelledby={`group-${group.certainty}`} className="space-y-6">
              <div className="space-y-3">
                <h2 id={`group-${group.certainty}`} className="text-title-1">
                  {group.title}
                </h2>
                {/* The same tag the report puts on these findings, so the two pages match. */}
                {/* VERIFY: compliance-analyst (the group intros, from lib/checks.ts). */}
                <p className="max-w-[72ch] text-pretty text-text-2">
                  {group.intro}{" "}
                  <span className="sm:whitespace-nowrap">
                    Your report tags these{" "}
                    <CertaintyTag result={group.certainty === "deterministic" ? "fail" : "needs_review"} />.
                  </span>
                </p>
              </div>
              <ol>
                {group.checks.map((check) => (
                  <CheckEntry key={check.id} check={check} />
                ))}
              </ol>
            </section>
          ))}
        </div>
      </div>
    </div>
  );
}
