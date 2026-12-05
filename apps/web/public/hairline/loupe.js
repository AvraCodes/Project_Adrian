/**
 * Loupe: a checkout page lying on the desk, with a reading loupe held over it.
 * The pointer moves the loupe across the page; the parts under it float up off
 * the page, the farther the less, each on its own spring, and the one under the
 * loupe takes the bright stroke while the read-out names what Adrian finds there.
 * At rest the loupe sits over the consent box, which is ticked and already
 * lifted: the finding the page is about. The slider is the loupe's radius.
 *
 * The pattern: a continuous field over discrete parts. Springs for the loupe and
 * each lift, a hit test on the ground plane against the parts' resting
 * footprints, dashed drops behind each floating part, and a composed rest.
 */
// Adrian's only change to this vendored file: the code runs inside its own function,
// so its top-level names (Cam, W, mount…) stay private. Without it, loading the
// second figure on one visit (e.g. reader.js after loupe.js) fails with
// "Identifier 'Cam' has already been declared" and that drawing never appears.
(() => {
const {
  Cam, clamp, circ, extremes, facing, fit, open, prism, proj, rings, run, seg, unproj,
  spring, stepS, disposer, flatDot, mk, place, pointer, put, register, solid,
} = HL;

const W = 170, H = 130, PT = 4, LIFT = 9, LZ = 42, HANDLE = 26;

// Every part of the page: its footprint, corner radius, thickness, the part it sits on,
// its lift at rest (the composition), and what the read-out says when the loupe is on it.
const PARTS = [
  { id: "bar", box: [4, 4, 166, 16], r: 3, h: 2, rest: 0, say: "https · ok" },
  { id: "summary", box: [114, 24, 164, 84], r: 5, h: 3, rest: 2, say: "order summary" },
  { id: "form", box: [10, 24, 104, 122], r: 5, h: 3, rest: 3, say: "form · no notice" },
  { id: "name", box: [18, 36, 96, 47], r: 3, h: 3, rest: 0, on: "form", say: "field · name" },
  { id: "email", box: [18, 53, 96, 64], r: 3, h: 3, rest: 0, on: "form", say: "field · email" },
  { id: "box", box: [17, 71, 30, 84], r: 2.6, h: 4, rest: 8, on: "form", say: "box · ticked" },
  { id: "button", box: [18, 100, 58, 112], r: 3, h: 4, rest: 0, on: "form", say: "button" },
  { id: "pixel", round: [150, 108, 5], h: 6, rest: 0, say: "pixel · early" },
];

/** The share of the full lift at distance d from the loupe, for radius R: 1 → .3 at half → .06 beyond. */
const falloff = (d, R) => (d <= 0 ? 1 : d < R / 2 ? 1 - (d / (R / 2)) * 0.7 : d < R ? 0.3 - ((d - R / 2) / (R / 2)) * 0.24 : 0.06);

/** How far a ground point is from a part's footprint (0 inside it). */
function gap(p, [x, y]) {
  if (p.round) return Math.max(0, Math.hypot(x - p.round[0], y - p.round[1]) - p.round[2]);
  const [x0, y0, x1, y1] = p.box;
  return Math.hypot(Math.max(x0 - x, 0, x - x1), Math.max(y0 - y, 0, y - y1));
}
const area = (p) => (p.round ? Math.PI * p.round[2] ** 2 : (p.box[2] - p.box[0]) * (p.box[3] - p.box[1]));
const centre = (p) => (p.round ? [p.round[0], p.round[1]] : [(p.box[0] + p.box[2]) / 2, (p.box[1] + p.box[3]) / 2]);
const shift = (ring, cx, cy) => ring.map((q) => ({ ...q, u: q.u + cx, v: q.v + cy }));

function mount({ stage, svg, read }, value) {
  const bag = disposer();
  let R = value, over = null;

  // Fitted with the loupe at its far corners and every part fully lifted, so no pose leaves the frame.
  const C = Cam(45, 0.5, 1.5);
  fit(C, [[0, 0, -PT], [W, H, -PT], [W, 0, -PT], [0, H, -PT], [-30, 10, LZ + 3], [W, H, LZ + 3]], 200, 166);
  const P = proj(C), front = facing(C);
  const g = mk("g", {}, svg);

  // The page: one thin rounded sheet.
  const [pr, pi] = rings(0, 0, W, H, 7, 1.6);
  put(solid(g), prism(P, front, pr, pi, -PT, 0));

  // Each part: a group holding its dashed drops (behind it), its solid, and the marks it really has.
  const byId = new Map();
  for (const p of PARTS) {
    const grp = mk("g", {}, g);
    const [ring, inner] = p.round
      ? [shift(circ(p.round[2], 16), p.round[0], p.round[1]), shift(circ(p.round[2] - 1.2, 16), p.round[0], p.round[1])]
      : rings(...p.box, p.r, 0.9);
    const part = { ...p, ring, inner, sp: spring(p.rest, { eps: 0.03 }), drop: mk("path", { class: "nf dash" }, grp), el: solid(grp), grp, z0: 0, drawn: NaN };
    byId.set(p.id, part);
  }
  const parts = [...byId.values()];
  // Where each part's top sits at rest: the hit test reads these, never the pose on screen (rule 01).
  for (const p of parts) p.restTop = (p.on ? byId.get(p.on).restTop : 0) + p.rest + p.h;
  const box = byId.get("box"), form = byId.get("form"), bar = byId.get("bar"), sum = byId.get("summary"), pix = byId.get("pixel");
  const tick = mk("path", { class: "nf" }, box.grp);
  const formLines = mk("path", { class: "nf lo" }, form.grp);
  const sumLines = mk("path", { class: "nf lo" }, sum.grp);
  const barLine = mk("path", { class: "nf lo" }, bar.grp);
  const barDots = [0, 1, 2].map(() => flatDot(bar.grp, C, 0.9, "dot off"));
  const pixDot = flatDot(pix.grp, C, 0.8, "dot m");
  // The form's label lines sit on the form, so they must be painted before the fields on it.
  byId.get("name").grp.before(formLines);

  // The loupe, painted last: a dashed drop to what it looks at and a dot there, the handle
  // reaching back over the empty corner, then the rim in front of it.
  const lens = { x: spring(23.5), y: spring(77.5) };
  const look = mk("path", { class: "nf dash" }, g), aim = flatDot(g, C, 0.9, "dot m");
  const handle = solid(g);
  const rim = mk("path", { class: "nf sil" }, g), rimIn = mk("path", { class: "nf lo" }, g);

  /** Draws one part at its spring's lift, on top of what it sits on; skips it when nothing moved. */
  function drawPart(p) {
    const base = p.on ? byId.get(p.on).z1 : 0;
    const z0 = base + Math.max(0, p.sp.x), z1 = z0 + p.h;
    p.z1 = z1;
    if (z0 === p.drawn) return;
    p.drawn = z0;
    put(p.el, prism(P, front, p.ring, p.inner, z0, z1));
    p.drop.setAttribute("d", z0 - base > 0.6 ? extremes(P, p.ring).map((q) => seg(P(q.u, q.v, base), P(q.u, q.v, z0))).join("") : "");
  }
  /** The marks that ride on a part's top: the tick, the label lines, the address, the dots. */
  function drawMarks() {
    const t = box.z1, f = form.z1, s = sum.z1, b = bar.z1;
    tick.setAttribute("d", open([P(19.6, 77.2, t), P(22.4, 80.6, t), P(27.8, 73.6, t)]));
    formLines.setAttribute("d", seg(P(18, 29.5, f), P(62, 29.5, f)) + seg(P(34, 77.5, f), P(84, 77.5, f)) + seg(P(34, 89, f), P(74, 89, f)));
    sumLines.setAttribute("d", [32, 42, 50, 58, 74].map((y, k) => seg(P(122, y, s), P(k === 0 ? 142 : 156, y, s))).join(""));
    barLine.setAttribute("d", seg(P(30, 10, b), P(96, 10, b)));
    barDots.forEach((el, k) => place(el, P(9 + k * 5, 10, b)));
    place(pixDot, P(pix.round[0], pix.round[1], pix.z1));
  }
  /** The loupe at its springs' place: the rim at height LZ, the handle reaching back from it. */
  function drawLens() {
    const x = lens.x.x, y = lens.y.x;
    const outer = shift(circ(R, 32), x, y), inner = shift(circ(R - 2.4, 32), x, y);
    // The rim is a short band: its whole top edge, and the half of its bottom edge facing us.
    rim.setAttribute("d", open(ringAt2(outer, LZ + 2, true)) + open(ringAt2(run(outer, front), LZ, false)));
    rimIn.setAttribute("d", open(ringAt2(inner, LZ + 2, true)));
    // The drop ends on the top of whatever lies under the loupe's centre, or on the page.
    const z = parts.reduce((top, p) => (gap(p, [x, y]) <= 0 ? Math.max(top, p.z1) : top), 0);
    look.setAttribute("d", seg(P(x, y, LZ), P(x, y, z)));
    place(aim, P(x, y, z));
    const [hr, hi] = rings(x - R - HANDLE, y - 2.6, x - R + 1, y + 2.6, 2.6, 0.9);
    put(handle, prism(P, front, hr, hi, LZ, LZ + 3.5));
  }
  /** A ring's points at height z, closed back to its start when asked. */
  const ringAt2 = (ring, z, closed) => (closed ? ring.concat(ring[0]) : ring).map((q) => P(q.u, q.v, z));

  const B = register(stage, (dt) => {
    let m = false;
    if (stepS(lens.x, dt)) m = true;
    if (stepS(lens.y, dt)) m = true;
    for (const p of parts) { if (stepS(p.sp, dt)) m = true; drawPart(p); }
    drawMarks();
    drawLens();
    return m;
  });
  bag.add(B.unregister);

  /** Retargets every spring from where the loupe is asked to look (null: back to rest). */
  function retarget() {
    let pick = null;
    if (over) {
      // Each part is tested on the plane of its own resting top; the smallest one hit wins.
      const hits = parts.map((p) => [p, unproj(C, over[0], over[1], p.restTop)]).filter(([p, q]) => gap(p, q) <= 1.5);
      hits.sort((a, b) => area(a[0]) - area(b[0]));
      pick = hits[0]?.[0] ?? null;
      const at = hits[0]?.[1] ?? unproj(C, over[0], over[1], 0);
      lens.x.t = clamp(at[0], 8, W); lens.y.t = clamp(at[1], 0, H);
      for (const p of parts) p.sp.t = LIFT * falloff(gap(p, [lens.x.t, lens.y.t]), R);
    } else {
      [lens.x.t, lens.y.t] = centre(box);
      for (const p of parts) p.sp.t = p.rest;
    }
    const lit = over ? pick : box;
    for (const p of parts) p.el.sil.classList.toggle("hi", p === lit);
    tick.classList.toggle("hi", lit === box);
    read.textContent = !over ? "rest" : pick ? pick.say : "page";
    B.wake();
  }
  retarget();

  bag.add(pointer(stage, {
    move: (p) => { over = p; retarget(); },
    leave: () => { over = null; retarget(); },
  }));
  bag.add(() => svg.replaceChildren());

  return {
    set: (v) => { R = v; B.wake(); if (over) retarget(); },
    destroy: bag.dispose,
  };
}

hairline({
  name: "loupe",
  means: "A loupe over a checkout page: the parts under it lift off the page, and the read-out names what Adrian finds there.",
  rules: [1, 3, 4, 5],
  range: [16, 24, 34],
  tour: [[178, 168], [223, 247], [264, 169], null],
  mount,
});
})();
