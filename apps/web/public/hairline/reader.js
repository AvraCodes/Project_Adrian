/**
 * Reader: a tray of ten pages and the loupe that reads them, in the same family
 * as Loupe. Reading runs from the front of the tray to the back. Pages already
 * read tip forward, filed; pages still to read lean back; the page being read
 * stands up into the loupe. The value is how many
 * pages have been read, so as a scan advances the loupe steps along the tray and
 * each page tips forward in turn. The pointer lifts any page to look at it, and
 * the read-out says whether it has been read. Each page's number is punched on
 * its tab in dots.
 *
 * The pattern: discrete items, as in Riffle. Tweens with a stagger by distance,
 * a hit test on the pages' resting centres along the row, and the loupe group
 * moved in the paint order to sit just in front of the page it reads.
 */
// Adrian's only change to this vendored file: the code runs inside its own function,
// so its top-level names (Cam, W, mount…) stay private. Without it, loading the
// second figure on one visit (e.g. reader.js after loupe.js) fails with
// "Identifier 'Cam' has already been declared" and that drawing never appears.
(() => {
const {
  Cam, clamp, facing, fillet, fit, hull, open, poly, proj, rad, rings, ringAt, rrect, run, seg,
  prism, put, solid, tdone, tset, tval, tween, disposer, mk, place, pointer, register,
} = HL;

const N = 10, W = 84, H = 56, G = 11, TW = 24, TH = 7, TK = 1.4, STAG = 40;
const BACK = -14, FWD = 30, READ = 24, LIFT = 16, LR = 19, HANDLE = 22;
const X0 = -5, X1 = W + 5, Y0 = -9, Y1 = (N - 1) * G + 9, WH = 18, WR = 6, WT = 2.4;
const LLR = (pts) => (pts[0][0] <= pts[pts.length - 1][0] ? pts : pts.slice().reverse());

/** The tray, which never moves: `far` is painted before the pages, `near` after them; each entry is [d, class]. */
function tray(P, front, outer, inner) {
  const far = [
    [poly(hull(ringAt(P, outer, 0).concat(ringAt(P, outer, WH)))), "sil"],
    [poly(ringAt(P, inner, WH)), "nf"],
    [open(ringAt(P, run(inner, (q) => !front(q)), 2.5)), "nf lo"],
  ];
  const iF = LLR(ringAt(P, run(inner, front), WH)), oT = LLR(ringAt(P, run(outer, front), WH)), oB = LLR(ringAt(P, run(outer, front), 0));
  const near = [
    [poly([...iF, oT[oT.length - 1], ...oB.slice().reverse(), oT[0]]), "fo"],
    [open(oT), "nf lo"],
    [open(iF), "nf"],
    [open([oT[0], ...oB, oT[oT.length - 1]]), "nf sil"],
  ];
  return { far, near };
}

/** Page i, back to front: its number (1 at the front, read first), its tab's place, and its filleted outline with the tab. */
function page(i) {
  const t0 = [8, 32, 54][i % 3];
  const shape = fillet(
    [[0, 0], [W, 0], [W, H], [t0 + TW, H], [t0 + TW, H + TH], [t0, H + TH], [t0, H], [0, H]],
    [1, 1, 3.2, 1.8, 2.4, 2.4, 1.8, 3.2],
  );
  return { n: N - i, t0, shape };
}

/** Page i leaning th degrees and lifted: its paths (a web page's bar, text and a form box) and its ten punches. */
function pose(P, i, t0, shape, th, lift) {
  const yb = i * G, s = Math.sin(rad(th)), c = Math.cos(rad(th));
  const w = (u, v) => P(u, yb + v * s, v * c + lift);
  const wb = (u, v) => P(u, yb + v * s - TK * c, v * c + TK * s + lift);
  const punch = [];
  for (let k = 0; k < 10; k++) punch.push(w(t0 + TW / 2 + ((k % 5) - 2) * 3.6, H + TH / 2 + (0.5 - Math.floor(k / 5)) * 2.8));
  const form = rrect(8, 8, 46, 26, 2.5, 3).map((q) => w(q.u, q.v));
  return {
    back: poly(shape.map((p) => wb(p[0], p[1]))),
    face: poly(shape.map((p) => w(p[0], p[1]))),
    head: seg(w(6, H - 8), w(W - 6, H - 8)),
    rules: [H - 17, H - 23, H - 29].map((v, k) => seg(w(6, v), w(W - (k === 2 ? 34 : 6), v))).join("") + seg(w(54, 17), w(W - 8, 17)),
    form: poly(form),
    punch,
  };
}

function mount({ stage, svg, read }, value) {
  const bag = disposer();
  let done = clamp(Math.round(value), 0, N), act = -1;

  // Fitted to the tray with a page standing in the loupe at either end, so no pose leaves the frame.
  const C = Cam(45, 0.5, 1.52);
  fit(C, [[X0, Y0, 0], [X1, Y1, -6], [X1, Y0, 0], [X0, Y1, 0], [X0, Y0, H + TH + READ + 6], [X1 + 12, Y1, H + READ]], 200, 170);
  const P = proj(C), front = facing(C);
  const outer = rrect(X0, Y0, X1, Y1, WR, 6), inner = rrect(X0 + WT, Y0 + WT, X1 - WT, Y1 - WT, WR - WT, 6);
  const paths = tray(P, front, outer, inner);

  const g = mk("g", {}, svg);
  for (const [d, cls] of paths.far) mk("path", { d, class: cls }, g);
  const pages = [];
  for (let i = 0; i < N; i++) {
    const { n, t0, shape } = page(i);
    const grp = mk("g", {}, g);
    const back = mk("path", { class: "lo" }, grp), face = mk("path", { class: "sil" }, grp);
    const head = mk("path", { class: "nf" }, grp), rules = mk("path", { class: "nf lo" }, grp), form = mk("path", { class: "nf lo" }, grp);
    const punch = [];
    for (let k = 0; k < 10; k++) punch.push(mk("circle", { r: 0.95, class: "dot " + (k === n - 1 ? "m" : "off") }, grp));
    pages.push({ n, t0, shape, grp, back, face, head, rules, form, punch, a: tween(BACK), z: tween(0) });
  }
  for (const [d, cls] of paths.near) mk("path", { d, class: cls }, g);

  // The loupe: a ring held upright just in front of the page it reads, its handle out to the side.
  const lens = mk("g", {}, g);
  const rimBack = mk("path", { class: "nf lo" }, lens), rim = mk("path", { class: "nf sil" }, lens), rimIn = mk("path", { class: "nf lo" }, lens);
  const handle = solid(lens);
  const ly = tween(0);
  const ring = (y, r, cz) => Array.from({ length: 41 }, (_, k) => P(W / 2 + r * Math.cos((k / 40) * 2 * Math.PI), y, cz + r * Math.sin((k / 40) * 2 * Math.PI)));
  let lensAt = -1;

  function drawLens(now) {
    const y = tval(ly, now) * G + 5, cz = H * 0.55 + READ;
    rimBack.setAttribute("d", open(ring(y - 1.8, LR, cz)));
    rim.setAttribute("d", open(ring(y, LR, cz)));
    rimIn.setAttribute("d", open(ring(y, LR - 2.4, cz)));
    const [hr, hi] = rings(W / 2 + LR - 1, y - 2.2, W / 2 + LR + HANDLE, y + 0.4, 1.3, 0.6);
    put(handle, prism(P, front, hr, hi, cz - 2.6, cz + 2.6));
  }
  function draw(i, now) {
    const pg = pages[i], q = pose(P, i, pg.t0, pg.shape, tval(pg.a, now), tval(pg.z, now));
    pg.back.setAttribute("d", q.back);
    pg.face.setAttribute("d", q.face);
    pg.head.setAttribute("d", q.head);
    pg.rules.setAttribute("d", q.rules);
    pg.form.setAttribute("d", q.form);
    pg.punch.forEach((el, k) => place(el, q.punch[k]));
  }

  const B = register(stage, (_dt, now) => {
    let moving = !tdone(ly, now);
    pages.forEach((pg, i) => { draw(i, now); if (!tdone(pg.a, now) || !tdone(pg.z, now)) moving = true; });
    drawLens(now);
    return moving;
  });
  bag.add(B.unregister);

  // The pointer picks the page whose resting centre is nearest along the row (rule 01).
  const centres = pages.map((_, i) => P(W / 2, i * G, H / 2)[0]);
  const top = P(W / 2, 0, H + TH + READ + 10)[1], bottom = P(W / 2, Y1, 0)[1] + 12;
  function hit([x, y]) {
    if (y < top || y > bottom) return -1;
    let best = -1, d = Infinity;
    centres.forEach((cx, i) => { if (Math.abs(cx - x) < d) { d = Math.abs(cx - x); best = i; } });
    return d < G ? best : -1;
  }

  // Position i holds page N - i: the pages read so far are the `done` nearest the front.
  const isRead = (i) => N - i <= done;
  const readingAt = () => N - 1 - Math.min(done, N - 1);
  const status = (i) => (i === readingAt() && done < N ? "now" : isRead(i) ? "read" : "next");
  /** Lays the tray out for `done` pages read, with page `a` lifted (-1: none). The stagger spreads from the page that changed. */
  function layout(from) {
    const now = performance.now(), reading = readingAt();
    pages.forEach((pg, i) => {
      const delay = Math.abs(i - from) * STAG;
      const th = i === reading ? 0 : isRead(i) ? FWD : BACK;
      tset(pg.a, th, now, delay);
      tset(pg.z, (i === reading ? READ : 0) + (i === act ? LIFT : 0), now, delay);
      const lit = act >= 0 ? i === act : i === reading;
      pg.face.classList.toggle("hi", lit); pg.head.classList.toggle("hi", lit);
      pg.punch[pg.n - 1].classList.toggle("m", !lit);
    });
    tset(ly, reading, now, 0);
    // The loupe sits in front of the page it reads, so the pages nearer the viewer still cover it.
    if (reading !== lensAt) { lensAt = reading; pages[reading].grp.after(lens); }
    read.textContent = act < 0 ? "rest" : `page ${String(N - act).padStart(2, "0")} · ${status(act)}`;
    B.wake();
  }
  layout(readingAt());

  bag.add(pointer(stage, {
    move: (p) => { const a = hit(p); if (a !== act) { const from = a >= 0 ? a : act; act = a; layout(from); } },
    leave: () => { if (act >= 0) { const from = act; act = -1; layout(from); } },
  }));
  bag.add(() => svg.replaceChildren());

  return {
    set: (v) => { const d = clamp(Math.round(v), 0, N); if (d !== done) { done = d; layout(readingAt()); } },
    destroy: bag.dispose,
  };
}

hairline({
  name: "reader",
  means: "A loupe reads a tray of pages in turn: read pages lean forward, the one being read stands up into the loupe.",
  rules: [1, 2, 4, 6],
  range: [0, 5, 10],
  tour: [[159, 191], [206, 168], [241, 150], null],
  mount,
});
})();
