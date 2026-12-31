// Looks at every screen in many sizes and finds what a person would call untidy: text that runs over something else, sticks out, is cut off, or is
// hard to read, keys that overlap or are too small for a finger, and a page that can be pushed sideways.
//
//     node dev/audit.mjs                    everything, about two minutes. It ends with an error if there is something
//     node dev/audit.mjs cook reach         the screens whose names begin like this
//     node dev/audit.mjs --pictures=/tmp/a  leaves a picture of every screen in every size there, for the eyes of somebody. What was found is framed
//
// It uses the preview (dev/preview.py), so with simulated food. Needs Node 24, uv, and Google Chrome (CHROME=/path/to/chrome for another place).
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chrome, preview } from "./chrome.mjs";

const SIZES = { small: [320, 568], phone: [390, 844], large: [440, 956], lying: [844, 390], beside: [588, 390], split: [664, 900], tablet: [744, 1133], half: [956, 1148], wide: [1180, 820], desk: [1600, 950] };
// What the clock, the bar at the bottom and the rounded sides of the device take, as the app of Home Assistant says it: [top, bottom, left and right]
const EDGES = { small: [20, 0, 0], phone: [47, 34, 0], large: [62, 34, 0], lying: [0, 21, 59], beside: [0, 21, 59], split: [32, 20, 0], tablet: [32, 20, 0], half: [32, 20, 0], wide: [32, 20, 0], desk: [0, 0, 0] };
const LANGUAGES = { en: "", de: "&lang=de&units=C&clock=24" };
const ROAST = "at=100&oven=225&alert=125&past=1", SHEET = "css:[data-do=probe]";
// How somebody reads the curve: the mouse goes over it, or a finger rests on it
const READ = (part) => `const glass = find("css:.cc-glass"); glass.scrollIntoView({ block: "center" }); await wait(200); const r = glass.getBoundingClientRect(); glass.dispatchEvent(new PointerEvent("pointermove", { pointerType: "mouse", clientX: r.left + r.width * ${part}, clientY: r.top + r.height / 2, bubbles: true, composed: true })); await wait(250);`;

