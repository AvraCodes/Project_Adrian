/**
 * SaveAsPdf: the report's "Save as PDF" button and its optional "Prepared by" name.
 *
 * Big picture: agencies hand Adrian reports to their clients under their own name
 * (ADR-0023). The browser's print dialog already saves to PDF, so the button simply opens
 * it; the print layout (styles/globals.css) hides the buttons and opens folded sections.
 * The "Prepared by" name is kept in this browser only (localStorage), never sent to us, and
 * is printed at the top of the report.
 */
"use client";

import { useEffect, useId, useState } from "react";
import { Button } from "./Button";

export const PREPARED_BY_KEY = "adrian.preparedBy";

export function SaveAsPdf() {
  const inputId = useId();
  const [preparedBy, setPreparedBy] = useState("");

  // Read the saved name after the first render, since localStorage only exists in the browser.
  useEffect(() => {
    setPreparedBy(window.localStorage.getItem(PREPARED_BY_KEY) ?? "");
  }, []);

  function remember(name: string) {
    setPreparedBy(name);
    window.localStorage.setItem(PREPARED_BY_KEY, name);
  }

  return (
    <div className="flex flex-wrap items-end gap-3">
      <div className="space-y-1 print:hidden">
        <label htmlFor={inputId} className="block text-sm text-muted">
          Prepared by (optional, shown on the PDF)
        </label>
        <input
          id={inputId}
          value={preparedBy}
          onChange={(event) => remember(event.target.value)}
          placeholder="Your agency or name"
          maxLength={80}
          className="rounded-base border border-border bg-surface px-3 py-2"
        />
      </div>
      <Button type="button" variant="quiet" onClick={() => window.print()}>
        Save as PDF
      </Button>
      {preparedBy.trim() ? (
        <p className="hidden text-sm print:block">Prepared by {preparedBy.trim()}</p>
      ) : null}
    </div>
  );
}
