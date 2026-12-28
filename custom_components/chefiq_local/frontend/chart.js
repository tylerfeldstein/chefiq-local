// The charts of one probe: the food above, what happened in the middle, the air below, all on one clock. Each panel has a straight scale of its own,
// so a slope in it means the same everywhere. A finger that moves sideways reads a moment, two fingers zoom time, up and down stays with the page.
// The views "20", "60" and "all" are the cook, "rest" counts from the moment it came out, "inside" is a heat map along the needle.
import { began, core, dips, edge, gaps, hope, middle, outside, pull, rate, restState, trend, whole } from "./numbers.js";
import { ago, between, brief, by as amount, clock, degrees, goal as aim, hour, inCelsius, inside as back, more, offset, range as within, shown as shownOf, shownBy, signature, span, t as say, weekday } from "./words.js";

// The middle is the line that counts, so it is nearly white. The other sensors are browned from the inside to the outside, like the food itself: they
// differ in how light they are, which colour-blind eyes see too
const BROWNED = ["#e0c49a", "#c2935a", "#a8743c"];
export const MIDDLE = "#f5f5f1", AIR = "#ee6c10", tones = (spot) => { let n = 0; return [0, 1, 2, 3].map((i) => (i === spot ? MIDDLE : BROWNED[n++] ?? BROWNED[2])); };
let COLOURS = tones(0);   // of the chart that is being drawn
const RED = "#ff5961", PAPER = "#f5f5f1", QUIET = "#a8a8a3", CARD = "#181818";
const LEFT = 40, ROOM = 92, RAIL = 34, AXIS = 22, STRIP = 44;   // px: the scale's numbers, the labels after the last reading, the marks, the clock, the overview
const SHORT = 300, STAY = 4000, QUICK = 340, BEAT = 20000, HOLE = 420;     // s: the shortest window; ms: how long a read moment stays, a change of view takes, how often time moves on without readings; s: a sensor that is missing for longer is gone
const known = (v) => v != null && Number.isFinite(v), clamp = (v, a, b) => Math.max(a, Math.min(b, v)), px = (v) => Math.round(v * 10) / 10;
const safe = (s) => String(s).replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
// How wide a text will be. It is measured in the chart itself, because only there the font and its figures of equal width are the right ones
const widths = new Map(); let pen = null;
const wide = (s, size = 13) => { s = String(s).replace(/\d/g, "0"); const key = `${size} ${s}`; if (!widths.has(key)) { if (pen) { pen.style.fontSize = `${size}px`; pen.textContent = s; } const w = pen?.getComputedTextLength(); if (!w) return s.length * size * 0.6; widths.set(key, w + 1); } return widths.get(key); };
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches || document.hidden;

// The heat map: fixed steps of 10°F or 5°C, the same in every cook, and always lighter when hotter
const HEAT = [[40, 30, 20, 52], [60, 62, 24, 74], [80, 101, 28, 76], [100, 143, 33, 64], [120, 180, 42, 44], [140, 216, 72, 36], [160, 238, 116, 42], [180, 248, 166, 64], [200, 253, 212, 108], [220, 255, 243, 200]];
const heat = (t) => { const v = clamp(t, 40, 219.9), i = HEAT.findLastIndex((s) => s[0] <= v), a = HEAT[i], b = HEAT[i + 1], f = (v - a[0]) / 20; return `rgb(${[1, 2, 3].map((k) => Math.round(a[k] + (b[k] - a[k]) * f)).join(" ")})`; };

// Drawn around 0, 0. The chef's own marks are solid, those that the page found are lines
const MARKS = {
  in: ["chart.in", "M0 -8V3M-4 -1L0 3L4 -1M-7 2.5V7H7V2.5"], out: ["chart.out", "M0 3V-8M-4 -4L0 -8L4 -4M-7 2.5V7H7V2.5"], dip: ["chart.dip", "M-8.5 -4H-4.5L0 5.5L4.5 -4H8.5"], top: ["chart.top", "M0 -6.5L7.5 6H-7.5Z"],
  bare: ["chart.bare", "M-7.5 7.5L1 -1M0 -5L4 -8.5L8 -4L5 0Z"], turned: ["kind.turned", "M-6.5 -.5A6.5 6.5 0 0 1 4.8 -4.5M5.5 -8.5V-4H1M6.5 .5A6.5 6.5 0 0 1 -4.8 4.5M-5.5 8.5V4H-1"],
  basted: ["kind.basted", "M0 -8.5C3.5 -3.5 6 -1 6 2A6 6 0 0 1 -6 2C-6 -1 -3.5 -3.5 0 -8.5Z", true], wrapped: ["kind.wrapped", "M-8 -5.5H8V5.5H-8ZM-8 -5.5L-3.5 0L-8 5.5M8 -5.5L3.5 0L8 5.5"], off_heat: ["kind.off_heat", "M0 -8.5C1 -4.5 5.5 -3 5.5 2A5.5 6 0 0 1 -5.5 2C-5.5 -.5 -3.5 -2 -3 -4M-8 8L8 -8"],
  on_heat: ["kind.on_heat", "M0 -8.5C1 -4.5 5.5 -3 5.5 2A5.5 6 0 0 1 -5.5 2C-5.5 -.5 -3.5 -2 -3 -4C-2 -3.5 -1 -3 -1 -2.5C0 -4 .5 -6.5 0 -8.5Z", true], heat: ["kind.heat", "M-4 7V-7M-7.5 -3.5L-4 -7L-.5 -3.5M4 -7V7M.5 3.5L4 7L7.5 3.5"], other: ["note", "M-4.5 8V-7H6.5L3 -3L6.5 1H-4.5", true],
};

const FIRM = new Set(["out", "top", "bare"]);
const tipsOf = (st) => [0, 1, 2, 3].slice(0, st.o.sensors);   // the sensors that this thermometer has
let lone = false;   // it has only one, which needs no number

const CSS = `
.cc { position: relative; font-size: 15px; line-height: 1.3; color: ${PAPER}; font-feature-settings: "tnum"; -webkit-user-select: none; user-select: none; -webkit-touch-callout: none; }
.cc-read { position: absolute; z-index: 1; left: 0; right: 0; bottom: 100%; height: 48px; display: grid; grid-template-columns: minmax(max-content, 1.35fr) minmax(max-content, 1fr) minmax(max-content, .9fr) minmax(max-content, 1.1fr) 50px; gap: 0 8px; align-items: start; background: var(--card, ${CARD}); } .cc-read[hidden] { display: none; } .cc-read > div { min-width: 0; white-space: nowrap; }
.cc-read span { display: flex; align-items: center; gap: 5px; height: 19px; font-size: 13px; color: ${QUIET}; } .cc-read b { display: block; font-size: 18px; line-height: 25px; font-weight: 700; letter-spacing: -.015em; }
.cc[data-tiny] .cc-read { gap: 0 5px; grid-template-columns: minmax(max-content, 74px) minmax(max-content, 1fr) minmax(max-content, .9fr) minmax(max-content, 1.2fr) 44px; } .cc[data-tiny] .cc-now { width: 44px; } .cc[data-tiny] .cc-read b { font-size: 16px; letter-spacing: -.03em; }
.cc-dots { display: none; } .cc[data-wide] .cc-read:not([data-fit="2"], [data-fit="3"], [data-fit="4"]) { grid-template-columns: minmax(max-content, 92px) minmax(max-content, 62px) minmax(max-content, 58px) minmax(max-content, 70px) minmax(max-content, 1fr) 50px; } .cc[data-wide] .cc-dots { display: grid; grid-template-columns: repeat(4, max-content); justify-content: space-evenly; align-items: center; gap: 0 10px; height: 44px; }
.cc[data-wide] .cc-read[data-fit="1"] .cc-dots { grid-template-columns: repeat(2, max-content); } .cc[data-wide] .cc-read:is([data-fit="2"], [data-fit="3"], [data-fit="4"]) .cc-dots { display: none; } .cc-read[data-fit="4"] { grid-template-columns: minmax(max-content, 1.35fr) minmax(max-content, 1fr) minmax(max-content, .9fr) 44px !important; } .cc-read[data-fit="4"] [data-k=rate] { display: none; } .cc-dots > div { display: flex; align-items: center; gap: 4px; } .cc-dots > [hidden] { display: none; } .cc-dots b { font-size: 16px; line-height: 22px; font-weight: 650; letter-spacing: -.01em; }
.cc i { flex: none; color: var(--c); font-style: normal; font-size: 14px; font-weight: 650; line-height: 1; }
.cc .old { color: #ffb020; }
.cc-now { width: 50px; height: 44px; padding: 0; text-align: center; border: 0; border-radius: 12px; font: inherit; font-weight: 680; color: #0a0a0a; background: ${PAPER}; cursor: pointer; touch-action: manipulation; -webkit-tap-highlight-color: transparent; }
.cc-plot { position: relative; } .cc-plot svg { position: absolute; inset: 0; display: block; overflow: visible; pointer-events: none; } .cc-glass { position: absolute; inset: 0; touch-action: pan-y; cursor: crosshair; -webkit-tap-highlight-color: transparent; }
.cc-strip { position: absolute; left: 0; right: 0; bottom: 0; height: ${STRIP}px; touch-action: pan-y; cursor: grab; -webkit-tap-highlight-color: transparent; } .cc-marks button { position: absolute; width: 36px; height: 44px; margin: -22px 0 0 -18px; padding: 0; border: 0; background: none; pointer-events: none; }
.cc :focus-visible { outline: 3px solid ${PAPER}; outline-offset: 1px; border-radius: 8px; } .cc[data-touch] .cc-glass:focus-visible, .cc[data-touch] .cc-strip:focus-visible { outline: 0; }
.cc svg text { font-size: 13px; font-weight: 500; fill: ${QUIET}; } .cc svg .m { text-anchor: middle; } .cc svg .e { text-anchor: end; } .cc svg .p { fill: ${PAPER}; font-weight: 650; } .cc svg .h { paint-order: stroke; stroke: ${CARD}; stroke-width: 4px; stroke-linejoin: round; } .cc svg .r { fill: ${RED}; font-weight: 700; } .cc svg .n { font-weight: 650; font-size: 13px; } .cc svg .v { fill: ${PAPER}; font-weight: 700; font-size: 14px; }
.cc-plot > svg:first-child text.h { transition: opacity .15s; } .cc[data-reading] .cc-plot > svg:first-child text.h { opacity: .22; }
.cc-say { margin: 8px 0 0; min-height: 24px; color: ${QUIET}; text-wrap: pretty; }
.cc[data-low] .cc-say { position: absolute; width: 1px; height: 1px; min-height: 0; overflow: hidden; clip-path: inset(50%); }
.cc-pen { position: absolute; visibility: hidden; white-space: nowrap; } .cc-table { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }`;

const STATES = new WeakMap();

/* options: {rows: [[second, air, tip 1 to 4]], sensors: how many it has (1 to 4), spot, target, forecast, out, bare, marks, rest, said, gaps, now, past: null or {rows, name, day, out}, hidden: Set of 0 to 3, "air", "goal", "past", view: "20" | "60" | "all" | "rest" | "inside", live,
   docked: the probe lies in its dock, stopped: true without a connection (then time stands still), height of everything, onread(row or null, time or null, expected or null), onview(view or null)}. Also taken: began and seen of the cook (for "In"), pulled, alert is target.
   onread(null, null): back at now. onread(null, time): a moment without a reading, not heard or, with what is expected then, still to come. onview(null): the fingers chose a window of their own.
   While a moment is read, its values stand on the 48 px above the host: the page has the keys for the lines there, which nobody needs at that time */
export function chart(host, options) {
  let st = STATES.get(host);
  if (!st || st.root.parentNode !== host) STATES.set(host, st = setup(host));
  const before = st.o, o = st.o = { hidden: new Set(), marks: [], live: true, view: "all", sensors: 4, ...options };
  know(st);
  if (o.view != null && o.view !== before?.view) { st.kind = o.view; st.own = null; if (before && (before.out !== o.out || kindOf(o.view) !== kindOf(before.view))) leave(st, false); }
  if (o.id !== before?.id) st.shown = null;
  if ((st.kind === "rest" && !o.out) || (st.kind === "inside" && o.sensors < 2)) st.kind = "all";
  st.given = [o.now, Date.now()]; if (o.live && !o.bare) st.beat ??= setInterval(() => beat(st), BEAT);
  draw(st, !!before && before.view !== o.view);
}
// A probe that falls silent sends nothing, so nobody calls chart(). Time goes on nevertheless: "now" becomes "4 min ago", then "Not heard"
function beat(st) {
  const o = st.o;
  if (!st.root.isConnected || !o.live || o.bare || o.stopped) { clearInterval(st.beat); st.beat = null; return; }
  if (document.hidden || st.busy || o.now == null) return;
  o.now = st.given[0] + (Date.now() - st.given[1]) / 1000; know(st); draw(st);
}
// Which views show something else than the whole cook. The page greys the other keys out
export const differs = (view, { rows, began: from = null, now }) => { const back = { 20: 1200, 60: 3600 }[view]; if (!back) return true; const all = whole(rows), start = Math.max(all[0]?.[0] ?? now, (from ?? began(all) ?? 0) - SHORT); return now - start > back * 1.05; };
// After three minutes without a word nothing is said about now, and nothing about later
const silent = (st) => st.o.live && !st.o.bare && st.k.now - st.k.last > 180;
const kindOf = (view) => (view === "rest" || view === "inside" ? view : "cook");

