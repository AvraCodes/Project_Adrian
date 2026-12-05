/**
 * The made-up finding shown in the home page's hero (round-2 plan §1 row 6).
 *
 * Big picture: visitors should see what Adrian gives them before they type anything, so
 * the hero shows one finding exactly as a report would: a certain "Problem" from check C04
 * (a consent box ticked before the visitor chose), on the fictional shop.example, with its
 * evidence and its fix. It is typed as a real API finding, so it can't drift from the
 * report's shape, and a test checks it stays a certain problem from a check Adrian proves.
 * ".example" is reserved and is never a real site; the page labels it "Sample report".
 */
import type { FindingOut } from "./api";

export const SAMPLE_SITE = "shop.example";

export const SAMPLE_FINDING: FindingOut = {
  id: 0,
  check_id: "C04",
  result: "fail",
  severity: "critical",
  title: "A consent box is pre-ticked",
  summary: "The “Send me offers” box on the checkout form was already ticked when the page loaded.",
  fix: "Leave consent and marketing boxes unticked, so visitors tick them only if they agree.",
  page_url: `https://${SAMPLE_SITE}/checkout`,
  evidence: { label: "Send me offers and updates", field: "marketing_opt_in" },
  fingerprint: "sample-c04",
  review_question: null,
  legal_basis: null,
  fix_group: "forms",
  screenshot_url: null,
};
