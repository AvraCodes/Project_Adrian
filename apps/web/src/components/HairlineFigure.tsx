"use client";
/**
 * HairlineFigure: one isometric line drawing (@lucasmarkes/hairline, MIT, vendored in
 * public/hairline/) that answers the pointer.
 *
 * Big picture: the drawing is decoration, so it loads after the page is idle and never
 * holds up the headline. The kernel script defines `HL`; each figure file calls
 * `window.hairline(figure)`, which we catch here and mount into our own box. Strokes use
 * currentColor, so they follow the light or dark theme.
 */
import type React from "react";
import { useEffect, useRef } from "react";

type Mounted = { set?: (value: number) => void; destroy?: () => void };
type Figure = {
  range: [number, number, number];
  mount: (parts: { stage: HTMLElement; svg: SVGSVGElement; read: HTMLElement }, value: number) => Mounted;
};
type HairlineWindow = Window & {
  HL?: {
    mk: (tag: string, attrs: Record<string, string>, parent: Element) => SVGSVGElement;
    inject?: (doc: Document) => void;
  };
  hairline?: (figure: Figure) => void;
};

// The kernel loads once per page, however many figures ask for it.
let kernelReady: Promise<void> | null = null;

function loadScript(src: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const tag = document.createElement("script");
    tag.src = src;
    tag.async = true;
    tag.onload = () => resolve();
    tag.onerror = () => reject(new Error(`could not load ${src}`));
    document.body.appendChild(tag);
  });
}

export function HairlineFigure({
  name,
  label,
  value,
  className = "",
}: {
  name: "loupe" | "reader";
  label: string;
  value?: number;
  className?: string;
}) {
  const box = useRef<HTMLDivElement>(null);
  const handle = useRef<Mounted | null>(null);

  useEffect(() => {
    const win = window as HairlineWindow;
    let cancelled = false;
    // Wait until the browser is idle, so the figure never competes with the page itself.
    const start = () => {
      kernelReady ??= loadScript("/hairline/kernel.js");
      void kernelReady
        .then(() => {
          if (cancelled || !box.current) return;
          win.hairline = (figure) => {
            const stage = box.current;
            if (!stage || !win.HL) return;
            // The kernel's own stylesheet (fills, strokes, the palette); without it every
            // shape paints solid black. Safe to call more than once.
            win.HL.inject?.(document);
            stage.replaceChildren();
            const svg = win.HL.mk("svg", { viewBox: "0 0 400 320", "aria-hidden": "true" }, stage);
            const read = document.createElement("span");
            read.className = "sr-only";
            stage.appendChild(read);
            handle.current = figure.mount({ stage, svg, read }, value ?? figure.range[1]);
          };
          return loadScript(`/hairline/${name}.js`);
        })
        .catch(() => undefined); // decoration only: a failed load leaves the empty box
    };
    const idle = window.requestIdleCallback ? window.requestIdleCallback(start) : setTimeout(start, 200);
    return () => {
      cancelled = true;
      if (window.cancelIdleCallback) window.cancelIdleCallback(idle as number);
      handle.current?.destroy?.();
      handle.current = null;
    };
    // The figure mounts once; later values go through set() below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [name]);

  useEffect(() => {
    if (value !== undefined) handle.current?.set?.(value);
  }, [value]);

  return (
    <div
      ref={box}
      // The kernel styles only boxes marked data-hairline; its colours come from our tokens,
      // so the drawing follows the light and dark themes.
      data-hairline={name}
      style={
        {
          "--hl-plate": "var(--color-bg)",
          "--hl-hi": "var(--color-accent)",
          "--hl-edge": "var(--color-text)",
          "--hl-mid": "var(--color-text-2)",
          "--hairline-stroke": "1.1",
          "--hl-lo": "var(--color-line-control)",
        } as React.CSSProperties
      }
      role="img"
      aria-label={label}
      className={`aspect-[5/4] w-full text-text [&_svg]:h-full [&_svg]:w-full ${className}`}
    />
  );
}