function setup(host) {
  const root = document.createElement("div"); root.className = "cc";
  const cell = (key) => `<div data-k="${key}"><span></span><b></b></div>`;
  root.innerHTML = `<style>${CSS}</style><div class="cc-read" hidden>${["time", "middle", "air", "rate"].map(cell).join("")}<div class="cc-dots">${COLOURS.map(() => "<div><i></i><b></b></div>").join("")}</div><button type="button" class="cc-now"></button></div>
    <div class="cc-plot"><svg></svg><svg></svg><svg style="visibility:hidden"><text style="font-weight:690"></text></svg><div class="cc-glass" role="slider" tabindex="0"></div><div class="cc-marks"></div><div class="cc-strip" role="slider" tabindex="0"></div></div><p class="cc-say"></p><table class="cc-table"></table><span class="cc-pen" aria-hidden="true">0000 heard</span>`;
  for (const el of root.querySelectorAll(".cc-read > div, svg")) el.setAttribute("aria-hidden", "true");
  host.replaceChildren(root);
  const $ = (s) => root.querySelector(s), [base, over] = root.querySelectorAll("svg");
  const st = { host, root, base, over, glass: $(".cc-glass"), head: $(".cc-read"), strip: $(".cc-strip"), plot: $(".cc-plot"), marksEl: $(".cc-marks"), nowKey: $(".cc-now"), say: $(".cc-say"), table: $(".cc-table"), cells: Object.fromEntries([...root.querySelectorAll("[data-k]")].map((el) => [el.dataset.k, el.children])), dots: [...root.querySelectorAll(".cc-dots > div")],
    pen: root.querySelector("svg:last-of-type text"), id: `c${Math.random().toString(36).slice(2, 8)}`, kind: "all", own: null, read: null, shown: null, fingers: new Map() };
  st.nowKey.onclick = () => { leave(st, false); if (away(st)) st.own = { back: (st.own.to - st.own.from) * (1 - ROOM / st.lay.wide) }; draw(st, true); st.glass.focus({ preventScroll: true }); };
  hands(st);
  // The font of the page may come later than the first chart. Then this word changes its width
  new ResizeObserver(() => { widths.clear(); if (st.shown) { pen = st.pen; draw(st); } }).observe(root.querySelector(".cc-pen"));
  let was = 0;
  new ResizeObserver(() => { const w = host.clientWidth; if (w && w !== was && st.o) { was = w; st.shown = null; st.fit = 0; draw(st); } }).observe(host);
  return st;
}

// ---- what is known about the cook, worked out once for each new set of readings ----
function know(st) {
  const o = st.o, all = whole(o.rows), last = all.at(-1)?.[0], key = `${all.length},${all[0]?.[0]},${last},${o.spot},${o.out},${o.bare},${o.live},${o.began},${o.pulled}`;
  o.goal = o.target ?? null;
  if (st.key !== key) {
    st.key = key;
    const spot = middle(o.out ? all.filter((r) => r[0] <= o.out) : all, o.spot), bare = o.bare ?? (o.out && !o.live ? pull(all, o.out, spot) : null), rows = bare ? all.filter((r) => r[0] <= bare) : all, away = outside(rows, o.out);
    const began0 = o.began ?? began(rows), holes = gaps(rows);
    st.k = { rows, spot, bare, away, began: began0, holes, last: rows.at(-1)?.[0], step: rows.length > 1 ? (rows.at(-1)[0] - rows[0][0]) / (rows.length - 1) : 0, dips: dips(rows, { from: began0, out: o.out }), fact: rate(rows, spot) };
    st.k.rate = trend(rows, spot);
  }
  const k = st.k, base = k.began ?? k.rows[0]?.[0] ?? 0;
  k.now = o.live && !o.bare ? Math.max(o.now ?? 0, k.last ?? 0) : k.last;
  k.start = Math.max(k.rows[0]?.[0] ?? 0, (k.began ?? 0) - SHORT);
  k.rest = o.out ? restState(k.rows, { out: o.out, spot: k.spot, bare: k.bare, pulled: o.pulled }, o.live ? k.now : null) : null;
  if (o.gaps?.length) k.holes = o.gaps.map((g) => (g[0] < 1e8 ? [g[0] + base, g[1] + base] : g));
  const list = [];
  if (k.began != null && o.seen !== false && k.rows[0] && k.began - k.rows[0][0] > 20) list.push({ at: k.began, kind: "in" });
  list.push(...k.dips.map((d) => ({ at: d.at, kind: "dip", more: say("chart.dip.more", { by: amount(d.depth), span: span(d.to - d.from) }) })), ...(o.marks ?? []).map((m) => ({ at: m.at, kind: MARKS[m.kind] ? m.kind : "other", more: m.text, own: true })));
  if (o.out) { list.push({ at: o.out, kind: "out" }); if (k.rest?.rise > 0.4 && k.rest.state !== "rising") list.push({ at: k.rest.at, kind: "top", heard: !k.rest.heardAll }); }
  if (k.bare) list.push({ at: Math.min(k.bare, k.last), kind: "bare" });
  k.marks = list.filter((m) => m.at <= k.now + 1).sort((a, b) => a.at - b.at);
  // Of a finished cook its highest moment counts, not its last reading
  k.rests = !o.live && o.out && k.rest?.rise > 0.4 ? k.rows.find((r) => r[0] >= k.rest.at && known(r[2 + k.spot])) ?? k.rows.at(-1) : k.rows.at(-1);
  k.hope = o.live && !k.bare ? hope(o.rest, k.rest) : null;
  // The earlier cook, moved so that both went in at the same moment
  const old = o.past && !o.hidden.has("past") ? whole(o.past.rows) : [];
  k.past = old.length ? (([first]) => { const zero = o.past.began ?? (first[0] > 1e8 ? began(old) ?? first[0] : 0), heart = o.past.spot ?? middle(o.past.out && first[0] > 1e8 ? old.filter((r) => r[0] <= o.past.out) : old.slice(0, Math.ceil(old.length * 0.7))), at = old.map((r) => [r[0] - (first[0] > 1e8 ? zero : 0), core(r, heart)]).filter((p) => known(p[1])); return at.map((p) => [p[0] + base, p[1]]); })(old) : null;
}

// ---- which part of time is shown ----
const roomFor = (st, back) => (back * ROOM) / Math.max(60, st.lay.wide - ROOM);
function entire(st) {
  const { k, o } = st, now = k.now;
  if (kindOf(st.kind) === "inside") return { from: k.start, to: Math.max(now, k.start + SHORT) };
  if (st.kind === "rest") { const long = now - o.out, after = k.hope?.after; return { from: o.out, to: o.out + Math.max(1200, long + roomFor(st, Math.max(long, 600)), after && after < long + 3600 ? after * 1.12 : 0) }; }
  const back = Math.max(now - k.start, SHORT), f = ahead(st);
  return { from: k.start, to: now + Math.max(roomFor(st, back), f ? (f.late - now <= back * 1.4 ? (f.late - now) * 1.06 : Math.max(back, 900)) : 0) };
}
// How far to the right a window of this length may go: to its own labels, or to the end of what is expected
const edgeOf = (st, long) => { const { k } = st; if (kindOf(st.kind) === "inside") return Math.max(k.now, k.start + SHORT); const all = entire(st), f = ahead(st), later = st.kind === "rest" ? (k.hope ? st.o.out + k.hope.after * 1.12 : 0) : f ? f.late + long * 0.04 : 0; return Math.min(Math.max(all.to, k.now), Math.max(k.now + (long * ROOM) / st.lay.wide, later)); };
const held = (st, from, long) => { const a = entire(st); return Math.max(a.from, Math.min(from, edgeOf(st, long) - long)); };
const ahead = (st) => { const f = st.o.forecast; return f && f.curve?.length && st.o.goal != null && !st.o.out && st.o.live && !st.o.docked && !st.o.hidden.has(st.k.spot) && f.late > st.k.now && !silent(st) ? f : null; };
function windowOf(st) {
  const all = entire(st), { k, own, kind } = st;
  if (own?.from != null) return own;
  const back = own?.back ?? { 20: 1200, 60: 3600 }[kind];
  if (!back || k.now - k.start <= back * 1.05) return all;
  const f = ahead(st);
  return { from: k.now - back, to: kindOf(kind) === "inside" ? k.now : k.now + Math.max(roomFor(st, back), f && f.late - k.now < back * 0.8 ? (f.late - k.now) * 1.12 : 0) };
}
const zoomed = (st, d) => { const a = entire(st); return (a.to - a.from) * 0.97 > d.to - d.from || d.from > a.from + (a.to - a.from) * 0.03; };
const away = (st) => st.own?.from != null && (st.own.to < st.k.now || st.own.from > st.k.now);

// ---- sizes ----
function sizes(st, d) {
  const w = Math.max(160, Math.round(st.host.clientWidth)), broad = w >= 600, small = w < 420, inside = st.kind === "inside";
  const h = st.o.low ? Math.max(130, Math.round(st.o.height)) : Math.max(inside ? 270 : 200, Math.round((st.o.height ?? (w < 520 ? 378 : 448)) - (small ? 48 : 28))), lay = { w, h, broad, small, right: inside ? w - 48 : w - 4, strip: d && zoomed(st, d) };
  lay.wide = lay.right - LEFT;
  return lay;
}
function panels(st, d) {
  const lay = st.lay, o = st.o, foot = lay.h - (lay.strip ? STRIP + 10 : 0), rail = st.k.marks.length ? RAIL : o.hidden.has("air") ? 8 : 24, top = 6;
  if (st.kind === "inside") {
    const free = foot - 20 - AXIS - 30 - 28 - 44, map = Math.round(free * 0.52);
    return { top: 20, food: map, rail: 0, air: 0, clock: 20 + map + AXIS - 6, legend: 20 + map + AXIS + 8, low: 20 + map + AXIS + 30 + 34, lowH: free - map, foot };
  }
  const share = together(st, d), air = o.hidden.has("air") || share ? 0 : Math.round(clamp(foot * 0.2, 54, 120)), food = foot - top - AXIS - rail - (air ? air + 4 : 0);
  return { top, food, rail, air, airTop: top + food + rail, clock: top + food + rail + (air ? air + 4 : 0) + 14, foot, share };
}
// While it rests, the air soon is about as warm as the food. Then one panel says more than two
function together(st, d) {
  const { o, k } = st;
  if (!o.out || o.hidden.has("air")) return false;
  const seen = k.rows.filter((r) => r[0] >= d.from && r[0] <= d.to), food = seen.flatMap((r) => tipsOf(st).filter((i) => !o.hidden.has(i)).map((i) => r[2 + i])).filter(known), air = seen.map((r) => r[1]).filter(known), slack = st.shown?.share ? 32 : 22;
  return food.length > 0 && air.length > 0 && Math.max(...air) <= Math.max(...food) + slack && Math.min(...air) >= Math.min(...food) - slack;
}

