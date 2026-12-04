/**
 * Apple touch icon (served at /apple-icon): the picture iPhones and iPads show when Adrian
 * is saved to a home screen, and the icon Safari falls back to.
 *
 * Big picture: every icon comes from the one mark (M9 plan §11 F): the browser tab uses
 * icon.svg next to this file, and this draws the same white chevron and lens on the iris
 * tile as a 180 px PNG with next/og at build time. There is no favicon.ico to keep in step.
 * iOS rounds the corners itself, so the tile is square.
 */
import { ImageResponse } from "next/og";

export const size = { width: 180, height: 180 };
export const contentType = "image/png";

// The iris accent, written out because the image is drawn outside the page (no CSS tokens).
const IRIS = "#4B44D8";

export default function AppleIcon() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", background: IRIS }}>
        {/* The mark on its 32-unit grid, scaled to fill about three quarters of the tile. */}
        <svg width="132" height="132" viewBox="0 0 32 32">
          <path d="M7 26 16 7l9 19" fill="none" stroke="#FFFFFF" strokeWidth="4.4" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="16" cy="21.6" r="2.7" fill="#FFFFFF" />
        </svg>
      </div>
    ),
    size,
  );
}