// name, address, what is pressed once, and what is done again in every size
const SCREENS = [
  ["cook-heating", `/cook?${ROAST}&marks=1`],
  ["cook-read-early", `/cook?${ROAST}`, "", READ(0.2)],
  ["cook-read-middle", `/cook?${ROAST}`, "", READ(0.5)],
  ["cook-read-late", `/cook?${ROAST}`, "", READ(0.93)],
  ["cook-read-long", `/cook?at=700&oven=225&alert=200&food=brisket`, "", READ(0.3)],
  ["cook-read-hot", `/cook?at=20&oven=600&alert=130&food=steak`, "", READ(0.8)],
  ["cook-inside", `/cook?${ROAST}`, `await press("css:.tabs button:last-child");`],
  ["cook-quick", `/cook?at=60&oven=225&food=other&marks=1`],
  ["cook-reached", `/cook?at=127&oven=225&alert=125`],
  ["cook-resting", `/cook?at=125&oven=225&alert=125&out=30`],
  ["cook-resting-read", `/cook?at=125&oven=225&alert=125&out=30`, "", READ(0.7)],
  ["cook-what", `/cook?at=40&oven=225&cook=0&past=1`],
  ["cook-what-read", `/cook?at=40&oven=225&cook=0`, "", READ(0.5)],
  ["cook-two", `/cook?${ROAST}&probes=2&station=lost`],
  ["cook-two-read", `/cook?${ROAST}&probes=2`, "", READ(0.5)],
  ["cook-four", `/cook?${ROAST}&probes=4`],
  ["cook-nine", `/cook?${ROAST}&probes=9`],
  ["cook-long", `/cook?at=40&oven=225&cook=0&probes=2&long=1&station=lost`],
  ["cook-missing", `/cook?${ROAST}&missing=2`],
  ["cook-one-sensor", `/cook?${ROAST}&sensors=1`, "", READ(0.5)],
  ["cook-quiet", `/cook?${ROAST}&quiet=6`],
  ["cook-docked", `/cook?${ROAST}&docked=1&station=on`],
  ["cook-idle", `/cook?idle=1&past=1`],
  ["cook-put-away", `/cook?idle=1&probes=2&docked=all&station=lost&long=1`],
  ["cook-guest", `/cook?${ROAST}&notadmin=1`],
  ["cook-target", `/cook?${ROAST}`, `await press("css:[data-do=aim], [data-do=target]");`],
  ["cook-note", `/cook?${ROAST}&marks=1`, `await press("css:[data-do=note]");`],
  ["cook-target-steak", `/cook?at=8&oven=400&food=steak`, `await press("css:[data-do=aim], [data-do=target]");`],
  ["cook-method", `/cook?${ROAST}`, `await press("css:[data-do=method]");`],
  ["cook-method-fryer", `/cook?${ROAST}`, `await press("css:[data-do=method]"); await wait(700); await press("css:[data-do=way][data-id=air-fryer]");`, `find("css:.told").scrollIntoView({ block: "end" });`],
  ["cook-method-pan", `/cook?at=8&oven=400&food=steak`, `await press("css:[data-do=method]"); await wait(700); await press("css:[data-do=way][data-id=pan]");`],
  ["cook-method-said", `/cook?${ROAST}`, `await press("css:[data-do=method]"); await wait(700); await press("css:[data-do=way][data-id=air-fryer]"); await press("css:[data-do=say]"); await wait(400);`],
  ["cook-target-thick", `/cook?at=8&oven=400&food=steak`, `await press("css:[data-do=aim], [data-do=target]"); await press("css:[data-do=thick]");`, READ(0.6)],
  ["cook-auto", `/cook?at=20&oven=300&cook=0&auto=on`],
  ["cook-past", `/cook?idle=1&past=1`, `await press("css:.past button");`],
  ["cook-past-read", `/cook?idle=1&past=1`, `await press("css:.past button");`, READ(0.6)],
  ["cook-far", `/cook?${ROAST}&probes=2`, `await press("css:[data-do=far]");`],
  ["cook-far-four", `/cook?${ROAST}&probes=4`, `await press("css:[data-do=far]");`],
  ["start-receiver", `/cook?nobody=1`],
  ["start-none", `/cook?nobody=1&radio=none`],
  ["start-thermometer", `/cook?nobody=1`, `await press("css:[data-do=step]"); await wait(6500);`],
  ["thermometers", `/cook/thermometers?at=30&oven=225&alert=125&probes=4&station=on`],
  ["thermometers-long", `/cook/thermometers?at=30&oven=225&alert=125&probes=2&station=on&long=1`],
  ["thermometers-change", `/cook/thermometers?at=30&oven=225&alert=125&probes=2`, `await press("${SHEET}");`],
  ["thermometers-remove", `/cook/thermometers?idle=1`, `await press("${SHEET}"); await press("css:[data-do=remove]");`],
  ["thermometers-add", `/cook/add?idle=1`, "await wait(6500);"],
  ["thermometers-nothing", `/cook/add?idle=1&seek=none`, "await wait(8200);"],
  ["station-found", `/cook/station?idle=1`, "await wait(800);"],
  ["station-press", `/cook/station?idle=1&press=60`, `await press("css:[data-do=pair]"); await wait(600);`],
  ["station-failed", `/cook/station?idle=1&press=1&pair=no_window`, `await press("css:[data-do=pair]"); await until(() => find("css:[data-k=failed]"));`],
  ["station-change", `/cook/thermometers?at=30&oven=225&alert=125&probes=2&station=on&long=1`, `await press("css:[data-do=base]");`],
  ["station-off", `/cook/thermometers?idle=1&probes=2&docked=all&station=lost&long=1`],
  ["station-lost", `/cook/thermometers?at=30&oven=225&alert=125&station=lost`, `await press("css:[data-do=base]");`],
  ["phones", `/cook/phones?idle=1`, "await wait(500);"],
  ["phones-gone", `/cook/phones?idle=1&phones=gone`, "await wait(500);"],
  ["reach", `/cook/reach?at=30&oven=225&alert=125&probes=2&station=on`, "await wait(500);"],
  ["reach-off", `/cook/reach?idle=1&probes=2&docked=all&station=lost`, "await wait(500);"],
  ["reach-long", `/cook/reach?at=30&oven=225&alert=125&probes=2&station=on&long=1`, "await wait(500);"],
  ["reach-near", `/cook/reach?at=30&oven=225&alert=125&probes=2`, "await wait(500);"],
  ["settings", `/cook/settings?idle=1`],
  ["card-dark", `/card?${ROAST}&probes=2&theme=dark`],
  ["card-light", `/card?${ROAST}&probes=2&theme=light`],
  ["card-long", `/card?at=40&oven=225&cook=0&probes=3&theme=light&long=1`],
];

