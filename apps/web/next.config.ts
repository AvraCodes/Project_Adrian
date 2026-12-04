/*
 * Next.js configuration for the Adrian web app.
 *
 * Big picture: nothing special yet. The app talks to the Python API over HTTP
 * (NEXT_PUBLIC_API_URL), so no rewrites or server-side proxies are needed in v1.
 */
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Don't advertise the framework in response headers.
  poweredByHeader: false,
  // The production image (deploy/web.Dockerfile) sets NEXT_OUTPUT=standalone to get a small
  // self-contained server; local `pnpm dev` and `pnpm build` are unchanged.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
};

export default nextConfig;
