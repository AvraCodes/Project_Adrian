/**
 * SiteHeader tests (ADR-0025): the current place is marked for screen readers, and the
 * phone menu closes with Escape.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SiteHeader } from "./SiteHeader";

const pathname = vi.hoisted(() => ({ value: "/monitors/abc" }));
vi.mock("next/navigation", () => ({ usePathname: () => pathname.value }));

describe("SiteHeader", () => {
  it("marks the page you are on with aria-current", () => {
    render(<SiteHeader />);
    for (const link of screen.getAllByRole("link", { name: "Watched sites" })) {
      expect(link).toHaveAttribute("aria-current", "page");
    }
    for (const link of screen.getAllByRole("link", { name: "Check a site" })) {
      expect(link).not.toHaveAttribute("aria-current");
    }
  });

  it("has a home link with the logo's name", () => {
    render(<SiteHeader />);
    expect(screen.getByRole("link", { name: "Adrian, home" })).toHaveAttribute("href", "/");
  });

  it("closes the phone menu when Escape is pressed", () => {
    const { container } = render(<SiteHeader />);
    const menu = container.querySelector("details");
    if (!menu) throw new Error("no menu");
    menu.open = true;
    fireEvent.keyDown(document, { key: "Escape" });
    expect(menu.open).toBe(false);
  });
});