// ---- scales ----
const fit = (values, h, { least = 15, above = 12, below = 10 } = {}) => {
  let min = Math.min(...values), max = Math.max(...values);
  if (max - min < least) { min -= (least - max + min) * 0.4; max = min + least; }
  const per = (max - min) / Math.max(20, h - above - below);
  return [min - below * per, max + above * per];
};
// Round values at least `gap` px apart. One number alone is no scale, so then they may stand closer, and at worst the lowest and the highest round value remain
// They are round in the unit that is shown. Each is [°F, its text]
const STEPS = { F: [5, 10, 20, 25, 50, 100, 200, 500], C: [2, 5, 10, 20, 25, 50, 100, 200] };
const ticks = (low, high, h, gap) => {
  const steps = STEPS[inCelsius() ? "C" : "F"], lo = shownOf(low), hi = shownOf(high), per = h / (hi - lo), top = hi - 5 / per, of = (step) => { const out = []; for (let v = Math.ceil(lo / step) * step; v <= top; v += step) out.push(v); return out; };
  let i = steps.findIndex((s) => s * per >= gap); if (i < 0) i = steps.length - 1; let out = of(steps[i]);
  while (out.length < 2 && i > 0) { out = of(steps[--i]); if (out.length > 1 && steps[i] * per < 17) out = (out.at(-1) - out[0]) * per >= 17 ? [out[0], out.at(-1)] : [out.at(-1)]; }
  return out.map((v) => [back(v), degrees(back(v))]);
};
function range(st, d, p) {
  const { o, k } = st, f = ahead(st), close = (a, b) => a && b && !k.holes.some((g) => g[0] <= a[0] + 1 && g[1] >= b[0] - 1), seen = k.rows.filter((r, i) => (r[0] >= d.from || (st.kind !== "rest" && k.rows[i + 1]?.[0] >= d.from && close(r, k.rows[i + 1]))) && (r[0] <= d.to || (k.rows[i - 1]?.[0] <= d.to && close(k.rows[i - 1], r))));
  const ids = tipsOf(st).filter((i) => !o.hidden.has(i)), inFood = ids.filter((i) => !k.away.has(i)), air = seen.map((r) => r[1]).filter(known), outer = ids.filter((i) => k.away.has(i)).flatMap((i) => seen.map((r) => r[2 + i])).filter(known);
  const heart = seen.map((r) => r[2 + k.spot]).filter(known);
  let food = inFood.flatMap((i) => seen.map((r) => r[2 + i])).filter(known), above = 14, below = 12, goal = false;
  if (st.kind === "rest") {
    const e = k.hope ? [k.hope.low, k.hope.high] : [], hot = Math.max(...heart, ...e, k.rest?.pulled ?? -Infinity), cold = Math.min(...heart, k.rest?.pulled ?? Infinity);
    food = [...food.filter((v) => v < hot + 26 && v > cold - 24), hot, cold].filter(known); above = 30; below = 26;
    if (p.share) food.push(...air);
  } else {
    if (p.share) food.push(...air);
    if (!food.length) food = heart.length ? heart : air;
    const most = Math.max(...food), least = Math.min(...food);
    if (k.past && st.kind === "all" && !st.own) food.push(...k.past.filter((q) => q[0] >= d.from && q[0] <= d.to).map((q) => q[1]));
    goal = o.goal != null && !o.hidden.has("goal") && food.length > 0 && (!zoomed(st, d) || (f && f.early < d.to) || o.goal - most < Math.max(12, (most - least) * 0.5)) && o.goal > least - 20;
    if (goal) { food.push(o.goal); if (o.goal >= most) above = f ? 28 : 24; }
    if (f && d.to > k.now) { if (!goal) food.push(...way(st, f, f.likely).filter((c) => c[0] <= d.to).map((c) => c[1])); if (heart.length && heart.at(-1) - Math.min(...food) < 8) below = 40; }
  }
  const [lo, hi] = food.length ? fit(food, p.food, { above, below }) : [0, 100], [alo, ahi] = p.air ? fit([...air, ...outer, ...(air.length || outer.length ? [] : [70, 110])], p.air, { least: 40, above: 8, below: 8 }) : [0, 100];
  return { lo, hi, alo, ahi, goal };
}

// ---- drawing: everything goes from what is shown to what shall be shown, at once or in a third of a second ----
function draw(st, change = false) {
  const { o, k } = st;
  st.lay = sizes(st);
  if (k.rows.length < 2) return nothing(st);
  let d = windowOf(st);
  // A finger is reading: new readings may come, but the picture stands still under it
  if (st.read && st.shown && !change && st.shown.kind === st.kind && !st.busy) d = { from: st.shown.from, to: st.shown.to };
  st.lay = sizes(st, d);
  const p = panels(st, d), r = st.kind === "inside" ? {} : range(st, d, p), want = { ...d, ...p, ...r, kind: st.kind }, was = st.shown;
  if (st.root.dataset.wide !== undefined !== st.lay.broad) st.root.toggleAttribute("data-wide", st.lay.broad);
  st.root.toggleAttribute("data-tiny", st.lay.w < 330); st.root.toggleAttribute("data-low", !!st.o.low); st.plot.style.height = `${st.lay.h}px`; st.strip.hidden = !st.lay.strip; st.glass.style.bottom = st.lay.strip ? `${STRIP + 6}px` : 0;
  for (const svg of [st.base, st.over]) { svg.setAttribute("viewBox", `0 0 ${st.lay.w} ${st.lay.h}`); svg.setAttribute("width", st.lay.w); svg.setAttribute("height", st.lay.h); }
  cancelAnimationFrame(st.frame);
  const other = was && kindOf(was.kind) !== kindOf(st.kind), jump = !was || other || calm() || st.busy;
  const far = !jump && (Math.abs(was.from - want.from) / (want.to - want.from) > 0.02 || Math.abs(was.to - want.to) / (want.to - want.from) > 0.02 || Math.abs(was.lo - want.lo) + Math.abs(was.hi - want.hi) > (want.hi - want.lo) * 0.03 || was.food !== want.food || Math.abs(was.ahi - want.ahi) > (want.ahi - want.alo) * 0.06);
  if (!far) { show(st, want); if (other && !calm()) for (const el of [st.base, st.over]) el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260, easing: "ease-out" }); return; }
  const begin = performance.now(), numbers = Object.keys(want).filter((key) => typeof want[key] === "number" && typeof was[key] === "number");
  const step = (time) => { const f = clamp((time - begin) / QUICK, 0, 1), e = 1 - (1 - f) ** 3, mid = { ...want }; for (const key of numbers) mid[key] = was[key] + (want[key] - was[key]) * e; show(st, f < 1 ? mid : want); if (f < 1) st.frame = requestAnimationFrame(step); };
  st.frame = requestAnimationFrame(step);
}
function nothing(st) {
  st.root.toggleAttribute("data-wide", st.lay.broad); st.plot.style.height = `${st.lay.h}px`; st.shown = null; st.strip.hidden = true; st.marksEl.replaceChildren(); st.over.replaceChildren(); st.table.replaceChildren();
  st.base.setAttribute("viewBox", `0 0 ${st.lay.w} ${st.lay.h}`); st.base.setAttribute("width", st.lay.w); st.base.setAttribute("height", st.lay.h);
  st.base.innerHTML = `<text class="m" style="font-size:15px" x="${st.lay.w / 2}" y="${st.lay.h / 2}">${say("chart.begins")}</text>`; st.say.textContent = ""; readout(st);
}
function show(st, s) {
  pen = st.pen; lone = st.o.sensors < 2; COLOURS = tones(st.k.spot);
  st.shown = s;
  st.x = (t) => LEFT + ((t - s.from) / (s.to - s.from)) * st.lay.wide; st.time = (x) => s.from + ((x - LEFT) / st.lay.wide) * (s.to - s.from); st.y = (v) => s.top + ((s.hi - v) / (s.hi - s.lo)) * s.food; st.ya = (v) => (s.share ? st.y(v) : s.airTop + ((s.ahi - v) / (s.ahi - s.alo)) * s.air);
  st.boxes = []; st.ink = [];
  st.base.innerHTML = (s.kind === "inside" ? inside(st) : cook(st)) + (st.lay.strip ? overview(st) : "");
  reading(st);
}

// Text finds the free place among a few: where the fewest lines run through it and no other text stands
const tread = (st, points) => { points.forEach((p, i) => { const q = points[i - 1], n = q ? Math.min(80, Math.ceil(Math.hypot(p[0] - q[0], p[1] - q[1]) / 6)) : 1; for (let j = 1; j <= n; j++) st.ink.push(q ? [q[0] + ((p[0] - q[0]) * j) / n, q[1] + ((p[1] - q[1]) * j) / n] : p); }); };
const cost = (st, b) => st.ink.filter(([x, y]) => x > b.x - 3 && x < b.x + b.w + 3 && y > b.y && y < b.y + b.h).length + 60 * st.boxes.filter((c) => c.x < b.x + b.w + 4 && b.x < c.x + c.w + 4 && c.y < b.y + b.h && b.y < c.y + c.h).length;
// places: [x of the left edge, y of the baseline], best first. The answer is the text as SVG; bounds keep it in the plot
function place(st, text, places, style = "h", { size = 13, must = true } = {}) {
  const w = wide(text, size), s = st.shown, boxes = places.map(([x, y], i) => { const b = { x: clamp(x, LEFT + 2, st.lay.right - w - 2), y: Math.max(y, s.top + size - 6) - size, w, h: size + 4, base: Math.max(y, s.top + size - 6) }; return { b, cost: cost(st, b) + i * 0.4 }; }), best = boxes.reduce((a, b) => (b.cost < a.cost ? b : a));
  if (!must && best.cost > 6) return "";
  st.boxes.push(best.b);
  return `<text class="${style}" x="${px(best.b.x)}" y="${px(best.b.base)}"${size === 13 ? "" : ` style="font-size:${size}px"`}>${safe(text)}</text>`;
}
// Labels of the lines' ends: as near as possible to where they belong, without lying on each other
function apart(items, top, bottom) {
  let groups = items.toSorted((a, b) => a.y - b.y).map((i) => ({ list: [i] }));
  const set = (g) => { let off = 0, sum = 0, all = 0; for (const i of g.list) { sum += (i.y - i.h / 2 - off) * (i.firm ?? 1); all += i.firm ?? 1; off += i.h; } g.h = off; g.at = clamp(sum / all, top, Math.max(top, bottom - off)); };
  groups.forEach(set);
  for (let i = 0; i < groups.length - 1;) if (groups[i].at + groups[i].h > groups[i + 1].at + 0.01) { groups[i].list.push(...groups[i + 1].list); groups.splice(i + 1, 1); set(groups[i]); i = Math.max(0, i - 1); } else i++;
  for (const g of groups) { let at = g.at; for (const i of g.list) { i.to = at + i.h / 2; at += i.h; } }
  return items;
}

const line = (st, points, y) => {   // broken where nothing was heard
  let path = "", before = null; const holes = st.k.holes;
  for (const p of points) { const off = before && holes.some((g) => g[0] >= before[0] - 1 && g[1] <= p[0] + 1); path += `${before && !off ? "L" : "M"}${px(st.x(p[0]))} ${px(y(p[1]))}`; before = p; }
  return path;
};
const pointsOf = (st, column) => { const s = st.shown, r = st.k.rows, a = Math.max(0, r.findIndex((q) => q[0] >= s.from) - 2), b = r.findLastIndex((q) => q[0] <= s.to) + 3; return thin(st, r.slice(a, b).filter((q) => known(q[column])).map((q) => [q[0], q[column]])); };
// A pixel column needs no more than its first, lowest, highest and last value
function thin(st, points) {
  if (points.length < st.lay.wide) return points;
  const out = []; let col = null, some = [];
  const flush = () => { if (some.length < 5) return out.push(...some); const low = some.reduce((a, b) => (b[1] < a[1] ? b : a)), high = some.reduce((a, b) => (b[1] > a[1] ? b : a)); out.push(...[...new Set([some[0], ...(low[0] < high[0] ? [low, high] : [high, low]), some.at(-1)])]); };
  for (const p of points) { const c = Math.floor(st.x(p[0])); if (c !== col) { flush(); some = []; col = c; } some.push(p); }
  flush(); return out;
}
const stroke = (d, colour, width, more = "") => `<path d="${d}" fill="none" stroke="${colour}" stroke-width="${width}" stroke-linejoin="round" stroke-linecap="round" ${more}/>`;
const rule = (x1, y1, x2, y2, colour, width = 1, more = "") => `<line x1="${px(x1)}" y1="${px(y1)}" x2="${px(x2)}" y2="${px(y2)}" stroke="${colour}" stroke-width="${width}" ${more}/>`;
const disc = (x, y, i, hollow) => (lone ? "" : `<text class="n" x="${px(x - 9)}" y="${px(y + 4.5)}" style="fill:${hollow ? QUIET : COLOURS[i]}">${safe(say(`spot.${i}`))}</text>`);   // which sensor it is, in the colour of its line
const pill = (x, y, text, colour, dull) => { const w = wide(text, 14) + 16; return `<rect x="${px(x)}" y="${px(y - 12)}" width="${px(w)}" height="24" rx="12" fill="#262626" stroke="${colour}" stroke-width="1.5"/><text class="v e" x="${px(x + w - 8)}" y="${px(y + 5)}"${dull ? ` style="fill:${QUIET}"` : ""}>${text}</text>`; };
const beyond = (x, y, real, colour) => { const up = real < y ? 1 : -1; return stroke(`M${px(x - 4.5)} ${px(y + 2.5 * up)}L${px(x)} ${px(y - 2.5 * up)}L${px(x + 4.5)} ${px(y + 2.5 * up)}`, colour, 2); };   // this one is above or below what the panel shows
const hatch = (id, colour = "#ffffff14") => `<pattern id="${id}" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="2" height="7" fill="${colour}"/></pattern>`;