/** Runs in the page. The answer: [{what, text, where, by, box}] for what can be seen now. */
function look() {
  const found = [], opaque = (c) => { const m = c.match(/[\d.]+/g); return m && (m.length < 4 || +m[3] > 0.6); };
  const parent = (e) => e.assignedSlot ?? e.parentElement ?? (e.getRootNode() instanceof ShadowRoot ? e.getRootNode().host : null);
  const chain = (e) => { const all = []; for (; e; e = parent(e)) all.push(e); return all; };
  const named = (e) => { const c = (e.getAttribute("class") ?? "").trim().split(/\s+/).filter(Boolean).slice(0, 2); return e.localName + c.map((x) => `.${x}`).join(""); };
  const where = (e) => chain(e).slice(0, 4).reverse().filter((x) => x.localName !== "body" && x.localName !== "html").map(named).join(" ");
  const every = function* (root) { for (const e of root.querySelectorAll("*")) { yield e; if (e.shadowRoot) yield* every(e.shadowRoot); } };
  const style = new Map(), of = (e) => style.get(e) ?? (style.set(e, getComputedStyle(e)), style.get(e));
  const scrolls = (e, way) => /auto|scroll/.test(of(e)[`overflow${way}`]) && (way === "X" ? e.scrollWidth > e.clientWidth + 1 : e.scrollHeight > e.clientHeight + 1);
  const layer = (e) => chain(e).find((x) => /fixed|sticky/.test(of(x).position) || scrolls(x, "Y") || x.matches(".foot, .bar")) ?? null;   // what scrolls goes below what stays
  const lid = (e) => chain(e).find((x) => of(x).position === "absolute" && opaque(of(x).backgroundColor));   // one that is laid over the rest hides it on purpose
  const seen = (e) => e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && !chain(e).some((x) => of(x).clipPath.startsWith("inset"));
  const all = [...every(document)].filter((e) => !["STYLE", "SCRIPT", "TITLE", "DEFS"].includes(e.tagName.toUpperCase())), open = all.filter((e) => e.matches(".sheet, .far")).filter(seen).at(-1);
  const inside = open ? all.filter((e) => chain(e).includes(open)) : all, W = innerWidth, H = innerHeight;
  const report = (what, e, text, box, by = "") => found.push({ what, text: text.replace(/\s+/g, " ").trim().slice(0, 60), where: where(e), by, box: [box.left, box.top, box.right, box.bottom].map(Math.round) });

  // Every line of text with the space that its letters take. A line is higher than its letters
  const lines = [];
  for (const e of inside) {
    const own = [...e.childNodes].filter((n) => n.nodeType === 3 && n.data.trim()); if (!own.length || !seen(e)) continue;
    const size = parseFloat(of(e).fontSize), at = document.createRange();
    for (const n of own) {
      at.selectNodeContents(n);
      for (const r of at.getClientRects()) {
        const spare = Math.max(0, (r.height - size * 0.74) / 2), box = { left: r.left, right: r.right, top: r.top + spare, bottom: r.bottom - spare };
        if (r.width > 1 && box.bottom > 0 && box.top < H) lines.push({ e, text: n.data, box, size, layer: layer(e) });
      }
    }
  }
  const within = (a, b, x = 1, y = 1) => a.left >= b.left - x && a.right <= b.right + x && a.top >= b.top - y && a.bottom <= b.bottom + y;
  for (const l of lines) {
    const { e, box, text } = l, drawing = e.closest("svg");
    let cut = false, freeX = false, freeY = false;   // what can be scrolled into view is not cut off
    for (const x of chain(e)) {
      const s = of(x), r = x.getBoundingClientRect(); if (x === document.documentElement || x === document.body || x.localName === "tspan" || x.localName === "text" || x.localName === "g") continue;
      if (s.position === "fixed") break;
      freeX ||= scrolls(x, "X"); freeY ||= scrolls(x, "Y");
      const wide = !freeX && /hidden|clip/.test(s.overflowX) && (box.left < r.left - 1 || box.right > r.right + 1), high = !freeY && /hidden|clip/.test(s.overflowY) && (box.top < r.top - 1 || box.bottom > r.bottom + 1);
      if ((wide || high) && r.width > 2 && r.bottom > 0 && r.top < H) { report(s.textOverflow === "ellipsis" || s.webkitLineClamp !== "none" ? "shortened" : "cut off", e, text, box, named(x)); cut = true; l.box = { left: Math.max(box.left, r.left), right: Math.min(box.right, r.right), top: Math.max(box.top, r.top), bottom: Math.min(box.bottom, r.bottom) }; break; }
    }
    if (!cut && !freeX && (box.left < -1 || box.right > W + 1)) report("outside of the window", e, text, box);
    if (!cut) {
      const block = chain(e).find((x) => !/^inline$|contents/.test(of(x).display)), r = block.getBoundingClientRect(), high = chain(e).some((x) => scrolls(x, "Y")) ? 1e6 : 2;   // a drawing may write beside its own edge, but not beside that of its card
      if (!drawing && !within(box, r, 1.5, 3)) report(of(block).webkitLineClamp !== "none" ? "shortened" : "sticks out", e, text, box, named(block));
      else { const frame = chain(e).find((x) => x !== document.body && x !== document.documentElement && (opaque(of(x).backgroundColor) || parseFloat(of(x).borderTopWidth) > 0) && of(x).display !== "inline"); if (frame && !within(box, frame.getBoundingClientRect(), 0.5, frame.matches(".page, .sheet") ? high : 2)) report("sticks out", e, text, box, named(frame)); }
    }
    // Something that is not see-through lies on it
    const y = (box.top + box.bottom) / 2;
    for (const x of [box.left + 2, (box.left + box.right) / 2, box.right - 2]) {
      if (x < 0 || x >= W || y < 0 || y >= H) continue;
      const pile = []; let root = document; for (;;) { const here = root.elementsFromPoint(x, y); const host = here.find((h) => h.shadowRoot && h.shadowRoot !== root && !pile.includes(h)); pile.unshift(...here.filter((h) => !pile.includes(h))); if (!host) break; root = host.shadowRoot; }
      const depth = pile.indexOf(e); if (depth < 0) continue;
      const over = pile.slice(0, depth).find((h) => !chain(h).includes(e) && !chain(e).includes(h) && (opaque(of(h).backgroundColor) || h.localName === "img") && layer(h) === l.layer && (lid(h) === lid(e) || (h === lid(h) && !h.matches(".cc-read"))));   // the line with what is read stands on the keys for the lines
      if (over) { report("covered", e, text, box, named(over)); break; }
    }
  }
  // The edges of the device: nothing below its clock or its rounded sides, and no gap below the clock either
  const edge = document.querySelector(".safe"), room = (name) => parseFloat(edge && getComputedStyle(edge).getPropertyValue(`--safe-area-${name}`)) || 0, above = room("inset-top"), beside = room("content-inset-left");
  const first = inside.filter((e) => e.matches("button, a, h1") && seen(e)).map((e) => e.getBoundingClientRect()).filter((r) => r.width && r.bottom > 0).sort((a, b) => a.top - b.top)[0];
  if (edge) for (const l of lines) {   // only what is not scrolled away
    let { left, right, top, bottom } = l.box; for (const x of chain(l.e)) if (scrolls(x, "Y") || scrolls(x, "X")) { const r = x.getBoundingClientRect(); left = Math.max(left, r.left); right = Math.min(right, r.right); top = Math.max(top, r.top); bottom = Math.min(bottom, r.bottom); }
    if (right - left > 1 && bottom - top > 1 && (top < above - 1 || left < beside - 1 || right > W - beside + 1)) report("on the edge of the device", l.e, l.text, l.box);
  }
  if (edge && !open && first && first.top > above + 40 && !all.some((e) => e.scrollTop > 0)) report("empty at the top", edge, "", { left: 0, top: above, right: W, bottom: first.top }, `${Math.round(first.top - above)} px`);
  // Two texts on one place
  for (let i = 0; i < lines.length; i++) for (let j = i + 1; j < lines.length; j++) {
    const a = lines[i], b = lines[j]; if (a.layer !== b.layer || a.e === b.e) continue;
    const w = Math.min(a.box.right, b.box.right) - Math.max(a.box.left, b.box.left), h = Math.min(a.box.bottom, b.box.bottom) - Math.max(a.box.top, b.box.top);
    if (w > 1.5 && h > 1.5) {
      if (lid(a.e) !== lid(b.e)) continue;
      report("runs into", a.e, a.text, a.box, `"${b.text.replace(/\s+/g, " ").trim().slice(0, 30)}"`);
    }
  }
  // Contrast, where the ground is one color
  const rgb = (c) => (c.match(/[\d.]+/g) ?? []).map(Number), light = ([r, g, b]) => { const f = (v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  for (const l of lines) {
    if (l.e.closest("svg") || l.e.closest("[disabled]")) continue;
    const ground = chain(l.e).find((x) => of(x).backgroundImage !== "none" || opaque(of(x).backgroundColor)); if (!ground || of(ground).backgroundImage !== "none" || !/^rgb/.test(of(l.e).color)) continue;
    const [a, b] = [light(rgb(of(l.e).color)), light(rgb(of(ground).backgroundColor))].sort((x, y) => y - x), ratio = (a + 0.05) / (b + 0.05), big = l.size >= 24 || (l.size >= 18.6 && +of(l.e).fontWeight >= 700);
    if (ratio < (big ? 3 : 4.5)) report("hard to read", l.e, l.text, l.box, `${ratio.toFixed(1)} to 1`);
  }
  // Keys
  const keys = inside.filter((e) => e.matches("button, input:not([type=checkbox]), a.key, a.way, [role=slider]") && seen(e)).filter((e) => of(e).pointerEvents !== "none").map((e) => ({ e, r: e.getBoundingClientRect(), layer: layer(e) })).filter(({ r }) => r.bottom > 0 && r.top < H && r.width);
  for (const { e, r } of keys) if (r.width < 36 || r.height < 36) report("small for a finger", e, e.getAttribute("aria-label") ?? e.textContent, r, `${Math.round(r.width)} x ${Math.round(r.height)}`);
  for (let i = 0; i < keys.length; i++) for (let j = i + 1; j < keys.length; j++) {
    const a = keys[i], b = keys[j]; if (a.layer !== b.layer || lid(a.e) !== lid(b.e) || a.e.role === "slider" || b.e.role === "slider" || a.e.contains(b.e) || b.e.contains(a.e)) continue;
    if (Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left) > 1.5 && Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top) > 1.5) report("key on a key", a.e, a.e.getAttribute("aria-label") ?? a.e.textContent, a.r, named(b.e));
  }
  for (const e of inside) if (e.scrollWidth > e.clientWidth + 1 && e.clientWidth && e.scrollHeight > e.clientHeight + 40 && /auto|scroll/.test(of(e).overflowX)) report("moves sideways", e, "", e.getBoundingClientRect(), `${e.scrollWidth} in ${e.clientWidth}`);
  if (document.documentElement.scrollWidth > W + 1) report("moves sideways", document.documentElement, "", { left: 0, top: 0, right: W, bottom: H }, `${document.documentElement.scrollWidth} in ${W}`);
  return found;
}
// What scrolls most on the page, to see the rest of it too
const SCROLLER = `const e = [...(function* f(r) { for (const e of r.querySelectorAll("*")) { yield e; if (e.shadowRoot) yield* f(e.shadowRoot); } })(document), document.scrollingElement].filter((e) => e.scrollHeight > e.clientHeight + 8 && (e === document.scrollingElement || /auto|scroll/.test(getComputedStyle(e).overflowY)) && e.checkVisibility()); const box = e.filter((x) => x.closest(".sheet, .far")).at(-1) ?? e.sort((a, b) => b.scrollHeight - a.scrollHeight)[0];`;

