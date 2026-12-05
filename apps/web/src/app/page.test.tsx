/**
 * Home page tests (round-2 plan §1 rows 5 and 6).
 *
 * Big picture: the home page has five sections with a clean outline (one H1 in the hero,
 * exactly one H2 in each of the other four), the six questions fold with plain <details>
 * (no JavaScript), every check links to its own entry on /checks, and the hero's sample
 * stays honest: a certain "Problem" from a check Adrian proves.
 */
import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "@/lib/api";
import { FALLBACK_CHECKS, groupChecks } from "@/lib/checks";
import { SAMPLE_FINDING } from "@/lib/sample-report";
import HomePage from "./page";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...(await importOriginal<typeof api>()),
  listChecksCached: vi.fn(),
}));

describe("HomePage", () => {
  beforeEach(() => {
    vi.mocked(api.listChecksCached).mockResolvedValue({ ok: false, message: "down", status: 0 });
  });

  it("has one H1 in the hero and exactly one H2 in each of the other four sections", async () => {
    const { container } = render(await HomePage());
    const sections = [...container.querySelectorAll(":scope > div > section")];
    expect(sections).toHaveLength(5);
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(within(sections[0] as HTMLElement).getByRole("heading", { level: 1 }).textContent).toBe(
      "Find the privacy gaps on your website before May 2027.",
    );
    for (const section of sections.slice(1)) {
      expect(section.querySelectorAll("h2")).toHaveLength(1);
    }
    expect(sections[0]?.querySelectorAll("h2")).toHaveLength(0);
  });

  it("names India's DPDP Act in the intro and the pilot terms under the field", async () => {
    render(await HomePage());
    expect(screen.getByText(/checks your public pages against India’s DPDP Act 2023/)).toBeInTheDocument();
    expect(screen.getByText("Free during the pilot. No sign-up.")).toBeInTheDocument();
  });

  it("folds the six questions with plain <details>", async () => {
    const { container } = render(await HomePage());
    const details = container.querySelectorAll("details");
    expect(details).toHaveLength(6);
    for (const item of details) expect(item.querySelector("summary")).not.toBeNull();
  });

  it("links every check to its entry on /checks", async () => {
    render(await HomePage());
    for (const check of FALLBACK_CHECKS) {
      expect(screen.getByRole("link", { name: new RegExp(check.title) })).toHaveAttribute(
        "href",
        `/checks#${check.id.toLowerCase()}`,
      );
    }
  });

  it("offers the address form in the hero and at the end, each with its own label", async () => {
    render(await HomePage());
    expect(screen.getAllByLabelText("Website address")).toHaveLength(2);
    expect(screen.getAllByRole("button", { name: "Check website" })).toHaveLength(2);
  });
});

describe("the hero's sample finding", () => {
  it("is a certain Problem from a check Adrian proves", () => {
    expect(SAMPLE_FINDING.result).toBe("fail");
    expect(SAMPLE_FINDING.check_id).toBe("C04");
    const proves = groupChecks(FALLBACK_CHECKS).find((group) => group.certainty === "deterministic");
    expect(proves?.checks.map((check) => check.id)).toContain(SAMPLE_FINDING.check_id);
  });

  it("is on a reserved, made-up site", () => {
    expect(new URL(SAMPLE_FINDING.page_url ?? "").hostname.endsWith(".example")).toBe(true);
  });
});
