/**
 * CopyButton: copies some text to the clipboard and says so.
 *
 * Big picture: used for the drafted privacy notice, the scanner's user agent and the
 * monitor's verification codes. The confirmation ("Copied") is announced to screen readers
 * and returns to the normal label after a moment.
 */
"use client";

import { useState } from "react";
import { Button, type ButtonSize } from "./Button";

type CopyButtonProps = { text: string; label: string; size?: ButtonSize };

export function CopyButton({ text, label, size = "md" }: CopyButtonProps) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("failed");
    }
    setTimeout(() => setState("idle"), 2500);
  }

  return (
    <Button type="button" variant="secondary" size={size} onClick={copy} aria-live="polite">
      {/* Two small overlapping pages: the usual "copy" picture. */}
      <svg viewBox="0 0 16 16" aria-hidden="true" className="size-3.5">
        <rect x="5.5" y="5.5" width="8" height="8" rx="1.8" fill="none" stroke="currentColor" strokeWidth="1.4" />
        <path d="M10.5 3.5v-.3A1.7 1.7 0 0 0 8.8 1.5H3.2a1.7 1.7 0 0 0-1.7 1.7v5.6a1.7 1.7 0 0 0 1.7 1.7h.3" fill="none" stroke="currentColor" strokeWidth="1.4" />
      </svg>
      {state === "copied" ? "Copied" : state === "failed" ? "Couldn't copy" : label}
    </Button>
  );
}