// The clock below, and faint lines up through all panels so a moment can be followed
function clocks(st, top, bottom, zero = null) {
  const s = st.shown, long = s.to - s.from, step = [60, 120, 300, 600, 900, 1200, 1800, 3600, 7200, 10800, 14400, 21600].find((q) => (st.lay.wide * q) / long >= (st.lay.small ? 58 : 76)) ?? 43200, days = zero == null && long > 36000, shift = zero ?? -offset(s.from);
  let out = "";
  for (let t = Math.ceil((s.from - shift) / step - 1e-6) * step + shift; t <= s.to; t += step) {
    const x = st.x(t), m = Math.round((t - (zero ?? 0)) / 60), night = days && Math.round(t - shift) % 86400 === 0, text = night ? weekday(t) : days ? hour(t) : zero == null ? brief(t) : m < 60 || step < 1800 ? (m && (step * st.lay.wide) / long > 56 ? say("chart.min", { m }) : `${m}`) : say("chart.h", { h: String(m / 60).replace(".5", "½") });
    if (!st.o.live && t > st.k.now + 60) break;
    out += rule(x, top, x, bottom, "#ffffff", 1, `opacity="${night ? ".22" : ".055"}"`);
    if (x < st.lay.right - wide(text) / 2 + 9) out += `<text class="m${night ? " p" : ""}" x="${px(Math.max(x, wide(text) / 2))}" y="${s.clock}">${text}</text>`;
  }
  return out;
}

function cook(st) {
  const { o, k, lay, x, y, ya } = st, s = st.shown, rest = s.kind === "rest", right = lay.right, floor = s.top + s.food, end = s.air ? s.airTop + s.air : floor, f = ahead(st), quiet = silent(st), clip = `clip-path="url(#${st.id}f)"`, clipA = `clip-path="url(#${st.id}a)"`;
  let under = `<defs><clipPath id="${st.id}f"><rect x="${LEFT}" y="${s.top - 2}" width="${lay.wide}" height="${s.food + 4}"/></clipPath><clipPath id="${st.id}a"><rect x="${LEFT}" y="${(s.airTop ?? 0) - 2}" width="${lay.wide}" height="${Math.max(0, s.air) + 4}"/></clipPath>${hatch(`${st.id}h`)}</defs>`, mid = "", top = "";

  // Grid
  const empty = !s.share && !k.past && tipsOf(st).every((i) => o.hidden.has(i)), goalY = s.goal && !empty ? y(o.goal) : null;   // without a line a scale belongs to nothing
  if (o.out && !rest && s.to > o.out) { const a = Math.max(LEFT, x(o.out)), b = Math.min(right, x(k.now)); if (b > a) for (const [t, h] of [[s.top, s.food], [s.airTop, s.air]]) if (h) under += `<rect x="${px(a)}" y="${t}" width="${px(b - a)}" height="${h}" fill="#ffffff" opacity=".045"/>`; }
  under += clocks(st, s.top, end, rest ? o.out : null);
  if (!empty) for (const [v, text] of ticks(s.lo, s.hi, s.food, 36)) under += rule(LEFT, y(v), right, y(v), "#ffffff", 1, `opacity=".1"`) + `<text class="e" x="${LEFT - 7}" y="${px(y(v) + 4.5)}">${text}</text>`;
  if (s.air) for (const [v, text] of ticks(s.alo, s.ahi, s.air, 20)) under += rule(LEFT, ya(v), right, ya(v), "#ffffff", 1, `opacity=".1"`) + `<text class="e" x="${LEFT - 7}" y="${px(ya(v) + 4.5)}">${text}</text>`;
  if (s.air > 20) under += `<text x="0" y="${px(s.airTop - 8)}" style="fill:${AIR};font-weight:650">${say("air")}</text>`;

  // Where nothing was heard, there is nothing
  const mute = [...k.holes, ...(quiet ? [[k.last, k.now]] : [])].filter((g) => g[1] > s.from && g[0] < s.to);
  for (const [a, b] of mute) {
    const l = Math.max(LEFT, x(a)) + 1, r = Math.min(right, x(b)) - 1;
    if (r - l < 3) continue;
    for (const [t, h] of [[s.top, s.food], [s.airTop, s.air]]) if (h) under += `<rect x="${px(l)}" y="${t}" width="${px(r - l)}" height="${h}" fill="url(#${st.id}h)"/>`;
  }

  // The earlier cook
  if (k.past && !rest) {
    const old = k.past.filter((p, i) => (k.past[i + 1]?.[0] ?? p[0]) >= s.from && (k.past[i - 1]?.[0] ?? p[0]) <= s.to);
    if (old.length > 1) { mid += stroke(old.map((p, i) => `${i ? "L" : "M"}${px(x(p[0]))} ${px(y(p[1]))}`).join(""), "#a8a8a3", 1.6, `stroke-dasharray="2 5" ${clip}`); tread(st, old.map((p) => [x(p[0]), y(p[1])])); }
  }

  // The lines, the middle last and with a dark edge, so it stays whole where others cross it
  const lines = tipsOf(st).filter((i) => !o.hidden.has(i)).map((i) => ({ i, points: pointsOf(st, 2 + i), away: k.away.has(i) && s.air > 0 })).filter((l) => l.points.length).sort((a, b) => (a.i === k.spot) - (b.i === k.spot)), air = o.hidden.has("air") ? [] : pointsOf(st, 1), heart = lines.find((l) => l.i === k.spot);
  for (const l of lines) l.to = l.away ? ya : y;
  for (const l of [...lines.filter((q) => !q.away), ...(s.share ? [{ points: air, to: y }] : [])]) tread(st, l.points.map((p) => [x(p[0]), l.to(p[1])]).filter((p) => p[0] >= LEFT && p[0] <= right));

  if (rest && heart && known(k.rest?.pulled)) {   // the rise above what it had when it came out
    const base = y(k.rest.pulled), up = [[o.out, k.rest.pulled], ...heart.points.filter((p) => p[0] >= o.out)];
    let run = []; const flush = () => { if (run.length > 1) mid += `<path d="M${px(x(run[0][0]))} ${px(base)}${run.map((p) => `L${px(x(p[0]))} ${px(Math.min(base, y(p[1])))}`).join("")}L${px(x(run.at(-1)[0]))} ${px(base)}Z" fill="${COLOURS[k.spot]}" opacity=".26" ${clip}/>`; run = []; };
    for (const p of up) { if (run.length && k.holes.some((g) => g[0] < p[0] - 30 && g[1] > run.at(-1)[0] + 30)) flush(); run.push(p); }
    flush();
    tread(st, [[LEFT, base], [right, base]]);
    mid += rule(LEFT, base, right, base, PAPER, 1.2, `stroke-dasharray="1 4" stroke-linecap="round" opacity=".75"`);
  }
  if (f && heart) mid += future(st, f, clip);
  for (const l of lines) { const d = line(st, l.points, l.to), c = l.away ? clipA : clip; mid += l === heart ? stroke(d, CARD, 7, `opacity=".85" ${c}`) + stroke(d, COLOURS[l.i], 3.6, c) : stroke(d, COLOURS[l.i], 2, c); }
  if (air.length && (s.air || s.share)) mid += stroke(line(st, air, ya), AIR, 2.2, s.share ? clip : clipA);

  if (goalY != null) { mid += rule(LEFT, goalY, right, goalY, RED, 1.8, `stroke-dasharray="7 5"`); }

  if (empty) top += `<text class="m" style="font-size:15px" x="${LEFT + lay.wide / 2}" y="${s.top + s.food / 2}">${say("chart.off")}</text>`;

  // Where each line ends: a label beside the last reading. In a window that ends just behind it there is only room for the small discs, since a label
  // that is led back over the lines would name the wrong moment
  const at = x(k.last), seen = k.last >= s.from && k.last <= s.to, lx = at + 9;
  if (seen && lx > right - ROOM + 14) {
    const tight = Math.min(lx, right - 32), ends = [...lines, ...(air.length ? [{ points: air, to: ya, away: !s.share }] : [])].filter((l) => l.points.at(-1)[0] >= k.last - 600).map((l) => { const p = l.points.at(-1); return { l, x: x(p[0]), at: l.to(p[1]), y: l.to(p[1]), h: l.i == null ? 8 : 20, colour: l.i == null ? AIR : COLOURS[l.i] }; });
    apart(ends.filter((e) => !e.l.away), s.top - 4, floor + 4); apart(ends.filter((e) => e.l.away), s.airTop - 3, end + 3);
    for (const e of ends) {
      const named = e.l.i != null, shows = e.l.away || (e.at > s.top - 3 && e.at < floor + 3); if (shows && named && (Math.abs(e.to - e.at) > 1 || tight - e.x > 4)) top += rule(e.x, e.at, tight + 3, e.to, e.colour, 1.3, `opacity=".8"`);
      if (shows) top += `<circle cx="${px(e.x)}" cy="${px(e.at)}" r="${e.l === heart ? 5 : 3.6}" fill="${quiet ? CARD : e.colour}" stroke="${quiet ? e.colour : CARD}" stroke-width="1.5"/>`;
      if (named) { top += disc(tight + 9, e.to, e.l.i, quiet) + (shows ? "" : beyond(tight - 8, e.to, e.at, e.colour)); st.boxes.push({ x: tight, y: e.to - 9, w: 18, h: 18 }); }
    }
  } else if (seen) {
    const last = (l) => l.points.at(-1), food = lines.filter((l) => !l.away && last(l)?.[0] >= k.last - 600), items = food.map((l) => ({ l, y: clamp(y(last(l)[1]) + (f && l === heart ? 25 : 0), s.top + 9, floor - 9), h: l === heart ? 27 : 20 }));
    if (f && heart) items.push({ y: y(last(heart)[1]) - 1, h: 13, firm: 40 });
    if (s.share && air.length) items.push({ air: true, y: y(air.at(-1)[1]), h: 27 });
    apart(items, s.top - 4, floor + 4);
    for (const i of items) {
      const p = i.air ? air.at(-1) : i.l && last(i.l), colour = i.air ? AIR : i.l && COLOURS[i.l.i]; if (!p) continue;
      const ex = x(p[0]), ey = y(p[1]), inPlot = ey > s.top - 3 && ey < floor + 3;
      if (inPlot) top += (Math.abs(i.to - ey) > 1.5 || lx - ex > 4 ? rule(ex, ey, lx + 3, i.to, colour, 1.3, `opacity=".8"`) : "") + `<circle cx="${px(ex)}" cy="${px(ey)}" r="${i.l === heart ? 5 : 3.6}" fill="${quiet ? CARD : colour}" stroke="${quiet ? colour : CARD}" stroke-width="1.5"/>`;
      if (i.air || i.l === heart) { top += pill(lx, i.to, degrees(p[1], 1), quiet ? "#6a6a66" : colour, quiet); st.boxes.push({ x: lx, y: i.to - 12, w: wide(degrees(p[1], 1), 14) + 16, h: 24 }); }
      else { top += disc(lx + 9, i.to, i.l.i, quiet) + (inPlot ? "" : beyond(lx + 38, i.to, ey, colour)); st.boxes.push({ x: lx, y: i.to - 9, w: 18, h: 18 }); }
    }
    if (s.air) {
      const outer = lines.filter((l) => l.away), some = [...(air.length ? [{ y: ya(air.at(-1)[1]), h: 26, p: air.at(-1), colour: AIR }] : []), ...outer.map((l) => ({ y: ya(last(l)[1]), h: 20, p: last(l), colour: COLOURS[l.i], i: l.i }))];
      apart(some, s.airTop - 3, end + 3);
      for (const i of some) { const ex = x(i.p[0]), ey = ya(i.p[1]); top += rule(ex, ey, lx + 3, i.to, i.colour, 1.3, `opacity=".8"`) + `<circle cx="${px(ex)}" cy="${px(ey)}" r="3.6" fill="${quiet ? CARD : i.colour}" stroke="${quiet ? i.colour : CARD}" stroke-width="1.5"/>` + (i.i == null ? pill(lx, i.to, degrees(i.p[1], 1), quiet ? "#6a6a66" : AIR, quiet) : disc(lx + 9 + (air.length && Math.abs(i.to - some[0].to) < 1 ? 70 : 0), i.to, i.i)); }
    }
  } else if (s.to < k.last) {   // a window on earlier: only which line is which
    const items = lines.filter((l) => !l.away).map((l) => { const q = l.points.findLast((p) => p[0] <= s.to); return q && { l, y: y(q[1]), h: 20 }; }).filter((i) => i && i.y > s.top - 6 && i.y < floor + 6);
    apart(items, s.top - 4, floor + 4);
    for (const i of items) { top += disc(right - 23, i.to, i.l.i); st.boxes.push({ x: right - 32, y: i.to - 9, w: 18, h: 18 }); }
  }

  // Words in the food panel, each where it is free
  if (o.out && !rest && x(o.out) > LEFT && x(o.out) < right) { under += rule(x(o.out), s.top, x(o.out), end, PAPER, 1.2, `opacity=".5"`); tread(st, [[x(o.out), s.top], [x(o.out), end]]); }
  if (f && heart) top += arrival(st, f);
  if (goalY != null) { const w = wide(aim(o.goal), 14) + 6, spots = [LEFT + 5, LEFT + lay.wide * 0.3, LEFT + lay.wide * 0.55, right - w - 4]; top += place(st, aim(o.goal), [...spots.map((q) => [q, goalY - 6]), ...spots.map((q) => [q, goalY + 16])], "h r", { size: 14 }); }
  else if (!empty && o.goal != null && !o.hidden.has("goal") && !rest && o.goal > s.hi) { const text = aim(o.goal), spots = [LEFT + 20, LEFT + lay.wide * 0.4, right - wide(text, 14) - 4]; top += place(st, text, spots.map((q) => [q, s.top + 15]), "h r", { size: 14 }); const ax = st.boxes.at(-1).x - 9, ay = st.boxes.at(-1).base; top += stroke(`M${px(ax)} ${ay}V${ay - 10}M${px(ax - 4)} ${ay - 6}L${px(ax)} ${ay - 10}L${px(ax + 4)} ${ay - 6}`, RED, 1.8); }
  if (rest && heart && known(k.rest?.pulled)) top += resting(st);
  if (!empty) for (const [a, b] of mute) { const l = Math.max(LEFT, x(a)), r = Math.min(right, x(b)); if (r - l > 66 && !(quiet && a === k.last)) top += place(st, say("not_heard"), [0.5, 0.2, 0.75, 0.93].map((q) => [(l + r) / 2 - wide(say("not_heard")) / 2, s.top + s.food * q])); }
  if (k.past && !rest && o.past.name) {   // its whole name where that is free, else only the day, but never without a name
    const old = k.past.filter((q) => q[0] > s.from && q[0] < s.to - (s.to - s.from) * 0.03 && y(q[1]) > s.top && y(q[1]) < floor), name = [o.past.name, o.past.day].join(", "), only = o.past.day;
    const spots = (text) => [0.8, 0.65, 0.95, 0.5, 0.35, 0.2].flatMap((q) => { const p = old[Math.floor((old.length - 1) * q)]; return p ? [[x(p[0]) + 2, y(p[1]) + 17], [x(p[0]) - wide(text) - 2, y(p[1]) - 8]] : []; }).filter((q) => q[0] + wide(text) < right && q[1] < floor - 4);   // it rises, so there is room below to the right and above to the left
    if (spots(name).length) top += place(st, name, spots(name), "h", { must: false }); if (!top.includes(`>${safe(name)}<`) && spots(only).length) top += place(st, only, spots(only));
  }
  return under + mid + top + rail(st, floor, s.rail);
}

