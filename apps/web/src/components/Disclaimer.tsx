/**
 * Disclaimer: the report's closing note: when the duties apply, and that this is not
 * legal advice (CLAUDE.md rule 5). Text comes from the API, so it is the same everywhere.
 */
export function Disclaimer({ text, appliesFrom }: { text: string; appliesFrom: string }) {
  return (
    <aside className="space-y-2 border-t border-line pt-6 text-body-sm text-text-2">
      <p>Most of these duties apply from {appliesFrom}.</p>
      <p>{text}</p>
    </aside>
  );
}
