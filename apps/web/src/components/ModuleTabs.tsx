/**
 * ModuleTabs: which kinds of check this report contains (Privacy now; Security later).
 *
 * Big picture: Adrian is a website trust scanner whose first module is Privacy. Security
 * checks come in a later version, and Avra chose to say so quietly (ADR-0027, Q19): this
 * control shows Privacy as the current module and Security as "Coming later". It is not
 * interactive yet; when Security ships it becomes a real tab switcher (plan §10).
 */

// Module glyphs share the lens from Adrian's mark: a lens over a line for Privacy, a shield
// with a lens for Security (24-unit grid, 1.8 stroke).
function PrivacyGlyph() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
      <circle cx="12" cy="10" r="5.5" />
      <circle cx="12" cy="10" r="1.6" fill="currentColor" stroke="none" />
      <path d="M5 20h14" />
    </svg>
  );
}

function SecurityGlyph() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round">
      <path d="M12 3 19 6v5.5c0 4.4-3 7.7-7 9.5-4-1.8-7-5.1-7-9.5V6z" />
      <circle cx="12" cy="11.5" r="1.7" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function ModuleTabs() {
  return (
    <ul aria-label="Checks in this report" className="inline-flex gap-1 rounded-control bg-bg-alt p-1 text-body-sm print:hidden">
      <li
        aria-current="true"
        className="inline-flex min-h-8 items-center gap-2 rounded-[7px] bg-surface px-4 font-semibold text-text shadow-[0_0_0_1px_var(--color-line)]"
      >
        <PrivacyGlyph />
        Privacy
      </li>
      <li className="inline-flex min-h-8 items-center gap-2 px-4 text-text-2">
        <SecurityGlyph />
        Security
        <span className="text-label font-medium">Coming later</span>
      </li>
    </ul>
  );
}