// The estimate: the likely way to the target, and on both sides the same way if it gets there early or late. So the band ends in the same two moments
// that stand on the target
const way = (st, f, end) => { const last = st.k.rows.findLast((r) => known(r[2 + st.k.spot])), from = [last[0], last[2 + st.k.spot]], goal = st.o.goal; return [from, ...f.curve.filter((c) => c[0] > from[0] + 1 && c[0] < f.likely).map((c) => [from[0] + ((c[0] - from[0]) * (end - from[0])) / (f.likely - from[0]), Math.min(goal, c[1])]), [end, goal]]; };
const onWay = (points, t) => { const i = points.findIndex((p) => p[0] >= t); if (i < 1) return points.at(i)[1]; const [a, b] = [points[i - 1], points[i]]; return a[1] + ((b[1] - a[1]) * (t - a[0])) / (b[0] - a[0] || 1); };
function future(st, f, clip) {
  const { x, y, k } = st, dot = (p) => `${px(x(p[0]))} ${px(y(p[1]))}`, likely = way(st, f, f.likely), band = [...way(st, f, Math.max(f.early, k.last + 30)), ...way(st, f, f.late).reverse()];
  tread(st, likely.map((p) => [x(p[0]), y(p[1])]).filter((p) => p[0] < st.lay.right));
  return `<path d="M${band.map(dot).join("L")}Z" fill="${COLOURS[k.spot]}" opacity=".24" ${clip}/>` + (f.rough ? "" : stroke(`M${likely.map(dot).join("L")}`, COLOURS[k.spot], 2.6, `stroke-dasharray="1 6" ${clip}`));
}
function arrival(st, f) {
  const { x, y, o, k, lay } = st, s = st.shown, right = lay.right, gy = s.goal ? y(o.goal) : null;
  if (gy == null) return "";
  const a = x(f.early), b = x(f.late), words = brief(f.early) === brief(f.late) ? brief(f.late) : say("from_to", { from: brief(f.early), to: brief(f.late) }), w = wide(words) + 4, l = clamp(a, LEFT, right), r = clamp(b, LEFT, right), colour = COLOURS[k.spot];
  if (a > right - 14) { const text = place(st, words, [[right - w - 14, gy - 5], [right - w - 14, gy + 18], [right - w - 14, gy - 22], [right - w - 14, gy + 34]], "h p"), ay = st.boxes.at(-1).base - 4.5; return text + stroke(`M${right - 9} ${px(ay - 4.5)}L${right - 4} ${px(ay)}L${right - 9} ${px(ay + 4.5)}`, PAPER, 1.8); }
  if (b - x(k.now) < 34) return "";   // too near to be drawn; the line below says it
  const ends = (q, shown) => (shown ? rule(q, gy - 6, q, gy + 6, colour, 3, `stroke-linecap="round"`) : ""), likely = x(f.likely);
  return rule(l, gy, r, gy, colour, 5, `stroke-linecap="round"`) + ends(a, true) + ends(b, b <= right) + (b <= right ? "" : stroke(`M${right - 7} ${px(gy - 6)}L${right} ${px(gy)}L${right - 7} ${px(gy + 6)}`, colour, 2.6)) + (f.rough || likely > right ? "" : `<circle cx="${px(likely)}" cy="${px(gy)}" r="5.5" fill="${CARD}" stroke="${colour}" stroke-width="3"/>`) + place(st, words, [[(l + r) / 2 - w / 2, gy - 12], [right - w, gy - 12], [right - w, gy + 22], [(l + r) / 2 - w / 2, gy + 22], [right - w, gy - 30], [right - w, gy + 38]], "h p", { must: false });
}

// The rest: how far it rose, and how far it was expected to
function resting(st) {
  const { x, y, k, o, lay } = st, s = st.shown, right = lay.right, r = k.rest, base = y(r.pulled), hx = x(r.at), hy = y(r.highest), from = say("chart.out_at", { degrees: degrees(r.pulled) }), fw = wide(from) + 3; let out = place(st, from, [[right - fw, base + 17], [LEFT + 6, base + 17], [LEFT + lay.wide * 0.4, base + 17], [right - fw, base + 30], [LEFT + 6, base - 6]], "h p");
  if (r.rise > 0.4 && hy > s.top - 2) {
    const words = say(r.state === "rising" ? "chart.rise_in" : "chart.rise_at", { more: more(r.rise, 1), span: span(r.at - o.out) }), w = wide(words, 15) + 2;
    out += `<circle cx="${px(hx)}" cy="${px(hy)}" r="6" fill="none" stroke="${PAPER}" stroke-width="2"/>`;
    out += place(st, words, [[hx - w / 2, hy - 13], [hx - w - 12, hy - 8], [hx - w - 12, hy + 24], [hx - w / 2, hy + 28], [hx + 14, hy - 12], [hx - w - 30, hy - 26], [hx - w - 14, hy - 40], [hx - w / 2, hy - 40], [hx - w / 2, base + 20], [LEFT + 6, base + 20]], "h p", { size: 15, must: false });   // the readout says it too
  }
  if (k.hope) {
    const e = k.hope, ex = x(o.out + e.after), near = x(k.last) + 96, a = y(e.high), b = y(e.low), words = say("chart.expected", { what: within(e.low, e.high) }), w = wide(words);
    { const q = ex < near || ex > right - 6 ? right - 6 : ex;   // the time of the top is a guess, so it gives way to the values of now
      out += stroke(`M${px(q - 5)} ${px(a)}H${px(q)}V${px(b)}H${px(q - 5)}`, PAPER, 2.2, `opacity=".9"`); st.boxes.push({ x: q - 6, y: a, w: 8, h: b - a }); out += place(st, words, [[q - w - 10, (a + b) / 2 + 4], [q + 8, (a + b) / 2 + 4], [q - w - 10, a + 4], [q - w - 10, b + 4], [q - w + 2, a - 8], [q - w + 2, b + 17], [q - w + 2, a - 26], [q - w + 2, b + 34]], "h", { must: false }); }   // the page says it too
  }
  return out;
}

// ---- what happened, between the panels ----
function rail(st, top, height) {
  const { x, k, lay } = st, s = st.shown, y = top + height / 2; st.railY = y; st.groups = [];
  if (height < 20) { st.marksEl.replaceChildren(); return ""; }
  // Notes close together share one place. Out, the highest and the pulled probe are what the rest is about: they always stand by themselves, a little beside their moment if need be
  for (const m of k.marks) { const at = x(m.at); if (at < LEFT - 6 || at > lay.right + 1) continue; const g = st.groups.at(-1), alone = FIRM.has(m.kind); if (g && !alone && !g.alone && at - g.y < 19) { g.list.push(m); g.y = (x(g.list[0].at) + at) / 2; } else st.groups.push({ y: at, list: [m], alone }); }
  for (const g of st.groups) { g.same = g.list.every((m) => m.kind === g.list[0].kind && m.kind !== "other"); g.word = g.list.length > 1 && !g.same ? say(g.list.every((m) => m.own) ? "chart.notes" : "chart.events", { n: g.list.length }) : ""; g.h = g.word ? wide(g.word, 13) + 20 : g.list.length > 1 ? 32 : 22; }
  apart(st.groups, LEFT - 9, lay.right + 5);
  for (const g of st.groups) g.x = g.h === 32 ? g.to - 5 : g.to;
  let out = rule(LEFT, top, lay.right, top, "#ffffff", 1, `opacity=".1"`); const taken = [...(s.air > 20 ? [[0, wide(say("air"))]] : []), ...st.groups.map((g) => [g.to - g.h / 2, g.to + g.h / 2])];
  for (const g of st.groups.toSorted((a, b) => b.alone - a.alone)) {
    const m = g.list[0], [name, path, solid] = MARKS[m.kind], many = g.list.length, colour = g.list.some((q) => q.own || FIRM.has(q.kind)) ? PAPER : QUIET, word = many > 1 ? "" : m.kind === "top" && m.heard ? say("chart.top_heard") : m.kind === "other" && m.more ? m.more : say(name);
    for (const q of g.list) { const at = clamp(x(q.at), LEFT, lay.right); out += rule(at, top - 3, at, top + 3, colour, 1.5) + (many === 1 && Math.abs(at - g.x) > 3 ? rule(at, top + 3, g.x + Math.sign(at - g.x) * 4, y - 8, colour, 1.2, `opacity=".6"`) : ""); }
    out += g.word ? `<rect x="${px(g.x - g.h / 2 + 2)}" y="${px(y - 9)}" width="${px(g.h - 4)}" height="20" rx="10" fill="#333" stroke="${colour}" stroke-width="1.5"/><text class="m p" x="${px(g.x)}" y="${px(y + 5.6)}">${g.word}</text>` : `<path d="${path}" transform="translate(${px(g.x)} ${px(y + 1)}) scale(.92)" fill="${solid && m.own ? colour : "none"}" stroke="${colour}" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round"/>${many > 1 ? `<text class="p" x="${px(g.x + 10)}" y="${px(y + 5.6)}">${many}</text>` : ""}`;
    if (!word) continue;
    const w = wide(word), spot = [g.x + 13, g.x - 13 - w].find((l) => l >= 0 && l + w <= lay.right + 9 && taken.every(([a, b]) => (a < g.x && b > g.x) || l > b + 4 || l + w < a - 4));
    if (spot != null) { taken.push([spot, spot + w]); out += `<text x="${px(spot)}" y="${px(y + 5.5)}">${safe(word)}</text>`; }
  }
  return out;
}
const markWords = (m) => `${m.kind === "top" && m.heard ? say("chart.top_heard") : m.kind === "other" && m.more ? m.more : say(MARKS[m.kind][0])}${m.more && m.kind !== "other" ? `, ${m.more}` : ""}`;
function markKeys(st) {   // for the keyboard and VoiceOver; a finger meets the glass above them, which knows the marks too
  const list = st.shown?.kind === "inside" ? [] : (st.groups ?? []).flatMap((g) => g.list.map((m) => ({ m, x: g.x }))), box = st.marksEl;
  while (box.children.length > list.length) box.lastChild.remove();
  list.forEach(({ m, x }, i) => { const b = box.children[i] ?? box.appendChild(Object.assign(document.createElement("button"), { type: "button" })); b.style.left = `${px(x)}px`; b.style.top = `${px(st.railY)}px`; const name = `${markWords(m)}, ${clock(m.at)}`; if (b.ariaLabel !== name) b.ariaLabel = name; b.onclick = () => { read(st, m.at, m); hold(st); }; });
}

