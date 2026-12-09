/**
 * The page people see when something breaks while a page runs in the browser.
 *
 * Big picture: without this, a crash in the report or a watched-site page shows the bare
 * "Application error" text. Here the visitor gets a calm note, a way to try again (Next.js
 * re-renders the page through `reset`), and the way back to the start. The technical
 * detail goes to the browser console, not the screen.
 */
"use client";

import { useEffect } from "react";
import { Button, ButtonLink } from "@/components/Button";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <section aria-labelledby="error-heading" className="mx-auto max-w-content space-y-6 py-8">
      <h1 id="error-heading" className="text-title-1">
        Something went wrong on our side.
      </h1>
      <p className="text-text-2">Your scan and report are safe. Try again, or go back to the start.</p>
      <div className="flex flex-wrap gap-3">
        <Button type="button" onClick={reset}>
          Try again
        </Button>
        <ButtonLink href="/" variant="secondary">
          Check a site
        </ButtonLink>
      </div>
    </section>
  );
}
