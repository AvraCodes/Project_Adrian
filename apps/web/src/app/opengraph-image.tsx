/**
 * Sharing card (served at /opengraph-image): the picture shown when an Adrian link is
 * pasted into WhatsApp, Slack, LinkedIn or X.
 *
 * Big picture: agencies send Adrian links to clients, so the link should unfurl as
 * something recognisable: the logo, the one-line promise, and a stylised score card (the
 * same "object" the report opens with). Built at build time with next/og (part of Next.js,
 * no extra dependency). The Inter file under _fonts is read only here, at build time; it is
 * never sent to visitors. The numbers on the card are illustrative, not anyone's score.
 */
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { ImageResponse } from "next/og";

export const alt = "Adrian: website privacy checks for India";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

// Brand colours, written out because the image is drawn outside the page (no CSS tokens).
const INK = "#16161A";
const MUTED = "#5C5D66";
const IRIS = "#4B44D8";
const STAGE = "#F4F4F6";
const LINE = "#E3E3E8";

// The illustrative score bar: points kept, then points lost by severity (critical, high,
// a hatched-looking review item, low), as fractions of 100.
const SEGMENTS = [
  { width: 72, color: INK },
  { width: 15, color: "#B42318" },
  { width: 8, color: "#B54708" },
  { width: 4, color: "#F5CF6B" },
  { width: 1, color: "#4B5565" },
];

/** The chevron-and-lens mark in ink with an iris lens (the word is set next to it in Inter). */
function LockupMark() {
  return (
    <svg width="64" height="64" viewBox="0 0 32 32">
      <path d="M7 26 16 7l9 19" fill="none" stroke={INK} strokeWidth="4.4" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="16" cy="21.6" r="2.7" fill={IRIS} />
    </svg>
  );
}

function ScoreCard() {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        width: 440,
        padding: "36px 36px 40px",
        background: "#FFFFFF",
        borderRadius: 22,
        boxShadow: "0 18px 50px -18px rgba(16,16,20,.25)",
        border: `1px solid ${LINE}`,
      }}
    >
      <div style={{ display: "flex", alignItems: "flex-end", gap: 12 }}>
        <span style={{ fontSize: 120, lineHeight: 0.82, letterSpacing: "-0.05em", color: INK }}>72</span>
        <span style={{ fontSize: 26, color: MUTED, paddingBottom: 6 }}>/ 100</span>
      </div>
      <span style={{ fontSize: 30, color: INK, marginTop: 24, letterSpacing: "-0.02em" }}>Some gaps to fix</span>
      <div style={{ display: "flex", gap: 3, marginTop: 28, height: 14, borderRadius: 99, overflow: "hidden", background: STAGE }}>
        {SEGMENTS.map((segment, i) => (
          <div key={i} style={{ width: `${segment.width}%`, height: "100%", background: segment.color }} />
        ))}
      </div>
    </div>
  );
}

export default async function OpengraphImage() {
  const inter = await readFile(join(process.cwd(), "src/app/_fonts/Inter-SemiBold.ttf"));
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "0 88px",
          background: STAGE,
          fontFamily: "Inter",
        }}
      >
        <div style={{ display: "flex", flexDirection: "column", maxWidth: 520 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
            <LockupMark />
            <span style={{ fontSize: 56, color: INK, letterSpacing: "-0.04em" }}>Adrian</span>
          </div>
          <span style={{ fontSize: 58, lineHeight: 1.05, color: INK, letterSpacing: "-0.038em", marginTop: 48 }}>
            Website privacy checks for India
          </span>
          <span style={{ fontSize: 26, lineHeight: 1.4, color: MUTED, marginTop: 24 }}>
            Gaps against the DPDP Act, with proof and fixes.
          </span>
        </div>
        <ScoreCard />
      </div>
    ),
    { ...size, fonts: [{ name: "Inter", data: inter, style: "normal", weight: 600 }] },
  );
}
