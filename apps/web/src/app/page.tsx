/**
 * Home page: start a scan, and see what Adrian checks.
 *
 * Big picture: one job: take a website address and start a scan. The API cleans up what
 * people type ("Example.com" works), refuses addresses it won't scan with a plain reason we
 * show under the field, and hands back a scan id; we then open the scan page. Below the
 * form, the checks list comes straight from GET /api/checks, so it always matches the code.
 */
"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";
import { Button } from "@/components/Button";
import { RecentScanChips } from "@/components/RecentScanChips";
import { TextInput } from "@/components/TextInput";
import { type CheckMetaOut, createScan, listChecks } from "@/lib/api";
import { recordScan } from "@/lib/recent";

export default function HomePage() {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [checks, setChecks] = useState<CheckMetaOut[] | null>(null);

  useEffect(() => {
    let active = true;
    listChecks().then((result) => {
      if (active && result.ok) setChecks(result.data);
    });
    return () => {
      active = false;
    };
  }, []);

  async function start(event: FormEvent) {
    event.preventDefault();
    if (!url.trim()) {
      setError("Enter a website address, like example.com.");
      return;
    }
    setBusy(true);
    setError(null);
    const result = await createScan(url.trim());
    if (result.ok) {
      // Remember it in this browser's Recent scans, so the report is easy to find again.
      recordScan(result.data);
      router.push(`/scan/${result.data.id}`);
    } else {
      setError(result.message);
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-content space-y-14">
      <section aria-labelledby="home-heading" className="space-y-6">
        <h1 id="home-heading" className="max-w-content text-title-1">
          Find the gaps between your website and India&rsquo;s privacy law
        </h1>
        <p className="max-w-prose text-title-3 leading-relaxed text-text-2">
          Adrian opens your site in a real browser, reads up to 30 public pages, and checks
          them against the DPDP Act 2023 and DPDP Rules 2025. You get a score, the proof
          behind every issue, and how to fix it.
        </p>
        <form onSubmit={start} noValidate className="max-w-content space-y-3">
          <TextInput
            id="site-url"
            label="Website address"
            name="url"
            inputMode="url"
            autoComplete="url"
            placeholder="example.com"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            error={error}
          />
          <Button type="submit" disabled={busy}>
            {busy ? "Starting the scan" : "Check this website"}
          </Button>
        </form>
        <RecentScanChips />
        <p className="text-body-sm text-text-2">
          We only read public pages and never fill in your forms. See{" "}
          <Link href="/privacy">how Adrian handles data</Link>.
        </p>
      </section>

      <section aria-labelledby="checks-heading" className="space-y-4">
        <h2 id="checks-heading" className="text-title-2">
          What Adrian checks
        </h2>
        {checks ? (
          <ul className="divide-y divide-line border-y border-line">
            {checks.map((check) => (
              <li key={check.id} className="py-3">
                <p className="font-medium">{check.title}</p>
                <p className="text-text-2">
                  {check.what_we_check}
                  {check.certainty === "interpretive" ? " A person confirms the result." : ""}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-text-2">Loading the list of checks.</p>
        )}
      </section>
    </div>
  );
}
