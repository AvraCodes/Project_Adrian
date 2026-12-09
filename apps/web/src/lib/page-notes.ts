/**
 * Page notes: what Adrian saw on each page while a scan runs, turned into plain words.
 *
 * Big picture: while a scan runs, the API sends `page_notes`, one small note per page read
 * so far (oldest first, at most 30): its path, how many forms and fields it has, which
 * trackers loaded before any click, and so on. The scan page draws them as a site map
 * (components/SiteMap.tsx) and lists them as a feed of sentences (components/NotesFeed.tsx).
 *
 * The words here are observations, never verdicts: "Meta Pixel loaded before any click on
 * /", not "violation". Whether something is a problem is the report's job, after the checks.
 */
import type { ScanOut } from "./api";

/** One page read so far, as the API describes it. */
export type PageNote = {
  path: string; // short masked path, e.g. "/privacy"
  title: string | null; // the page's <title>, at most 80 characters
  forms: number; // forms that ask for something
  fields: number; // input fields across those forms
  trackers: string[]; // tracking names that loaded before any click, at most 5
  cookies: number; // cookies set before any click
  cookie_banner: boolean;
  notice_link: boolean; // links to a privacy notice
  blocked: boolean; // the page was walled off or unreadable
};

/**
 * The notes from a scan answer, or null when the API doesn't send them (older APIs).
 * shortcut: page_notes isn't in the generated ScanOut yet; switch to the generated type
 * after the backend merges and `make types` has run.
 */
export function pageNotes(scan: ScanOut): PageNote[] | null {
  const notes = (scan as ScanOut & { page_notes?: PageNote[] | null }).page_notes;
  return Array.isArray(notes) ? notes : null;
}

/** "A", "A and B", "A, B and C". */
export function joinNames(names: string[]): string {
  if (names.length < 2) return names.join("");
  return `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

function count(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** "a form asking for 4 things", "2 forms asking for 9 things", or "a form". */
function formWords(note: PageNote): string {
  const forms = note.forms === 1 ? "a form" : `${note.forms} forms`;
  return note.fields > 0 ? `${forms} asking for ${count(note.fields, "thing", "things")}` : forms;
}

/** Everything we saw on one page, as short sentences (for the map's hover note). */
export function pageFacts(note: PageNote): string[] {
  if (note.blocked) return ["Couldn't read this page: the site turned us away."];
  const facts: string[] = [];
  if (note.forms > 0) facts.push(`${capitalise(formWords(note))}.`);
  if (note.trackers.length > 0) facts.push(`${joinNames(note.trackers)} loaded before any click.`);
  if (note.cookies > 0) facts.push(`${capitalise(count(note.cookies, "cookie", "cookies"))} set before any click.`);
  if (note.cookie_banner) facts.push("Cookie banner.");
  if (note.notice_link) facts.push("Links to the privacy notice.");
  if (facts.length === 0) facts.push("Nothing to note on this page.");
  return facts;
}

function capitalise(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export type NoteKind = "read" | "form" | "trackers" | "cookies" | "banner" | "notice" | "blocked";

/** One feed sentence, split around the path so the path can be set in monospace. */
export type NoteLine = { key: string; kind: NoteKind; before: string; path: string; after: string };

/** The whole sentence as plain text. */
export function lineText(line: NoteLine): string {
  return `${line.before}${line.path}${line.after}`;
}

/**
 * The feed: one line per page read, plus a line the first time we see each tracker, any
 * cookies, a cookie banner and a privacy notice link. Those usually repeat on every page
 * (they sit in the site's header or footer), so saying them once keeps the feed worth
 * reading. Newest page first; a page's own lines keep their order ("Read /x" first).
 */
export function feedLines(notes: PageNote[]): NoteLine[] {
  const seenTrackers = new Set<string>();
  let seenCookies = false;
  let seenBanner = false;
  let seenNotice = false;
  const pages: NoteLine[][] = notes.map((note, index) => {
    const { path } = note;
    const line = (kind: NoteKind, before: string, after = ""): NoteLine => ({ key: `${index}-${kind}`, kind, before, path, after });
    if (note.blocked) return [line("blocked", "Couldn't read ", ": the site turned us away")];

    const newTrackers = note.trackers.filter((name) => !seenTrackers.has(name));
    // A page with no form still says something useful when trackers we've already named
    // loaded on it again ("Read /sofa: Meta Pixel and Google Analytics again").
    const seenAgain =
      note.trackers.length === 0 || newTrackers.length > 0
        ? ""
        : `: ${note.trackers.length > 2 ? `the same ${note.trackers.length} trackers` : joinNames(note.trackers)} again`;
    const lines = [note.forms > 0 ? line("form", "Read ", `: ${formWords(note)}`) : line("read", "Read ", seenAgain)];
    newTrackers.forEach((name) => seenTrackers.add(name));
    if (newTrackers.length > 0) lines.push(line("trackers", `${joinNames(newTrackers)} loaded before any click on `));
    if (note.cookies > 0 && !seenCookies) {
      seenCookies = true;
      lines.push(line("cookies", `${capitalise(count(note.cookies, "cookie", "cookies"))} set before any click on `));
    }
    if (note.cookie_banner && !seenBanner) {
      seenBanner = true;
      lines.push(line("banner", "Cookie banner on "));
    }
    if (note.notice_link && !seenNotice) {
      seenNotice = true;
      lines.push(line("notice", "Link to the privacy notice on "));
    }
    return lines;
  });
  return pages.reverse().flat();
}

/** Running totals for the progress area. Cookies are the most on any one page, since the
 *  same cookie shows up again on every page and adding them up would overcount. */
export function noteTallies(notes: PageNote[]) {
  return {
    pages: notes.length,
    forms: notes.reduce((sum, note) => sum + note.forms, 0),
    trackers: new Set(notes.flatMap((note) => note.trackers)).size,
    cookies: notes.reduce((most, note) => Math.max(most, note.cookies), 0),
  };
}
