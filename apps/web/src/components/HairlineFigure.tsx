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
  name: string;
  // Where the figure's unseen "demo pointer" goes, in frame units; null means "step away".
  tour?: ([number, number] | null)[];
  range: [number, number, number];
  mount: (parts: { stage: HTMLElement; svg: SVGSVGElement; read: HTMLElement }, value: number) => Mounted;
};
type HairlineWindow = Window & {
  HL?: {
    mk: (tag: string, attrs: Record<string, string>, parent: Element) => SVGSVGElement;
    inject?: (doc: Document) => void;
    tour?: (stage: HTMLElement, stops: ([number, number] | null)[]) => { stop: () => void };
  };
  hairline?: (figure: Figure) => void;
};

// The frame every figure is drawn in (the kernel's 400 × 320 stage).
const FULL_FRAME = "0 0 400 320";

// The kernel loads once per page, however many figures ask for it.
let kernelReady: Promise<void> | null = null;

// Each figure file also runs only once per visit: it declares top-level constants, so
// running it a second time (after navigating away and back) throws and nothing is drawn.
// Instead we keep the figure it registered and mount that again.
const figureLoads = new Map<string, Promise<Figure>>();
const figureWaiters = new Map<string, (figure: Figure) => void>();

function loadFigure(name: string): Promise<Figure> {
  const known = figureLoads.get(name);
  if (known) return known;
  const win = window as HairlineWindow;
  kernelReady ??= loadScript("/hairline/kernel.js");
  const loading = kernelReady.then(
    () =>
      new Promise<Figure>((resolve, reject) => {
        figureWaiters.set(name, resolve);
        // Every figure file ends with hairline({ name, ... }): file it under its name.
        win.hairline = (figure) => {
          figureWaiters.get(figure.name)?.(figure);
          figureWaiters.delete(figure.name);
        };
        loadScript(`/hairline/${name}.js`).catch(reject);
      }),
  );
  // A failed load (offline, blocked) may be tried again on the next visit to the page.
  loading.catch(() => figureLoads.delete(name));
  figureLoads.set(name, loading);
  return loading;
}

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
  crop = FULL_FRAME,
  className = "",
}: {
  name: "loupe" | "reader";
  label: string;
  value?: number;
  /** The part of the 400 × 320 drawing frame to show, as an SVG viewBox. Cropping to where
   *  the lines actually are lets the box line up with the text beside it. */
  crop?: string;
  className?: string;
}) {
  // The box keeps the crop's proportions, so the drawing fills it edge to edge.
  const [cropX = 0, cropY = 0, cropWidth = 400, cropHeight = 320] = crop.split(" ").map(Number);
  const box = useRef<HTMLDivElement>(null);
  const handle = useRef<Mounted | null>(null);
  const touring = useRef<{ stop: () => void } | null>(null);

  useEffect(() => {
    const win = window as HairlineWindow;
    let cancelled = false;
    // Wait until the browser is idle, so the figure never competes with the page itself.
    const start = () => {
      void loadFigure(name)
        .then((figure) => {
          const stage = box.current;
          if (cancelled || !stage || !win.HL) return;
          // The kernel's own stylesheet (fills, strokes, the palette); without it every
          // shape paints solid black. Safe to call more than once.
          win.HL.inject?.(document);
          stage.replaceChildren();
          // Always the whole frame: the kernel maps the pointer onto 400 × 320, so the stage
          // must be the whole frame too (the crop happens in the layout below).
          const svg = win.HL.mk("svg", { viewBox: FULL_FRAME, "aria-hidden": "true" }, stage);
          const read = document.createElement("span");
          read.className = "sr-only";
          stage.appendChild(read);
          handle.current = figure.mount({ stage, svg, read }, value ?? figure.range[1]);
          // Keep it moving on its own: an unseen pointer walks the figure's tour in a loop,
          // steps aside whenever a real pointer or keyboard takes over, and comes back after.
          // The kernel skips it for visitors who ask for reduced motion.
          if (figure.tour && win.HL.tour) touring.current = win.HL.tour(stage, figure.tour);
        })
        .catch(() => undefined); // decoration only: a failed load leaves the empty box
    };
    const idle = window.requestIdleCallback ? window.requestIdleCallback(start) : setTimeout(start, 200);
    return () => {
      cancelled = true;
      if (window.cancelIdleCallback) window.cancelIdleCallback(idle as number);
      touring.current?.stop();
      touring.current = null;
      handle.current?.destroy?.();
      handle.current = null;
    };
    // The figure mounts once; later values go through set() below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [name]);

  useEffect(() => {
    if (value !== undefined) handle.current?.set?.(value);
  }, [value]);

  // The outer box has the crop's proportions and is what the layout aligns. Inside it, the
  // stage is the whole 400 × 320 frame, scaled and shifted so only the cropped part sits in
  // the box. Parts that move (the loupe rising) may show past the box; nothing is clipped.
  // Inline on purpose: the kernel's own stylesheet sets `position: relative` on the stage,
  // and as an unlayered sheet it would beat a Tailwind class.
  const frameStyle = {
    position: "absolute" as const,
    width: `${(400 / cropWidth) * 100}%`,
    height: `${(320 / cropHeight) * 100}%`,
    left: `${(-cropX / cropWidth) * 100}%`,
    top: `${(-cropY / cropHeight) * 100}%`,
  };
  return (
    <div
      role="img"
      aria-label={label}
      style={{ aspectRatio: `${cropWidth} / ${cropHeight}` }}
      // Clipped sideways only: the full stage overhangs the crop, which must never make the
      // page scroll sideways on a phone, while the loupe may still rise above the box.
      className={`relative w-full [overflow-x:clip] ${className}`}
    >
      <div
        ref={box}
        // The kernel styles only boxes marked data-hairline; its colours come from our
        // tokens, so the drawing follows the light and dark themes.
        data-hairline={name}
        style={
          {
            ...frameStyle,
            "--hl-plate": "var(--color-bg)",
            "--hl-hi": "var(--color-accent)",
            "--hl-edge": "var(--color-text)",
            "--hl-mid": "var(--color-text-2)",
            "--hairline-stroke": "1.1",
            "--hl-lo": "var(--color-line-control)",
          } as React.CSSProperties
        }
        className="text-text [&_svg]:h-full [&_svg]:w-full"
      />
    </div>
  );
}
