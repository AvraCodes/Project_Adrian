/*
 * Next.js configuration for the Adrian web app.
 *
 * Big picture: little to configure. The app talks to the Python API over HTTP
 * (NEXT_PUBLIC_API_URL), so no rewrites or server-side proxies are needed in v1.
 */
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Don't advertise the framework in response headers.
  poweredByHeader: false,
  // Put the (small, ~10 KB) stylesheet inside each page instead of a separate file, so the
  // browser can paint the headline without a second round trip. Measured on the home page
  // (Lighthouse, mobile, 3 runs): LCP 2.5 s -> 1.0 s, performance 94 -> 100.
  experimental: { inlineCss: true },
  // The production image (deploy/web.Dockerfile) sets NEXT_OUTPUT=standalone to get a small
  // self-contained server; local `pnpm dev` and `pnpm build` are unchanged.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
};

export default nextConfig;
