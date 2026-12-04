/*
 * Vitest setup for the web app's component tests (ADR-0025).
 *
 * Big picture: tests render React components in a fake browser (jsdom) against recorded
 * API answers, so they need no server and no network. The "@/..." import alias matches
 * tsconfig.json, so components import the same way in tests as in the app.
 */
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.tsx", "src/**/*.test.ts"],
  },
});
