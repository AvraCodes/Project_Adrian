/**
 * Adrian's own privacy notice (CLAUDE.md rule 13: we practise what we sell).
 *
 * Big picture: what Adrian collects when someone uses it, why, how long it keeps it, and
 * who to contact. Plain language, matching how the code actually behaves. The bracketed
 * contact is a placeholder until Avra sets the real address.
 */
export const metadata = { title: "How Adrian handles data" };

export default function PrivacyPage() {
  return (
    <article className="max-w-prose space-y-6 leading-relaxed">
      <h1 className="text-3xl font-semibold tracking-tight">How Adrian handles data</h1>
      <p>
        Adrian checks public websites for gaps against India&rsquo;s privacy law. Here is what we
        collect when you use it, and why.
      </p>
      <h2 className="text-xl font-semibold">What we collect</h2>
      <ul className="list-disc space-y-2 pl-5">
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
      <h2 className="text-xl font-semibold">AI assistance</h2>
      <p>
        To grade a site&rsquo;s privacy notice and draft a better one, we send the notice text
        and form-field labels to our AI provider, Anthropic. We never send other page text,
        cookies or anything people typed.
      </p>
      <h2 className="text-xl font-semibold">How long we keep it</h2>
      <p>
        Screenshots are deleted after 30 days and scan results after 90 days, unless a
        verified site owner keeps a site under monitoring.
      </p>
      <h2 className="text-xl font-semibold">Questions</h2>
      <p>Write to [privacy contact email]. We reply within 30 days.</p>
    </article>
  );
}
