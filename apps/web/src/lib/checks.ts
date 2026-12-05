/**
 * Adrian's checks, grouped by how sure Adrian can be, and the list to show if the API's
 * can't be loaded.
 *
 * Big picture: GET /api/checks is the source of truth for each check's title, what it
 * looks at ("what we look for"), its certainty and its legal basis. Pages group the checks
 * the way a reader needs (round-2 plan §1 row 4): the ones Adrian proves from what it sees
 * (deterministic), and the ones it flags for a person to confirm (interpretive). Saying
 * that once per group beats repeating "a person confirms" under nine checks.
 *
 * FALLBACK_CHECKS is used when the API can't be reached, including while the site is
 * built (the API isn't running then): titles, certainty and "what we look for" copied
 * from each check's CheckMeta in backend/src/adrian/checks. It deliberately carries no
 * legal basis, so the law is never written down a second time in the web app; pages show
 * the legal basis only from the API. Keep it in step when a check is added or renamed.
 */
import type { CheckMetaOut } from "./api";

export type CheckSummary = Pick<CheckMetaOut, "id" | "title" | "certainty" | "what_we_check"> & {
  legal_basis?: string;
};

/** Shown only when the API's list can't be loaded. */
export const FALLBACK_CHECKS: CheckSummary[] = [
  { id: "C01", title: "Privacy notice is published", certainty: "deterministic", what_we_check: "The site publishes a privacy notice that opens, linked from its pages." },
  { id: "C02", title: "Privacy notice covers the key points", certainty: "interpretive", what_we_check: "The notice lists the data, each purpose, withdrawal, rights and how to complain." },
  { id: "C03", title: "Notice shown where data is collected", certainty: "deterministic", what_we_check: "Every form that asks for personal data links to the privacy notice." },
  { id: "C04", title: "Consent boxes are not pre-ticked", certainty: "deterministic", what_we_check: "No consent or marketing checkbox is already ticked when the page loads." },
  { id: "C05", title: "No trackers before consent", certainty: "interpretive", what_we_check: "Known advertising and analytics trackers don’t run before the visitor chooses." },
  { id: "C06", title: "Saying no is as easy as saying yes", certainty: "interpretive", what_we_check: "A consent banner offers a reject option alongside accept." },
  { id: "C07", title: "A way to withdraw consent", certainty: "interpretive", what_we_check: "The site explains how to withdraw consent, with a link, email or form." },
  { id: "C08", title: "Contact for privacy questions is published", certainty: "deterministic", what_we_check: "A privacy or grievance contact (email, phone or form) is published." },
  { id: "C09", title: "Children’s data handled carefully", certainty: "interpretive", what_we_check: "Forms that may collect children’s data include a parental consent step." },
  { id: "C10", title: "Only asks for data it needs", certainty: "interpretive", what_we_check: "Forms asking for Aadhaar, PAN or bank details say why they need them." },
  { id: "C11", title: "Data is sent securely", certainty: "deterministic", what_we_check: "Forms that collect personal data use HTTPS end to end." },
  { id: "C12", title: "Notice explains tracking", certainty: "interpretive", what_we_check: "When trackers run, the notice says what they collect and why." },
  { id: "C13", title: "Notice offered in Indian languages", certainty: "interpretive", what_we_check: "The notice is available in at least one scheduled Indian language." },
];

// The two group intros below are shown to visitors on /checks; they match the certainty
// levels in docs/03-compliance/DPDP_CHECKS.md ("Ground rules" 2).
export type CheckGroup<T> = { certainty: CheckMetaOut["certainty"]; title: string; intro: string; checks: T[] };

/** The two groups, proven first, each in the API's order. A group with no checks is left out. */
export function groupChecks<T extends Pick<CheckSummary, "certainty">>(checks: T[]): CheckGroup<T>[] {
  const groups: CheckGroup<T>[] = [
    {
      certainty: "deterministic",
      title: "Adrian proves it",
      intro: "We see it on your public pages and the report shows the proof.",
      checks: checks.filter((c) => c.certainty === "deterministic"),
    },
    {
      certainty: "interpretive",
      title: "Adrian flags it, you confirm",
      intro: "Whether these are gaps depends on how you use the data or how the law will be read, so the report shows what we saw and asks you a yes-or-no question.",
      checks: checks.filter((c) => c.certainty === "interpretive"),
    },
  ];
  return groups.filter((group) => group.checks.length > 0);
}

/** The anchor for a check on /checks ("C04" → "c04"), so other pages can link to it. */
export function checkAnchor(id: string): string {
  return id.toLowerCase();
}
