/**
 * Web app manifest (served at /manifest.webmanifest).
 *
 * Big picture: tells phones and browsers Adrian's name, colours and icons, so a site saved
 * to a home screen shows the iris tile and the right name. Next.js links it from every page.
 */
import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Adrian: website privacy checks for India",
    short_name: "Adrian",
    description: "Find the privacy gaps on a website, with proof for each issue and how to fix it.",
    start_url: "/",
    display: "standalone",
    background_color: "#FFFFFF",
    theme_color: "#4B44D8",
    icons: [
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml" },
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/apple-icon.png", sizes: "180x180", type: "image/png" },
    ],
  };
}
