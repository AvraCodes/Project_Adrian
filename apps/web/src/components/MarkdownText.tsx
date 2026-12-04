/**
 * MarkdownText: shows the AI-drafted privacy notice as a readable document.
 *
 * Big picture: the draft arrives as simple Markdown (headings, bullet lists, a quoted
 * disclaimer, **bold**). We turn just those into React elements. We never insert raw HTML,
 * so nothing in AI-written text can add markup or scripts to the page. Anything else shows
 * as plain text.
 */
import type { ReactNode } from "react";

/** "**Name:** used for orders" → bold runs as <strong>, the rest as text. */
function inline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") && part.length > 4 ? (
      <strong key={i}>{part.slice(2, -2)}</strong>
    ) : (
      part
    ),
  );
}

type Block =
  | { kind: "heading"; level: number; text: string }
  | { kind: "list"; items: string[] }
  | { kind: "quote"; text: string }
  | { kind: "paragraph"; text: string };

/** Group lines into blocks: a heading line, a run of "- " items, a quote, a paragraph. */
function blocks(markdown: string): Block[] {
  const result: Block[] = [];
  for (const raw of markdown.split("\n")) {
    const line = raw.trim();
    const last = result[result.length - 1];
    const heading = /^(#{1,4})\s+(.*)$/.exec(line);
    const item = /^[-*]\s+(.*)$/.exec(line);
    if (!line) {
      result.push({ kind: "paragraph", text: "" });
    } else if (heading) {
      result.push({ kind: "heading", level: (heading[1] ?? "#").length, text: heading[2] ?? "" });
    } else if (item) {
      if (last?.kind === "list") last.items.push(item[1] ?? "");
      else result.push({ kind: "list", items: [item[1] ?? ""] });
    } else if (line.startsWith(">")) {
      result.push({ kind: "quote", text: line.replace(/^>\s?/, "") });
    } else if (last?.kind === "paragraph" && last.text) {
      last.text += ` ${line}`;
    } else {
      result.push({ kind: "paragraph", text: line });
    }
  }
  return result.filter((b) => !(b.kind === "paragraph" && !b.text));
}

const HEADING_CLASS = ["", "text-title-2 font-semibold", "text-title-3 font-semibold", "font-semibold", "font-medium"];

export function MarkdownText({ markdown }: { markdown: string }) {
  return (
    <div className="space-y-3 leading-relaxed">
      {blocks(markdown).map((block, i) => {
        switch (block.kind) {
          case "heading": {
            const Tag = block.level <= 2 ? "h3" : block.level === 3 ? "h4" : "h5";
            return (
              <Tag key={i} className={`pt-2 ${HEADING_CLASS[block.level] ?? "font-medium"}`}>
                {inline(block.text)}
              </Tag>
            );
          }
          case "list":
            return (
              <ul key={i} className="list-disc space-y-1 pl-5">
                {block.items.map((item, j) => (
                  <li key={j}>{inline(item)}</li>
                ))}
              </ul>
            );
          case "quote":
            return (
              <p key={i} className="border-l-4 border-l-warning bg-bg-alt px-3 py-2 text-body-sm">
                {inline(block.text)}
              </p>
            );
          default:
            return <p key={i}>{inline(block.text)}</p>;
        }
      })}
    </div>
  );
}
