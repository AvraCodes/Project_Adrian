/**
 * Runs before every component test: adds DOM matchers such as toBeInTheDocument() and
 * clears what the last test rendered, so tests never see each other's output.
 */
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => {
  cleanup();
  window.localStorage.clear();
});
