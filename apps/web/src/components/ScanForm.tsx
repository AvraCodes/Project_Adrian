/**
 * ScanForm: the home page's one job: take a website address and start a scan.
 *
 * Big picture: the home page is rendered on the server; this form is the only part that
 * runs in the browser (round-2 plan §0, "server-first"). The API cleans up what people
 * type ("Example.com" works), refuses addresses it won't scan with a plain reason that we
 * show under the field, and hands back a scan id; then we open the scan page, which adds
 * the scan to Recent scans. The page uses it twice (hero and closing call to action), so
 * each copy gets its own id.
 */
"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { createScan } from "@/lib/api";
import { UrlField } from "./UrlField";

export function ScanForm({ id, className = "" }: { id: string; className?: string }) {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function start(event: FormEvent) {
    event.preventDefault();
    if (!url.trim()) {
      setError("Enter a website address, like yourshop.in.");
      return;
    }
    setBusy(true);
    setError(null);
    const result = await createScan(url.trim());
    if (result.ok) {
      router.push(`/scan/${result.data.id}`);
    } else {
      // The API's message is written for people (e.g. "We couldn't reach this website…").
      setError(result.message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={start} noValidate className={className}>
      <UrlField
        id={id}
        label="Website address"
        name="url"
        inputMode="url"
        autoComplete="url"
        autoCapitalize="none"
        spellCheck={false}
        placeholder="yourshop.in"
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        buttonLabel="Check website"
        busy={busy}
        busyLabel="Starting…"
        error={error}
      />
    </form>
  );
}
