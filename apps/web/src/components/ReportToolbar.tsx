/**
 * ReportToolbar: the report's actions, together in one place (audit H3).
 *
 * Big picture: "Save as PDF" opens the browser's print dialog, which saves to PDF; the
 * print layout (globals.css and the report's print cover) does the rest. "Check again"
 * starts a fresh scan of the same site (handy after fixing something). "Watch this
 * site" starts monitoring (only shown when the page passes a handler). Agencies hand
 * reports to clients under their own name (ADR-0023), so a small "Prepared by" panel holds
 * an optional name that prints on the PDF cover. The name is kept in this browser only
 * (localStorage) and never sent to us.
 */
"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Button } from "./Button";

export const PREPARED_BY_KEY = "adrian.preparedBy";

/** The saved "Prepared by" name, and a setter that also remembers it in this browser. */
export function usePreparedBy(): [string, (name: string) => void] {
  const [name, setName] = useState("");
  // localStorage only exists in the browser, so read it after the first render.
  useEffect(() => {
    setName(window.localStorage.getItem(PREPARED_BY_KEY) ?? "");
  }, []);
  function remember(next: string) {
    setName(next);
    window.localStorage.setItem(PREPARED_BY_KEY, next);
  }
  return [name, remember];
}

type ReportToolbarProps = {
  preparedBy: string;
  onPreparedByChange: (name: string) => void;
  onWatch?: () => void;
  watching?: boolean;
  watchError?: string | null;
  onCheckAgain?: () => void;
  checkingAgain?: boolean;
  checkAgainMessage?: string | null;
};

/** The "Prepared by" button and its small panel with the name field. */
function PreparedBy({ preparedBy, onChange }: { preparedBy: string; onChange: (name: string) => void }) {
  const inputId = useId();
  const panel = useRef<HTMLDetailsElement>(null);

  // Escape closes the panel and returns focus to its button.
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Escape" || !panel.current?.open) return;
      panel.current.open = false;
      panel.current.querySelector("summary")?.focus();
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  const name = preparedBy.trim();
  return (
    <details ref={panel} className="relative">
      <summary className="relative inline-flex min-h-9 cursor-pointer list-none items-center rounded-control px-3 text-body-sm font-semibold text-accent hover:bg-accent-tint before:absolute before:inset-x-0 before:-inset-y-1 before:content-[''] [&::-webkit-details-marker]:hidden">
        {name ? `Prepared by ${name}` : "Add your name to the PDF"}
      </summary>
      <div className="absolute right-0 z-10 mt-2 w-72 space-y-2 rounded-card border border-line bg-surface p-4 shadow-object">
        <label htmlFor={inputId} className="block text-body-sm font-semibold">
          Prepared by (optional)
        </label>
        <input
          id={inputId}
          value={preparedBy}
          onChange={(event) => onChange(event.target.value)}
          placeholder="Your agency or name"
          maxLength={80}
          className="block min-h-11 w-full rounded-control border border-line-control bg-surface px-3 text-body"
        />
        <p className="text-body-sm text-text-2">Printed on the PDF cover. Saved in this browser only.</p>
      </div>
    </details>
  );
}

export function ReportToolbar({
  preparedBy,
  onPreparedByChange,
  onWatch,
  watching = false,
  watchError = null,
  onCheckAgain,
  checkingAgain = false,
  checkAgainMessage = null,
}: ReportToolbarProps) {
  return (
    <div className="space-y-2 print:hidden">
      <div className="flex flex-wrap items-center gap-2">
        <PreparedBy preparedBy={preparedBy} onChange={onPreparedByChange} />
        <Button type="button" variant="secondary" size="sm" onClick={() => window.print()}>
          Save as PDF
        </Button>
        {onCheckAgain ? (
          <Button type="button" variant="secondary" size="sm" onClick={onCheckAgain} disabled={checkingAgain}>
            {checkingAgain ? "Starting…" : "Check again"}
          </Button>
        ) : null}
        {onWatch ? (
          <Button type="button" size="sm" onClick={onWatch} disabled={watching}>
            {watching ? "Setting up…" : "Watch this site"}
          </Button>
        ) : null}
      </div>
      {watchError ? (
        <p role="alert" className="text-body-sm text-critical">
          {watchError}
        </p>
      ) : null}
      {/* Why a recheck didn't start (checked minutes ago, or the API said no). */}
      {checkAgainMessage ? (
        <p role="status" className="text-body-sm text-text-2">
          {checkAgainMessage}
        </p>
      ) : null}
    </div>
  );
}
