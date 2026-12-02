/**
 * Home page — M0 placeholder.
 *
 * Big picture: says in one sentence what Adrian will do, and shows whether the API
 * is up by calling GET /api/health once when the page opens. The real home page
 * (URL form + list of checks) replaces this in M5.
 *
 * This is a client page because the health check runs in the visitor's browser,
 * which is also the path every later API call from the UI will take.
 */
"use client";

import { useEffect, useState } from "react";
import { getHealth, type HealthResult } from "@/lib/api";

// While the first request is in flight we have no result yet.
type StatusState = HealthResult | { kind: "checking" };

// What the status line says, and which token colour the dot uses, for each state.
const STATUS_DISPLAY: Record<StatusState["kind"], { label: string; dotClass: string }> = {
  checking: { label: "API: checking…", dotClass: "bg-muted" },
  healthy: { label: "API: healthy", dotClass: "bg-success" },
  "db-down": { label: "API: running, database unreachable", dotClass: "bg-warning" },
  unreachable: { label: "API: unreachable", dotClass: "bg-error" },
};

export default function HomePage() {
  const [status, setStatus] = useState<StatusState>({ kind: "checking" });

  // Ask the API once on mount. The `active` flag stops a late answer from
  // updating the page after it has been closed (or re-mounted in dev strict mode).
  useEffect(() => {
    let active = true;
    getHealth().then((result) => {
      if (active) setStatus(result);
    });
    return () => {
      active = false;
    };
  }, []);

  const display = STATUS_DISPLAY[status.kind];

  return (
    <section aria-labelledby="home-heading" className="space-y-6">
      <h1 id="home-heading" className="text-2xl font-semibold tracking-tight sm:text-3xl">
        Check a website against India&rsquo;s privacy law
      </h1>
      <p className="max-w-prose leading-relaxed text-muted">
        Adrian will scan the public pages of a website for gaps against India&rsquo;s
        Digital Personal Data Protection Act 2023 and DPDP Rules 2025, and explain how
        to fix each one.
      </p>

      {/* Status line. role="status" lets screen readers announce the change from "checking" to the result. */}
      <p
        role="status"
        className="inline-flex items-center gap-2 rounded-base border border-border bg-surface px-3 py-2 text-sm"
      >
        <span aria-hidden="true" className={`size-2.5 shrink-0 rounded-full ${display.dotClass}`} />
        {display.label}
      </p>
    </section>
  );
}
