/**
 * Check guides: for each check, what a report shows when it finds something, and how to
 * fix it, in plain words (round-2 plan §1 row 4, §7).
 *
 * Big picture: /checks explains every check in the order a site owner thinks: what we
 * look for (from the API's `what_we_check`, not repeated here), what you'll see in your
 * report, and how to fix it, with the legal basis last (also from the API). This file
 * holds only the two middle parts, keyed by check id. A test makes sure every check the
 * API or the fallback list knows has an entry here.
 *
 * Every sentence below comes from the plain-English notes in
 * docs/03-compliance/DPDP_CHECKS.md and was signed off by the compliance-analyst
 * (CLAUDE.md rule 5); re-check it when a check's rule changes. It makes no legal claims of
 * its own and names no section or rule: legal references come only from the API.
 */

export type CheckGuide = {
  // What the report shows when this check finds something: the proof a reader will get.
  see: string;
  // How to fix it, as a short instruction an owner or their developer can act on.
  fix: string;
};

// Signed off by the compliance-analyst against docs/03-compliance/DPDP_CHECKS.md (each
// check's certainty and plain-English note). Best practice is worded as advice, not as law.
export const CHECK_GUIDES: Record<string, CheckGuide> = {
  C01: {
    see: "A problem when no page we read publishes privacy information, or when the link to your notice is broken (with the address and the error). A tip when you publish privacy information but some pages don’t link to a notice.",
    fix: "Publish a privacy notice page that says who to contact about personal data and how people can use their rights. A link in your footer puts it one click from every page.",
  },
  C02: {
    see: "Which of five points we couldn’t find in your notice: the data you collect, why, how to withdraw consent, how to use their rights, and how to complain to the Data Protection Board. Quotes from your notice show the points we did find.",
    fix: "Add the missing points in plain language: each kind of personal data and the purpose for each, how to withdraw consent, how to use their rights, and how to complain to the Data Protection Board.",
  },
  C03: {
    see: "The form, the page it’s on, where it sends its data and which personal fields it asks for. A form that asks for consent with no notice next to it is a problem; other forms without one are for you to review.",
    fix: "Put a short notice next to the form, before the button: a line or two on what you collect and why, with a link to your privacy notice.",
  },
  C04: {
    see: "The checkbox that was already ticked when the page loaded, its label, and the page it’s on.",
    fix: "Leave consent and marketing boxes unticked, so visitors tick them only if they agree.",
  },
  C05: {
    see: "Each advertising or analytics tool that loaded before the visitor chose anything, with the company and the request we saw, and a question about whether you rely on consent for it.",
    fix: "If you rely on consent for these tools, load them only after the visitor agrees. Many consent banners and tag managers can hold them back until then.",
  },
  C06: {
    see: "Whether your consent banner offers a way to refuse on its first screen, next to the button that accepts.",
    fix: "As good practice, put a reject or decline button on the banner’s first screen, as easy to find and press as accept.",
  },
  C07: {
    see: "Whether your notice or site explains how to withdraw consent, with the wording we found.",
    fix: "If you ask for consent, explain in your notice how to withdraw it, with a working link, email address or form, and make it as easy as giving consent was.",
  },
  C08: {
    see: "The contact for privacy questions or complaints we found (an email address, phone number or form), or that we found none on the pages we read.",
    fix: "Publish a contact for privacy questions and complaints, such as an email address, phone number or form, where people will find it: the footer and your privacy notice.",
  },
  C09: {
    see: "Forms that ask for an age or date of birth, or pages aimed at children, that have no step for a parent’s consent, with a question about whether children use them.",
    fix: "If anyone under 18 may use the form, add a step that gets a parent’s verifiable consent and checks that the parent is an adult. Ask a privacy lawyer which method suits you, and whether an exemption applies.",
  },
  C10: {
    see: "Forms that ask for Aadhaar, PAN, bank details or similar, and whether they say why they need them.",
    fix: "Say next to the field why you need it, or stop asking for it if you don’t.",
  },
  C11: {
    see: "Forms that collect personal data on a page served over plain http://, or that send their data to an http:// address.",
    fix: "Serve every page over HTTPS and make every form send to an https:// address.",
  },
  C12: {
    see: "The tracking tools we saw, and whether your notice describes what they collect and why.",
    fix: "Describe your tracking in the notice: what each kind of tool collects and why. You don’t need to name each company.",
  },
  C13: {
    see: "Whether your notice is offered in a language other than English, or has a way to switch language.",
    fix: "Offer the notice in at least one Indian language your visitors read, from those listed in the Constitution’s Eighth Schedule, with a clear way to switch.",
  },
};

/** The guide for a check, or null for a check added to the API before its guide. */
export function checkGuide(id: string): CheckGuide | null {
  return CHECK_GUIDES[id] ?? null;
}
