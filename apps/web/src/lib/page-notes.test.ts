/**
 * Tests for the plain-words notes shown while a scan runs (lib/page-notes.ts): the
 * sentences, saying repeated things once, the running totals, and that the words stay
 * observations, never verdicts.
 */
import { describe, expect, it } from "vitest";
import { scan } from "@/test/fixtures";
import { feedLines, lineText, noteTallies, pageFacts, pageNotes, type PageNote } from "./page-notes";

function note(path: string, extra: Partial<PageNote> = {}): PageNote {
  return { path, title: null, forms: 0, fields: 0, trackers: [], cookies: 0, cookie_banner: false, notice_link: false, blocked: false, ...extra };
}

const notes: PageNote[] = [
  note("/", { trackers: ["Meta Pixel", "Google Analytics"], cookies: 6, cookie_banner: true, notice_link: true }),
  note("/register", { forms: 1, fields: 4, trackers: ["Meta Pixel", "Google Analytics", "Hotjar"], cookie_banner: true }),
  note("/about", { trackers: ["Meta Pixel", "Google Analytics"], notice_link: true }),
  note("/cart", { blocked: true }),
];

describe("feedLines", () => {
  it("says each page in plain words, newest page first, repeats said once", () => {
    expect(feedLines(notes).map(lineText)).toEqual([
      "Couldn't read /cart: the site turned us away",
      "Read /about: Meta Pixel and Google Analytics again",
      "Read /register: a form asking for 4 things",
      "Hotjar loaded before any click on /register",
      "Read /",
      "Meta Pixel and Google Analytics loaded before any click on /",
      "6 cookies set before any click on /",
      "Cookie banner on /",
      "Link to the privacy notice on /",
    ]);
  });

  it("counts forms and fields in words", () => {
    const lines = feedLines([note("/a", { forms: 2, fields: 1 }), note("/b", { forms: 1 })]).map(lineText);
    expect(lines).toEqual(["Read /b: a form", "Read /a: 2 forms asking for 1 thing"]);
  });

  it("never uses verdict words: findings belong in the report", () => {
    const words = [...feedLines(notes).map(lineText), ...notes.flatMap(pageFacts)].join(" ").toLowerCase();
    for (const verdict of ["violat", "illegal", "unlawful", "breach", "non-compliant", "fail", "penalt", "fine"]) {
      expect(words).not.toContain(verdict);
    }
  });
});

describe("pageFacts", () => {
  it("lists everything seen on one page, or says there's nothing to note", () => {
    expect(pageFacts(notes[1]!)).toEqual([
      "A form asking for 4 things.",
      "Meta Pixel, Google Analytics and Hotjar loaded before any click.",
      "Cookie banner.",
    ]);
    expect(pageFacts(note("/plain"))).toEqual(["Nothing to note on this page."]);
  });
});

describe("noteTallies", () => {
  it("adds up forms, counts each tracker once, and takes the most cookies on one page", () => {
    expect(noteTallies(notes)).toEqual({ pages: 4, forms: 1, trackers: 3, cookies: 6 });
  });
});

describe("pageNotes", () => {
  it("reads the notes, and says null when an older API doesn't send them", () => {
    expect(pageNotes({ ...scan, page_notes: notes } as typeof scan)).toEqual(notes);
    expect(pageNotes(scan)).toBeNull();
  });
});
