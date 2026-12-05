/**
 * /checks tests (round-2 plan §1 row 4, §7).
 *
 * Big picture: the page must list every check the API knows, once, in the right group
 * ("Adrian proves it" for deterministic checks, "Adrian flags it, you confirm" for
 * interpretive ones), and fall back to the built-in list when the API is down (as during
 * the build). Every check needs a guide ("what you'll see", "how to fix"). And the law
 * must be written down in one place only: no legal references hard-coded in the web app.
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "@/lib/api";
import { CHECK_GUIDES } from "@/lib/check-guides";
import { FALLBACK_CHECKS } from "@/lib/checks";
import ChecksPage from "./page";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  listChecksCached: vi.fn(),
}));
const listChecksCached = vi.mocked(api.listChecksCached);

// What the API answers, with one check the fallback doesn't know yet (C14).
const fromApi: api.CheckMetaOut[] = [
  ...FALLBACK_CHECKS.map((check) => ({
    ...check,
    problem_title: check.title,
    severity: "high" as const,
    legal_basis: `basis for ${check.id}`,
    fix_group: "forms" as const,
  })),
  {
    id: "C14",
    title: "A new check",
    problem_title: "A new problem",
    what_we_check: "Something new.",
    certainty: "interpretive",
    severity: "low",
    legal_basis: "basis for C14",
    fix_group: "forms",
  },
];

async function renderPage() {
  render(await ChecksPage());
}

/** The check ids listed under a group heading, in order. */
function idsIn(groupName: string): string[] {
  const heading = screen.getByRole("heading", { level: 2, name: groupName });
  const section = heading.closest("section");
  if (!section) throw new Error(`no section for ${groupName}`);
  return within(section)
    .getAllByRole("listitem")
    .map((item) => item.id.toUpperCase());
}

describe("ChecksPage", () => {
  beforeEach(() => listChecksCached.mockReset());

  it("lists every check from the API once, in the group its certainty puts it in", async () => {
    listChecksCached.mockResolvedValue({ ok: true, data: fromApi, status: 200 });
    await renderPage();

    const proves = idsIn("Adrian proves it");
    const confirm = idsIn("Adrian flags it, you confirm");
    expect([...proves, ...confirm].sort()).toEqual(fromApi.map((c) => c.id).sort());
    for (const check of fromApi) {
      expect(check.certainty === "deterministic" ? proves : confirm).toContain(check.id);
    }
    // The legal basis comes from the API and is shown last.
    expect(screen.getByText("basis for C04")).toBeInTheDocument();
    // Each check has its own anchor for links from the home page.
    expect(document.getElementById("c04")).not.toBeNull();
  });

  it("falls back to the built-in list, without legal references, when the API is down", async () => {
    listChecksCached.mockResolvedValue({ ok: false, message: "down", status: 0 });
    await renderPage();
    expect([...idsIn("Adrian proves it"), ...idsIn("Adrian flags it, you confirm")]).toHaveLength(FALLBACK_CHECKS.length);
    expect(screen.queryByText("Legal basis")).not.toBeInTheDocument();
  });

  it("has one H1 and reads look for → see → fix on each check", async () => {
    listChecksCached.mockResolvedValue({ ok: true, data: fromApi, status: 200 });
    await renderPage();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    const entry = document.getElementById("c04");
    if (!entry) throw new Error("C04 missing");
    const labels = within(entry).getAllByRole("term").map((term) => term.textContent);
    expect(labels).toEqual(["What we look for", "What you’ll see", "How to fix"]);
  });
});

describe("check guides", () => {
  it("has a guide for every check in the fallback list and the API's answer", () => {
    // C14 stands for a check the API adds before its guide is written; the page copes
    // (it shows only "what we look for"), but every check we know today needs one.
    const known = [...FALLBACK_CHECKS.map((c) => c.id), ...fromApi.filter((c) => c.id !== "C14").map((c) => c.id)];
    for (const id of known) expect(CHECK_GUIDES[id], id).toBeDefined();
  });
});

describe("one source for the law", () => {
  // Section and rule references such as "s.6(1)", "Act s.5", "Rules r.3", "r.10(1)".
  const LEGAL_REFERENCE = /\b(?:Act|Rules)\s+[sr]\.\s?\d|\b[sr]\.\d+\(\d+\)/;

  /** Every source file in the web app, except tests and test data. */
  function sourceFiles(dir: string): string[] {
    return readdirSync(dir).flatMap((name) => {
      const path = join(dir, name);
      if (statSync(path).isDirectory()) return name === "test" ? [] : sourceFiles(path);
      const isSource = /\.(ts|tsx)$/.test(name) && !/\.test\.tsx?$/.test(name) && name !== "api-types.ts";
      return isSource ? [path] : [];
    });
  }

  it("hard-codes no legal-basis text in apps/web (it comes from the API)", () => {
    const root = join(__dirname, "..", "..");
    const offenders = sourceFiles(root).filter((file) => LEGAL_REFERENCE.test(readFileSync(file, "utf8")));
    expect(offenders).toEqual([]);
  });
});