// ---- the whole cook, and which part of it is shown ----
function overview(st) {
  const { k, o, lay } = st, s = st.shown, f = ahead(st), all = { from: entire(st).from, to: Math.max(k.now, f ? Math.min(f.late, entire(st).to) : 0) }, top = lay.h - STRIP, x = (t) => LEFT + ((t - all.from) / (all.to - all.from)) * lay.wide, values = k.rows.map((r) => r[2 + k.spot]).filter(known); if (!values.length) return "";
  const lo = Math.min(...values), hi = Math.max(...values, lo + 15), y = (v) => top + 7 + ((hi - v) / (hi - lo)) * (STRIP - 14), a = clamp(x(s.from), LEFT, lay.right - 14), b = clamp(x(s.to), a + 14, lay.right); let d = "";
  const rows = thin({ x, lay }, k.rows.filter((r) => r[0] >= all.from && known(r[2 + k.spot])).map((r) => [r[0], r[2 + k.spot]]));
  rows.forEach((r, i) => { const q = rows[i - 1]; d += `${q && !k.holes.some((g) => g[0] >= q[0] && g[1] <= r[0]) ? "L" : "M"}${px(x(r[0]))} ${px(y(r[1]))}`; });
  st.ends = [a, b]; st.ot = (q) => all.from + ((q - LEFT) / lay.wide) * (all.to - all.from);
  return `<rect x="${LEFT}" y="${top}" width="${lay.wide}" height="${STRIP}" rx="8" fill="#0e0e0e"/><rect x="${px(a)}" y="${top}" width="${px(b - a)}" height="${STRIP}" rx="8" fill="#2c2c2c"/>${stroke(d, COLOURS[k.spot], 2)}${o.out && o.out > all.from ? rule(x(o.out), top + 6, x(o.out), top + STRIP - 6, PAPER, 1.2, `opacity=".5"`) : ""}<rect x="${px(a)}" y="${top + 1}" width="${px(b - a)}" height="${STRIP - 2}" rx="8" fill="none" stroke="${PAPER}" stroke-width="2"/>` + [a, b].map((q) => `<rect x="${px(q - 2.5)}" y="${top + 13}" width="5" height="${STRIP - 26}" rx="2.5" fill="${PAPER}"/>`).join("");
}

// ---- inside: the needle from its tip to near the surface, over time, and how it stands now ----
function inside(st) {
  const { k, o, lay, x } = st, s = st.shown, right = lay.right, top = s.top, floor = top + s.food, all = tipsOf(st), ys = all.map((i) => Math.round(floor - (i / (all.length - 1)) * s.food)), inFood = all.filter((i) => !k.away.has(i) && k.rows.some((r) => known(r[2 + i])));
  let out = `<defs>${hatch(`${st.id}h`)}<clipPath id="${st.id}m"><rect x="${LEFT}" y="${top}" width="${lay.wide}" height="${s.food}" rx="3"/></clipPath></defs><rect x="${LEFT}" y="${top}" width="${lay.wide}" height="${s.food}" rx="3" fill="#0e0e0e"/>`;
  // Columns: at most one for each pixel, new runs after a silence. A sensor that misses a few readings keeps its last value, one that stays away does not:
  // between two living neighbours their blend stands for it, at the end of the needle nothing
  const runs = [[]], keep = [null, null, null, null], met = [0, 0, 0, 0], away = Math.max(HOLE, 4 * k.step); let before = null;
  for (const r of k.rows) {
    if (r[0] < s.from - 600 || r[0] > s.to + 600) continue;
    if (before && k.holes.some((g) => g[0] >= before[0] && g[1] <= r[0])) { runs.push([]); keep.fill(null); }
    for (const i of inFood) if (known(r[2 + i])) { keep[i] = r[2 + i]; met[i] = r[0]; } else if (r[0] - met[i] > away) keep[i] = null;
    before = r; const run = runs.at(-1), q = x(r[0]);
    if (run.length && q - run.at(-1).x <= 0.9) continue;
    const v = keep.map((own, i) => { if (own != null || !inFood.includes(i)) return own; const a = [i - 1, i - 2].find((j) => keep[j] != null), b = [i + 1, i + 2].find((j) => keep[j] != null); return a == null || b == null ? null : keep[a] + ((keep[b] - keep[a]) * (i - a)) / (b - a); });
    if (v.filter((t) => t != null).length > 1) run.push({ x: q, v });
  }
  for (const run of runs) { const raw = run.map((c) => c.v); run.forEach((c, j) => { const near = raw.slice(Math.max(0, j - 3), j + 4); c.v = c.v.map((v, i) => (v == null ? null : (([sum, n]) => sum / n)(near.reduce(([sum, n], q) => (q[i] == null ? [sum, n] : [sum + q[i], n + 1]), [0, 0])))); }); }   // tenths of a degree would fray the steps
  const pairs = inFood.slice(1).map((b, i) => [inFood[i], b]), seen = runs.flat().filter((c) => c.x >= LEFT - 2 && c.x <= right + 2).flatMap((c) => inFood.map((i) => c.v[i])).filter(known), step = inCelsius() ? 5 : 10, down = (v) => Math.floor(shownOf(v) / step) * step, least = Math.max(inCelsius() ? 5 : 40, down(Math.min(...seen))), most = down(Math.max(...seen));   // the steps are round in the unit that is shown
  // Of each stretch between two sensors the part that is at least so hot, for all columns in one shape
  const part = (c, [a, b], t) => { const lo = c.v[a], hi = c.v[b], ya = ys[a], yb = ys[b]; if (lo == null || hi == null) return null; if (lo >= t && hi >= t) return [yb, ya]; if (lo < t && hi < t) return null; const cut = ya + ((yb - ya) * (t - lo)) / (hi - lo); return hi >= t ? [yb, cut] : [cut, ya]; };
  const shapes = (t) => { let d = ""; for (const run of runs) for (const pair of pairs) { let edge = []; const flush = () => { if (edge.length > 1) d += `M${edge.map((e) => `${px(e[0])} ${px(e[1])}`).join("L")}L${edge.reverse().map((e) => `${px(e[0])} ${px(e[2])}`).join("L")}Z`; edge = []; }; for (const c of run) { const p = part(c, pair, t); if (!p) { flush(); continue; } const [y2, y1] = edge.slice(-2).toReversed(); if (y1 && y2[1] === p[0] && y1[1] === p[0] && y2[2] === p[1] && y1[2] === p[1]) y2[0] = c.x; else edge.push([c.x, ...p]); } flush(); } return d; };
  s.map = inFood.length > 1; if (!s.map) return st.groups = [], st.marksEl.replaceChildren(), `<text class="m" style="font-size:15px" x="${lay.w / 2}" y="${lay.h / 2}">${say("chart.one_sensor")}</text>`;
  let map = ""; if (seen.length) for (let t = least; t <= most; t += step) map += `<path d="${shapes(t === least ? -999 : back(t))}" fill="${heat(back(t + step / 2))}"/>`;
  const outer = k.away.size > 0 && inFood.at(-1) < all.length - 1;   // the hatch lies below: it shows wherever nothing was measured
  out += `<g clip-path="url(#${st.id}m)"><rect x="${LEFT}" y="${top}" width="${lay.wide}" height="${s.food}" fill="url(#${st.id}h)"/>${map}`;
  let line = [];
  if (o.goal != null && !o.hidden.has("goal") && seen.length) {   // where the target runs through the food
    let d = ""; for (const run of runs) for (const pair of pairs) { let on = false; for (const c of run) { const [a, b] = pair, lo = c.v[a], hi = c.v[b]; if (lo != null && hi != null && (lo < o.goal) !== (hi < o.goal)) { const q = [c.x, ys[a] + ((ys[b] - ys[a]) * (o.goal - lo)) / (hi - lo)]; line.push(q); d += `${on ? "L" : "M"}${px(q[0])} ${px(q[1])}`; on = true; } else on = false; } }
    if (d) out += stroke(d, "#0a0a0a", 5.5, `opacity=".7"`) + stroke(d, "#ffffff", 2.4, `stroke-dasharray="7 5"`);
  }
  out += "</g>";
  line = line.filter((q) => q[0] >= LEFT && q[0] <= right);
  for (const i of all.slice(1, -1)) out += rule(LEFT, ys[i], right, ys[i], "#ffffff", 1, `opacity=".16"`);
  if (outer) out += `<text class="m h" x="${LEFT + lay.wide / 2}" y="${px((top + ys[inFood.at(-1)]) / 2 + 5)}">${say("chart.in_air")}</text>`;
  if (line.length) { st.ink = line; st.boxes = []; const w = wide(aim(o.goal), 14); out += place(st, aim(o.goal), [0.7, 0.45, 0.25, 0.9, 0.08].flatMap((q) => { const p = line[Math.floor((line.length - 1) * q)]; return [[p[0] - w / 2, p[1] - 8], [p[0] - w / 2, p[1] + 20]]; }).filter((p) => p[1] > top + 13 && p[1] < floor - 4), "h r", { size: 14 }); }
  for (const g of k.holes) { const a = Math.max(LEFT, x(g[0])), b = Math.min(right, x(g[1])); if (b - a > 66) out += `<text class="m h" x="${px((a + b) / 2)}" y="${px((top + floor) / 2 + 5)}">${say("not_heard")}</text>`; }
  if (o.out && x(o.out) > LEFT && x(o.out) < right) { const q = x(o.out); out += rule(q, top - (q > LEFT + 120 ? 4 : 0), q, floor, "#ffffff", 1.6) + (q > LEFT + 120 ? `<text class="p m" x="${px(q)}" y="13">${say("chart.out")}</text>` : ""); }
  const now = k.rows.findLast((r) => r[0] <= s.to) ?? k.rows.at(-1);
  for (const i of all) out += disc(LEFT - 26, ys[i], i, k.away.has(i) || !known(now[2 + i])) + `<text class="v" x="${right + 7}" y="${ys[i] + 5}">${degrees(now[2 + i])}</text>`;
  out += `<text x="${LEFT}" y="13">${say("chart.surface")}</text>`;
  s.clock = floor + 17; out += clocks(st, floor, floor, null);
  // What the colours mean
  const ly = s.legend, first = Math.min(least, 20 * step), count = Math.max(1, (most - first) / step + 1), room = lay.w - LEFT, size = Math.min(26, room / count);
  if (seen.length) for (let i = 0; i < count; i++) { const t = first + i * step; out += `<rect x="${px(LEFT + i * size)}" y="${ly}" width="${px(size - 1)}" height="11" fill="${heat(back(t + step / 2))}"/>`; if (i && (t / step) % (size * 2 < 36 ? (size * 4 < 38 ? 6 : 4) : 2) === 0) out += `<text class="m" x="${px(LEFT + i * size - 0.5)}" y="${ly + 25}">${degrees(back(t))}</text>`; }
  st.groups = []; st.marksEl.replaceChildren();
  return out;
}
// The four sensors at one moment against an earlier one. It belongs to the read moment, so it is drawn with it
function profile(st, row) {
  const { k, o, lay } = st, s = st.shown, top = s.low, h = s.lowH, now = row ?? k.rests, out = o.out && now[0] > o.out + 60, then = out ? k.rows.findLast((r) => r[0] <= o.out) : k.rows.findLast((r) => r[0] <= now[0] - 1800), usable = then && !(then === now) ? then : null;
  const all = tipsOf(st), ids = all.filter((i) => known(now[2 + i]) && (!k.away.has(i) || out)), values = [...ids.map((i) => now[2 + i]), ...(usable ? ids.map((i) => usable[2 + i]).filter(known) : [])]; if (!values.length) return "";
  const [lo, hi] = fit(values, h, { above: 26, below: 12 }), x = (i) => LEFT + 22 + (i / (all.length - 1)) * (lay.w - LEFT - 48), y = (v) => top + ((hi - v) / (hi - lo)) * h; let svg = "";
  const word = usable ? (out ? say("chart.when_out") : say("chart.before", { span: span(now[0] - usable[0]) })) : "", here = row && now !== k.rows.at(-1) ? clock(now[0]) : !o.live ? say(now === k.rows.at(-1) ? "chart.at_end" : "highest") : say(silent(st) ? "chart.last_heard" : "now");
  svg += rule(LEFT, top - 19, LEFT + 20, top - 19, PAPER, 3, `stroke-linecap="round"`) + `<text class="p" x="${LEFT + 27}" y="${top - 14.5}">${here}</text>`;
  if (usable) { const a = LEFT + 27 + wide(here) + 18; svg += rule(a, top - 19, a + 20, top - 19, QUIET, 2, `stroke-dasharray="3 4"`) + `<text x="${px(a + 27)}" y="${top - 14.5}">${word}</text>`; }
  for (const [v, text] of ticks(lo, hi, h, 34)) svg += rule(LEFT, y(v), lay.w - 4, y(v), "#ffffff", 1, `opacity=".1"`) + `<text class="e" x="${LEFT - 7}" y="${px(y(v) + 4.5)}">${text}</text>`;
  const goal = o.goal != null && !o.hidden.has("goal") && o.goal > lo && o.goal < hi ? y(o.goal) : null;
  if (goal != null) svg += rule(LEFT, goal, lay.w - 4, goal, RED, 1.8, `stroke-dasharray="7 5"`) + (LEFT + 72 + wide(here) + (usable ? wide(word) : -27) < lay.w - 36 - wide(aim(o.goal)) ? rule(lay.w - 31 - wide(aim(o.goal)), top - 19, lay.w - 12 - wide(aim(o.goal)), top - 19, RED, 1.8, `stroke-dasharray="7 5"`) : "") + `<text class="r e" x="${lay.w - 4}" y="${top - 14.5}">${aim(o.goal)}</text>`;
  const path = (r, list) => `M${list.map((i) => `${px(x(i))} ${px(y(r[2 + i]))}`).join("L")}`;
  if (usable) { const old = ids.filter((i) => known(usable[2 + i])); svg += stroke(path(usable, old), QUIET, 2, `stroke-dasharray="3 5"`) + old.map((i) => `<circle cx="${px(x(i))}" cy="${px(y(usable[2 + i]))}" r="4.5" fill="${CARD}" stroke="${QUIET}" stroke-width="2"/>`).join(""); }
  svg += stroke(path(now, ids), CARD, 7) + stroke(path(now, ids), PAPER, 3);
  const fine = usable && ids.every((i) => !known(usable[2 + i]) || Math.abs(now[2 + i] - usable[2 + i]) < 10) ? 1 : 0;
  for (const i of ids) {   // the value above its dot, or below or just over the target's line if that runs through it
    const was = usable && known(usable[2 + i]) ? usable[2 + i] : null, change = was == null ? null : now[2 + i] - was, dot = y(now[2 + i]), old = was == null ? null : y(was);
    const free = (base) => base > top && base < top + h + 3 && (goal == null || goal < base - 15 || goal > base + 4) && (old == null || old < base - 17 || old > base + 6), spots = [dot - 14, dot + 25, old == null ? dot - 14 : Math.min(dot, old + 4) - 14, goal == null ? dot - 14 : Math.min(goal - 6, dot - 14)], base = spots.find(free) ?? dot - 14;
    svg += `<circle cx="${px(x(i))}" cy="${px(dot)}" r="5.5" fill="${COLOURS[i]}" stroke="${CARD}" stroke-width="2"/><text class="m" x="${px(x(i))}" y="${top + h + 35}" style="fill:${COLOURS[i]}">${safe(say(`spot.${i}`))}</text><text class="v m h" x="${px(x(i))}" y="${px(base)}">${degrees(now[2 + i], 1)}</text>` + (change == null ? "" : `<text class="m p" x="${px(x(i))}" y="${top + h + 17}">${more(change, fine)}</text>`);
  }
  return svg;
}