const wants = process.argv.slice(2).filter((a) => !a.startsWith("--")), folder = process.argv.find((a) => a.startsWith("--pictures="))?.slice(11);
const jobs = SCREENS.filter(([name]) => !wants.length || wants.some((w) => name.startsWith(w))).flatMap((s) => Object.keys(LANGUAGES).map((l) => [...s.slice(0, 2), s[2] ?? "", s[3] ?? "", l]));
const all = new Map(), broken = []; let looks = 0;
if (folder) mkdirSync(folder, { recursive: true });
const at = await preview(), browser = await chrome();
try {
  await Promise.all(Array.from({ length: 14 }, async () => {
    for (let job; (job = jobs.shift());) {
      const [name, path, once, again, language] = job;
      const begin = Date.now();
      try { await audit(name, path, once, again, language); } catch (error) { broken.push(`${name} ${language}: ${error.message.slice(0, 200)}`); }
      if (process.env.TIMES) console.error(`${Math.round((Date.now() - begin) / 1000)} s  ${name} ${language}`);
    }
  }));
} finally { await browser.close(); at.close(); }

async function audit(name, path, once, again, language) {
  const page = await browser.open(`${at.url}${path}${LANGUAGES[language]}&whole=1&safe=1&still=1&clean=1`, { width: 390, height: 844, scale: 1 });
  try {
    if (once) await page.run(once);
    for (const [size, [width, height]] of Object.entries(SIZES)) {
      await page.tell("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
      const [above, below, beside] = EDGES[size];
      await page.run(`const edge = document.querySelector(".safe"); if (edge) for (const [name, px] of Object.entries({ "inset-top": ${above}, "inset-bottom": ${below}, "inset-left": ${beside}, "inset-right": ${beside}, "content-inset-left": ${beside}, "content-inset-right": ${beside} })) edge.style.setProperty("--safe-area-" + name, px + "px"); await wait(320); ${SCROLLER} if (box) box.scrollTop = 0; await wait(60);`);
      for (let step = 0; step < 12; step++) {
        if (again) await page.run(again);
        const found = await page.run(`return (${look})();`); looks++;
        for (const f of found.filter((f) => f.what !== "shortened" || !path.includes("long=1"))) {   // the longest names may end in three dots
          const key = [f.what, f.where, f.by.replace(/\d+/g, "#"), name].join("|"), one = all.get(key) ?? { ...f, name, sizes: new Set(), language };
          one.sizes.add(`${size} ${language}`); all.set(key, one);
        }
        if (folder) {
          if (found.length) await page.run(`document.querySelector("#frames")?.remove(); const f = Object.assign(document.createElement("div"), { id: "frames" }); f.style.cssText = "position:fixed;inset:0;z-index:99999;pointer-events:none"; f.innerHTML = ${JSON.stringify(found.filter((f) => f.what !== "small for a finger").map(({ box: [l, t, r, b] }) => `<i style="position:absolute;left:${l - 3}px;top:${t - 3}px;width:${r - l + 6}px;height:${b - t + 6}px;border:2px solid #0f0;box-sizing:border-box"></i>`).join(""))}; document.body.append(f);`);
          writeFileSync(join(folder, `${name}.${language}.${size}.${step}.png`), await page.see());
          await page.run(`document.querySelector("#frames")?.remove();`);
        }
        if (again || await page.run(`${SCROLLER} if (!box) return true; const was = box.scrollTop; box.scrollTop += box.clientHeight * 0.8; await wait(120); return box.scrollTop - was < 4;`)) break;
      }
    }
  } finally { await page.close(); }
}

const by = Object.groupBy([...all.values()], (f) => f.what);
for (const [what, some] of Object.entries(by)) {
  console.log(`\n${what} (${some.length})`);
  for (const f of some) console.log(`  ${f.name}: "${f.text}" in ${f.where}${f.by ? `, ${f.by}` : ""}  [${[...f.sizes].join(", ")}]`);
}
if (broken.length) console.log(`\nnot looked at:\n  ${broken.join("\n  ")}`);
console.log(`\n${all.size} findings in ${looks} looks`);
process.exit(all.size || broken.length ? 1 : 0);