// ---- reading a moment ----
const nearest = (rows, t) => { let a = 0, b = rows.length - 1; while (b - a > 1) { const m = (a + b) >> 1; if (rows[m][0] < t) a = m; else b = m; } return !rows.length ? null : t - rows[a][0] < rows[b][0] - t ? rows[a] : rows[b]; };
// {at, row} a reading, {at, hole} not heard, {at, ahead} still to come
function moment(st, t) {
  const { k } = st, f = ahead(st), row = nearest(k.rows, t), hole = k.holes.find((g) => t > g[0] + 60 && t < g[1] - 60);
  if (hole && Math.abs(row[0] - t) > 60) return { at: t, hole: true };
  if (t > k.last + 60) { if (f && t > k.now + 30 && st.kind !== "inside") { const at = Math.min(t, f.likely); return { at, ahead: [f.likely, f.late, Math.max(f.early, k.last + 30)].map((end) => onWay(way(st, f, end), at)) }; } if (t < k.now - 60) return { at: t, hole: true }; }
  return { at: row[0], row };
}
function read(st, t, mark = null) {
  if (!st.k.rows.length) return;
  const m = moment(st, clamp(t, st.k.start, Math.max(st.k.now, ahead(st)?.likely ?? 0))), old = st.read;
  st.read = { ...m, mark, now: st.o.live && m.row === st.k.rows.at(-1) && !mark };
  clearTimeout(st.later);
  reading(st);
  if (!old || old.at !== m.at || !!old.row !== !!m.row) tell(st);
}
const tell = ({ o, read: m }) => o.onread?.(m?.row ?? null, m?.at ?? null, m?.ahead?.[0] ?? null);
const hold = (st) => { clearTimeout(st.later); if (st.read?.now) leave(st); else st.later = setTimeout(() => leave(st), STAY); };
function leave(st, again = true) { clearTimeout(st.later); if (!st.read) return; st.read = null; tell(st); if (again) draw(st); }

function reading(st) {
  const { k, o, lay, over } = st, s = st.shown, m = st.read; let svg = "";
  if (!s) return;
  pen = st.pen; COLOURS = tones(k.spot);
  if (m) {
    const q = st.x(m.at), end = s.kind === "inside" ? s.top + s.food : s.air ? s.airTop + s.air : s.top + s.food;
    if (q >= LEFT - 1 && q <= lay.right + 1) {
      svg += rule(q, s.top, q, end, PAPER, 1.5);
      if (s.kind !== "inside" && m.row) for (const [v, c, y, r] of [...tipsOf(st).filter((i) => !o.hidden.has(i)).map((i) => [m.row[2 + i], COLOURS[i], k.away.has(i) && s.air ? st.ya : st.y, i === k.spot ? 6 : 4.5]), ...(o.hidden.has("air") ? [] : [[m.row[1], AIR, st.ya, 4.5]])]) if (known(v) && y(v) > s.top - 4 && y(v) < end + 4) svg += `<circle cx="${px(q)}" cy="${px(y(v))}" r="${r}" fill="${c}" stroke="${PAPER}" stroke-width="2"/>`;
      if (m.ahead) svg += `<circle cx="${px(q)}" cy="${px(st.y(m.ahead[0]))}" r="6" fill="${CARD}" stroke="${COLOURS[k.spot]}" stroke-width="2.5"/>`;
    }
  }
  if (s.kind === "inside" && s.map) svg += profile(st, m?.row);
  over.innerHTML = svg;
  readout(st); markKeys(st); words(st); voices(st);
}

const put = (el, text) => { if (el.textContent !== text) el.textContent = text; };
// It says as much as there is room for: first the sensors go below each other, then they are left out, then "ago", and at last the rate. While
// somebody reads on, it only becomes shorter, so that nothing jumps to and fro
function readout(st) {
  const { head } = st;
  for (let fit = st.read ? st.fit ?? 0 : 0; ; fit++) { st.fit = head.dataset.fit = fit; spell(st); if (fit > 3 || !st.read || head.scrollWidth <= head.clientWidth + 1) return; }
}
function spell(st) {
  const { k, o, cells } = st, m = st.read, row = m?.row; st.head.hidden = !m; st.root.toggleAttribute("data-reading", !!m);
  if (!m) return;
  const heart = m.ahead ? m.ahead[0] : core(row, k.spot), out = o.out && m.at >= o.out, since = st.kind === "rest" && known(k.rest?.pulled);
  const [when, time] = cells.time; put(when, m.hole ? say("not_heard") : m.ahead ? say("chart.later", { span: span(m.at - k.now) }) : out && (st.kind === "rest" || !o.live) ? say("chart.span_out", { span: span(m.at - o.out) }) : o.live ? (st.fit > 2 && k.now - m.at >= 60 ? span : ago)(k.now - m.at) : say("chart.span_in", { span: span(m.at - (k.began ?? k.start)) })); put(time, clock(m.at)); when.className = m.hole ? "old" : "";
  const [a, b] = cells.middle; put(a, say(m.ahead ? "chart.expects.short" : "middle")); put(b, degrees(heart, m.ahead ? 0 : 1));
  const [c, d] = cells.air; put(c, say("air")); put(d, degrees(row?.[1]));
  const [e, f] = cells.rate; put(e, say(since ? "chart.since_out" : "in_10")); put(f, more(!row ? null : since ? (known(heart) ? heart - k.rest.pulled : null) : rate(k.rows, k.spot, m.at), 1));
  st.dots.forEach((el, i) => { el.hidden = i >= o.sensors || o.hidden.has(i) || i === k.spot; el.style.setProperty("--c", COLOURS[i]); put(el.children[0], say(`spot.${i}`)); put(el.children[1], degrees(row?.[2 + i], 1)); });
  put(st.nowKey, say(o.live ? "chart.now" : k.rests === k.rows.at(-1) ? "chart.end" : "chart.to_top"));
}

// One line below the plot: what the chart says, for whoever does not want to read it
function words(st) {
  const { k, o } = st, m = st.read, f = ahead(st); let text = "";
  if (m?.mark) text = k.began && m.mark.at > k.began + 30 && m.mark.kind !== "top" ? say("chart.mark_in", { mark: markWords(m.mark), clock: clock(m.mark.at), span: span(m.mark.at - k.began) }) : `${markWords(m.mark)}, ${clock(m.mark.at)}`;
  else if (m) { const said = (o.said ?? []).findLast((s) => s[0] <= m.at + 60), near = k.marks.find((q) => Math.abs(q.at - m.at) < 45); text = m.hole ? say("chart.not_here") : m.ahead ? (f && m.at >= f.early ? say("chart.goal_when", { goal: aim(o.goal), when: between(f.early, f.late) }) : say("chart.within", { low: degrees(m.ahead[1]), high: degrees(m.ahead[2]) })) : near ? markWords(near) : said && !o.out && said[1] > m.at ? say("chart.then", { clock: clock(said[1]) }) : ""; const old = k.past && st.kind !== "rest" && st.kind !== "inside" ? then(k.past, m.at) : null; if (old != null) text += `${text ? `${text.endsWith(".") ? "" : "."} ` : ""}${say("chart.last_here", { degrees: degrees(old) })}`; }
  else if (o.docked || silent(st)) text = say(o.docked ? "chart.docked" : "chart.quiet", { clock: clock(k.last) });
  else if (st.kind === "inside") { const e = edge(k.rows, k.spot, { out: o.out }); text = e ? say(e.more < 0 ? "chart.cooler" : "chart.hotter", { by: amount(Math.abs(e.more)) }) : ""; }
  else if (o.out && k.rest) { const r = k.rest; text = [say("chart.came", { degrees: degrees(r.pulled), clock: clock(o.out) }), r.state === "rising" && o.live ? say("chart.rising_still") : r.rise > 0.4 ? say(r.heardAll ? "chart.highest" : "chart.highest_heard", { degrees: degrees(r.highest), clock: clock(r.at) }) : ""].filter(Boolean).join(" "); }
  else if (f) text = `${say("chart.goal_when", { goal: aim(o.goal), when: between(f.early, f.late) })}.`;
  else if (known(k.fact)) { const t = k.rate; text = Math.abs(k.fact) < 0.5 ? (core(k.rows.at(-1), k.spot) < core(k.rows[0], k.spot) + 3 ? say("chart.cold") : say("chart.still")) : say(`chart.${k.fact > 0 ? "rises" : "falls"}${t && t !== "steady" ? `.${t}` : ""}`, { by: amount(Math.abs(k.fact), Math.abs(shownBy(k.fact)) < 9.95 ? 1 : 0) }); }
  // While a finger moves, a second line may come and go. The place for it stays, so nothing below jumps
  const grown = m ? st.say.offsetHeight : 0; st.say.style.minHeight = grown > 30 ? `${grown}px` : ""; put(st.say, text);
}
const then = (points, t) => { const i = points.findIndex((p) => p[0] >= t); return i < 1 || points[i][0] - points[i - 1][0] > 1800 ? null : onWay(points, t); };

// ---- keyboard, VoiceOver and the table ----
function voices(st) {
  const { k, o, glass, strip } = st, m = st.read, last = k.rows.at(-1), row = m ? m.row : k.rests, at = m?.at ?? row[0], told = (v) => say("say.degrees", { n: Math.round(shownOf(v)) }), s = st.shown;
  const parts = [m || !o.live ? `${clock(at)}${o.live ? `, ${at > k.now + 30 ? say("chart.later", { span: span(at - k.now) }) : ago(k.now - at)}` : ""}` : k.now - last[0] >= 60 ? say("heard", { ago: ago(k.now - last[0]) }) : say("chart.now")];
  if (m?.mark) parts.push(markWords(m.mark));
  if (m?.ahead) parts.push(say("chart.expects", { degrees: told(m.ahead[0]) })); else if (!row) parts.push(say("not_heard"));
  else { const heart = core(row, k.spot); if (known(heart)) parts.push(say("say.middle", { degrees: told(heart) })); if (known(row[1])) parts.push(say("say.air", { degrees: told(row[1]) })); for (const i of tipsOf(st)) if (i !== k.spot && known(row[2 + i])) parts.push(say("say.sensor", { n: say(`spot.${i}`), degrees: told(row[2 + i]) })); }
  const set = (el, name, v) => { if (el.getAttribute(name) !== String(v)) el.setAttribute(name, v); }, minute = (t) => Math.round((t - k.start) / 60);
  set(glass, "aria-label", say("chart.moment")); set(strip, "aria-label", say("chart.part"));
  set(glass, "aria-valuemin", 0); set(glass, "aria-valuemax", Math.max(1, minute(Math.max(k.now, ahead(st)?.likely ?? 0)))); set(glass, "aria-valuenow", clamp(minute(at), 0, 1e6)); set(glass, "aria-valuetext", parts.join(", "));
  if (st.lay.strip) { const a = entire(st); set(strip, "aria-valuemin", 0); set(strip, "aria-valuemax", 100); set(strip, "aria-valuenow", Math.round(clamp((s.from - a.from) / Math.max(1, a.to - a.from - s.to + s.from), 0, 1) * 100)); set(strip, "aria-valuetext", say("from_to", { from: clock(s.from), to: clock(Math.min(s.to, k.now)) })); }
  const key = `${st.key.split(",")[1]},${Math.floor((last[0] - k.start) / 600)},${o.out},${k.spot},${signature()}`;
  if (st.tabled === key) return;
  st.tabled = key; const all = tipsOf(st), one = all.length < 2; let html = `<caption>${say("chart.table")}</caption><tr><th>${say("table.time")}</th><th>${say("middle")}</th><th>${say("air")}</th>${one ? "" : all.map((i) => `<th>${safe(say(`spot.${i}`))}</th>`).join("")}</tr>`;
  for (let t = k.start; t <= last[0]; t += 600) { const r = nearest(k.rows, t), here = Math.abs(r[0] - t) < 300; html += `<tr><th>${clock(t)}</th>${here ? [core(r, k.spot), ...r.slice(1, one ? 2 : 2 + all.length)].map((v) => `<td>${degrees(v)}</td>`).join("") : `<td colspan="${one ? 2 : 2 + all.length}">${say("not_heard")}</td>`}</tr>`; }
  st.table.innerHTML = html;
}

// ---- fingers ----
function hands(st) {
  const { glass, strip, root } = st, at = (e) => { const b = st.plot.getBoundingClientRect(); return [((e.clientX - b.left) / b.width) * st.lay.w, ((e.clientY - b.top) / b.height) * st.lay.h]; }, ready = () => st.shown && st.k?.rows.length > 1;
  let one = null, two = null, wait = 0;
  const mark = (x, reach) => { let best = null; for (const g of st.groups ?? []) for (const m of g.list) { const d = Math.min(Math.abs(st.x(m.at) - x), g.list.length > 1 ? Infinity : Math.abs(g.x - x)); if (d <= reach && (!best || d < best.d)) best = { d, m }; } return best?.m ?? null; };
  const readAt = (x) => { const m = mark(x, 4); m ? read(st, m.at, m) : read(st, st.time(clamp(x, LEFT, st.lay.right))); };
  const tapped = (x, y) => {   // on a mark, or on several that share one place: each tap goes to the next
    const g = Math.abs(y - st.railY) < 26 && (st.groups ?? []).filter((q) => Math.abs(q.x - x) < 24).sort((a, b) => Math.abs(a.x - x) - Math.abs(b.x - x))[0];
    if (g) { const m = g.list[(g.list.indexOf(st.read?.mark) + 1) % g.list.length]; read(st, m.at, m); } else readAt(x);
  };
  const settle = () => { st.busy = false; const a = entire(st), o = st.own; if (o?.from != null && (o.to - o.from) > (a.to - a.from) * 0.97) { st.own = null; st.kind = st.kind === "rest" || st.kind === "inside" ? st.kind : "all"; st.o.onview?.(st.o.view = st.kind); } else if (o) { roomy(); st.o.onview?.(st.o.view = null); } draw(st, true); };
  // A window that ends just behind the last reading gets room for the labels
  const roomy = () => { const o = st.own; if (kindOf(st.kind) !== "inside" && o.to >= st.k.last) o.to = Math.max(o.to, st.k.now + roomFor(st, st.k.now - o.from)); };
  const zoom = (from, to) => { const a = entire(st), long = clamp(to - from, SHORT, a.to - a.from), f = held(st, from, long); st.own = { from: f, to: f + long }; st.busy = true; const was = st.shown, { strip } = st.lay; st.lay = { ...sizes(st, was), strip }; const p = Object.fromEntries(["top", "food", "rail", "air", "airTop", "clock", "foot", "share", "legend", "low", "lowH"].map((key) => [key, was[key]])), r = st.kind === "inside" ? {} : range(st, st.own, p); show(st, { ...was, ...st.own, ...(st.kind === "inside" ? {} : { lo: Math.min(was.lo, r.lo), hi: Math.max(was.hi, r.hi), alo: Math.min(was.alo, r.alo), ahi: Math.max(was.ahi, r.ahi) }) }); };

  glass.addEventListener("pointerdown", (e) => {
    if (!ready() || (e.pointerType === "mouse" && e.button)) return;
    root.toggleAttribute("data-touch", e.pointerType !== "mouse");
    st.fingers.set(e.pointerId, at(e)); try { glass.setPointerCapture(e.pointerId); } catch { /* the pointer is gone already */ }
    clearTimeout(wait);
    if (st.fingers.size === 2) { const [a, b] = [...st.fingers.values()]; cancelAnimationFrame(st.frame); if (one?.reads) leave(st, false); one = null; two = { a: st.time(a[0]), b: st.time(b[0]) }; if (Math.abs(a[0] - b[0]) < 24) two = null; return; }
    if (st.fingers.size > 2) return;
    const [x, y] = at(e); one = { id: e.pointerId, x, y, was: st.read, reads: false, moved: false };
    clearTimeout(st.later); wait = setTimeout(() => { if (one && !one.moved && Math.abs(one.y - st.railY) > 26) { one.reads = true; readAt(one.x); } }, 160);   // a finger that rests reads, one that scrolls the page does not
  });
  glass.addEventListener("pointermove", (e) => {
    if (!ready()) return;
    const p = at(e);
    if (e.pointerType === "mouse" && !e.buttons && !st.fingers.size) { if (!st.read || st.hover) { st.hover = true; readAt(p[0]); } return; }
    if (!st.fingers.has(e.pointerId)) return;
    st.fingers.set(e.pointerId, p);
    if (two && st.fingers.size === 2) { const [a, b] = [...st.fingers.values()], per = (two.b - two.a) / (b[0] - a[0]); if (Math.abs(b[0] - a[0]) < 16 || per <= 0) return; const from = two.a - (a[0] - LEFT) * per; zoom(from, from + st.lay.wide * per); return; }
    if (one?.id === e.pointerId) { if (!one.reads && Math.abs(p[0] - one.x) > 4) { one.reads = one.moved = true; clearTimeout(wait); } if (one.reads) { st.hover = false; readAt(p[0]); } }
  });
  const up = (e) => {
    if (!st.fingers.delete(e.pointerId)) return;
    clearTimeout(wait);
    if (two) { if (st.fingers.size < 2) { two = null; if (st.busy) settle(); } return; }
    if (one?.id !== e.pointerId) return;
    const o = one; one = null;
    if (e.type === "pointercancel") { if (o.reads && !o.was) leave(st); else if (o.was) { st.read = o.was; reading(st); tell(st); hold(st); } return; }   // the page scrolls
    st.hover = false; if (!o.reads) { const [x, y] = at(e), touch = e.pointerType !== "mouse"; if (touch && Math.abs(y - st.railY) >= 26 && st.kind !== "inside") return o.was ? leave(st) : undefined; tapped(x, y); } hold(st);   // a finger that only touched the chart in passing reads nothing
  };
  glass.addEventListener("pointerup", up); glass.addEventListener("pointercancel", up);
  glass.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse" && st.hover) { st.hover = false; leave(st); } });
  // Safari would zoom the page
  for (const el of [glass, strip]) { el.addEventListener("touchmove", (e) => { if (e.touches.length > 1 && e.cancelable) e.preventDefault(); }, { passive: false }); el.addEventListener("gesturestart", (e) => e.preventDefault()); }
  glass.addEventListener("wheel", (e) => { if (!e.ctrlKey || !ready()) return; e.preventDefault(); const s = st.shown, t = st.time(at(e)[0]), by = Math.exp(clamp(e.deltaY, -40, 40) * 0.012); zoom(t - (t - s.from) * by, t + (s.to - t) * by); clearTimeout(st.wheel); st.wheel = setTimeout(settle, 180); }, { passive: false });
  glass.addEventListener("keydown", (e) => {
    if (!ready()) return;
    const now = st.read?.at ?? st.k.last, by = { ArrowLeft: -60, ArrowDown: -60, ArrowRight: 60, ArrowUp: 60, PageDown: -600, PageUp: 600 }[e.key];
    if (e.key === "Escape") { if (st.read) { leave(st); e.stopPropagation(); } return; }
    if (!by && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault(); root.removeAttribute("data-touch");
    if (e.key === "End") return leave(st);
    let t = by ? now + by : st.k.start; const rows = st.k.rows, m = moment(st, t);
    if (by && m.at === now) { const i = rows.findIndex((r) => r[0] === now); t = rows[i + Math.sign(by)]?.[0] ?? t; }
    read(st, t); hold(st);
    const s = st.shown, here = st.read?.at; if (here != null && (here < s.from || here > s.to)) { const long = s.to - s.from; pan(here - long / 2, long); }
  });

  // The strip below moves the window
  const pan = (from, long = st.shown.to - st.shown.from) => { const f = held(st, from, long); st.own = f + long >= edgeOf(st, long) - 30 && st.kind !== "inside" && st.o.view != null && st.kind !== "all" ? null : { from: f, to: f + long }; draw(st, true); };
  let drag = null;
  strip.addEventListener("pointerdown", (e) => { if (!ready() || !st.ot) return; root.toggleAttribute("data-touch", e.pointerType !== "mouse"); try { strip.setPointerCapture(e.pointerId); } catch { /* gone */ } const [x] = at(e), s = st.shown, t = st.ot(x); const [l, r] = st.ends, near = Math.abs(x - l) < Math.abs(x - r) ? "from" : "to", grip = r - l > 44 && Math.min(Math.abs(x - l), Math.abs(x - r)) < 14 ? near : null;   // a handle moves its side, anything between them the whole window
    drag = { x, id: e.pointerId, grip, from: s.from, to: s.to, off: t >= s.from && t <= s.to ? t - s.from : (s.to - s.from) / 2, long: s.to - s.from, moved: false, inside: t >= s.from && t <= s.to }; });
  strip.addEventListener("pointermove", (e) => { if (drag?.id !== e.pointerId) return; const [x] = at(e); if (!drag.moved && Math.abs(x - drag.x) < 4) return; drag.moved = true; if (st.read) leave(st, false); cancelAnimationFrame(st.frame); const f = st.ot(x) - drag.off, { grip, from, to } = drag; if (grip) { const a = grip === "from" ? Math.min(st.ot(x), to - SHORT) : from, b = grip === "to" ? Math.max(st.ot(x), from + SHORT) : to; zoom(a, b); } else zoom(f, f + drag.long); });
  strip.addEventListener("pointerup", (e) => { if (drag?.id !== e.pointerId) return; const d = drag; drag = null; st.busy = false; if (!d.moved && !d.inside) { if (st.read) leave(st, false); pan(st.ot(d.x) - d.long / 2); } else if (d.moved && d.grip) settle(); else if (d.moved) pan(st.own.from, d.long); });
  strip.addEventListener("pointercancel", () => { drag = null; if (st.busy) { st.busy = false; draw(st, true); } });
  strip.addEventListener("keydown", (e) => { const long = st.shown.to - st.shown.from, by = { ArrowLeft: -0.25, ArrowDown: -0.25, ArrowRight: 0.25, ArrowUp: 0.25, PageDown: -1, PageUp: 1 }[e.key]; if (!by) return; e.preventDefault(); root.removeAttribute("data-touch"); pan(st.shown.from + by * long, long); });
}
