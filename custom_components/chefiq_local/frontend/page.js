// The page of Chef iQ (local): what is cooking, as Home Assistant's panel <chefiq-page>.
//
// One photo of the food, cut open where the probe sits, with the measured numbers standing on the needle; above it the temperature that a chef
// reads from across the kitchen, below it the curves. Reading back in the curves takes the photo along. Everything comes from the integration over
// Home Assistant's own connection (docs/developers says what the two tell each other). manage.js has the screens for thermometers, phones, reach and
// settings, food.js draws the photos, chart.js the curves, numbers.js knows every derived number and words.js every word.
//
// The files are served from a folder whose name changes with their content, so a browser may keep them for ever.
import { AIR, chart, differs, tones } from "./chart.js";
import { ASPECT, NEEDLE, albedo, free, idle, lined, picture } from "./food.js";
import { manage } from "./manage.js";
import { agree, air15, core, dips, edge, hope, middle, oven, rate, restState, sensors, trend, versus, whole } from "./numbers.js";
import { badge, drawn, esc, icon, shape, stageOf } from "./parts.js";
import { hand, table } from "./table.js";
import { QUIET, RECENT, ago, ahead, between, by, clock, day, degrees, food, goal, inCelsius, inside, language, mark, more, pace, percent, range, shown, shownBy, signature, span, spans, speak, spoken, t, told, vague } from "./words.js";
import { styles } from "./styles.js";

const PREFIX = "chefiq_local/";
const UNDO_MS = 10000;      // how long the way back is shown
const GREASY_MS = 600;      // a second touch this soon after a press is the same wet finger
const OLD = 60;   // seconds without a reading until the page says so. After QUIET the number no longer counts
const SLOW_MS = 5000;       // an answer that takes longer may never come
const SILENT_MS = 20000;    // the server speaks every 5 seconds. After this long without a word the connection is gone, whatever it says itself
const NEW_MS = 600;         // a panel that just opened takes no presses: the finger that opened it may still tap
const HOTTEST = 205;        // °F, as in kitchen.py: the middle does not get hotter than that while it rests
const FRESH = 3 * 86400;    // seconds: so long it is asked how a cook turned out
const ROOM_TEMPERATURE = [60, 88];   // °F. A probe whose tip and end are both in there lies on the counter
const MOST = 30;            // °F, like in kitchen.py: what it may rise while it rests, at most
const THICK = [0.5, 0.75, 1, 1.25, 1.5, 2];   // inches
const CARVED = /^(beef-roast|steak|brisket|turkey|chicken|pork-loin|pulled-pork|ham|lamb)$/;
const KINDS = ["turned", "basted", "wrapped", "off_heat", "on_heat", "heat"], VERDICTS = ["under", "right", "over"];
const imagined = (v) => [0, 3, 10, 26].map((d) => v + d);   // the sensors in food that is v in the middle

const face = new FontFace("Commissioner", `url(${new URL("./fonts/commissioner.woff2", import.meta.url)})`, { weight: "300 800", display: "swap" });
face.load().then((loaded) => document.fonts.add(loaded), () => {});   // without it the page uses Home Assistant's own font

const word = (stage) => t(`stage.${stage}`);
const whole1 = (v) => inside(Math.round(shown(v)));   // a whole degree of the unit that is shown
const plain = (html) => html.replace(/<[^>]*>/g, "").length;
const big = (v) => (v == null ? "–" : `${degrees(v).slice(0, -1)}<i>°</i>`);

// ---- changing the page where it stands ----
// Nothing is thrown away while it is still wanted, so a tap never loses its key, a photo never blinks and the focus stays. A key is known by what it
// does. The one under a finger (held) waits until the finger is up, everything else goes on. What has data-host is drawn by another module.
const known = (el) => (el.nodeType !== 1 ? null : el.dataset.k ?? (el.dataset.do ? `${el.dataset.do} ${el.dataset.id ?? ""} ${el.dataset.on ?? ""}` : null));
const drop = (el) => { if (el.nodeType === 1) for (const host of el.dataset.host === "picture" || el.dataset.host === "idle" ? [el] : el.querySelectorAll("[data-host=picture], [data-host=idle]")) free(host); el.remove(); };
function patch(old, fresh, held) {
  let at = old.firstChild;
  for (const next of [...fresh.childNodes]) {
    const key = known(next);
    let node = key ? [...old.children].find((n) => known(n) === key && n.nodeName === next.nodeName) : at;
    if (!key) while (node && (node.nodeName !== next.nodeName || known(node))) node = node.nextSibling;
    if (!node) { old.insertBefore(next, at); continue; }
    if (node === at) at = at.nextSibling; else old.insertBefore(node, at);
    if (node === held) continue;
    if (node.nodeType !== 1) { if (node.data !== next.data) node.data = next.data; continue; }
    const host = node.dataset.host;
    for (const { name } of [...node.attributes]) if (!next.hasAttribute(name) && (!host || name.startsWith("data-"))) node.removeAttribute(name);
    for (const { name, value } of next.attributes) if ((!host || name.startsWith("data-")) && node.getAttribute(name) !== value) node.setAttribute(name, value);
    if (!host) patch(node, next, held);
  }
  while (at) { const gone = at; at = at.nextSibling; if (!held || !gone.contains(held)) drop(gone); }
}

// The seconds in the heat: the times beside it that were noted do not count
const heated = (c, now) => { let sum = now - c.began, off = null; for (const m of (c.marks ?? []).toSorted((a, b) => a.at - b.at)) { if (m.kind === "off_heat") off ??= m.at; else if (m.kind === "on_heat" && off != null) { sum -= m.at - off; off = null; } } return Math.max(0, sum); };
class ChefiqPage extends manage(HTMLElement) {
  trails = {}; foods = []; phones = []; past = []; stations = []; probes = null; cooks = {}; stages = {}; skew = 0;
  open = null; bar = null; views = {}; read = {}; dark = new Set(["past", "others"]); shown = null;

  // What Home Assistant gives a panel. hass comes with every state that changes anywhere, so it must cost nothing
  set hass(hass) { const other = hass.locale !== this.home?.locale; this.home = hass; if (!this.page) this.build(); if (other) this.speak(); this.follow(); }
  set narrow(narrow) { this.slim = narrow; this.draw(); }
  set route(route) { this.way = route; this.moved(); }
  set panel(panel) { this.whole = !!panel?.config?._panel_custom?.handle_safe_area; this.draw(); }   // whole: the screen's edges are ours too, else Home Assistant keeps them free

  connectedCallback() {
    this.added = Date.now() - SILENT_MS + 3000; if (this.home) { this.follow(); this.draw(); }   // Home Assistant puts the same page back: the first word may take a moment
    this.ticking = setInterval(() => this.tick(), 5000); if (this.page) this.watch.observe(this.page); this.seen = () => { if (document.visibilityState === "visible") { this.tick(); this.wake(); } }; document.addEventListener("visibilitychange", this.seen);
  }
  disconnectedCallback() { clearInterval(this.ticking); clearTimeout(this.again); document.removeEventListener("visibilitychange", this.seen); this.watch?.disconnect(); this.leave(); this.sleep(); }

  // The words of the user's language, in the unit of the house. Nothing is written before they are there
  async speak() { const said = await speak(this.home.locale, this.home.config?.time_zone, this.menu?.units); if (said !== this.spoke) { this.spoke = said; for (const el of [this.page, this.screen]) if (el) el.lang = language(); this.draw(); } }

  // ---- the connection ----
  // It outlives a restart of Home Assistant, but what was subscribed on it does not, so there is nothing to stop then
  follow() {
    const { connection } = this.home; if (!this.isConnected || this.line === connection) return;
    this.leave(); this.line = connection; this.ready = () => { this.stop = null; this.unseek(true); this.subscribe(); }; this.broken = () => { this.away = true; this.draw(); };
    connection.addEventListener("ready", this.ready); connection.addEventListener("disconnected", this.broken); this.subscribe();
  }
  leave() { this.line?.removeEventListener("ready", this.ready); this.line?.removeEventListener("disconnected", this.broken); this.line = null; this.stop?.then((f) => f?.()); this.stop = null; this.unseek(); }
  subscribe() {
    clearTimeout(this.again); this.asked = Date.now(); this.stop?.then((f) => f?.());
    const mine = this.stop = this.line.subscribeMessage((m) => { if (this.stop === mine) this.hear(m); }, { type: `${PREFIX}subscribe` }, { resubscribe: false }).then((stop) => { if (this.stop === mine) this.trouble = null; return () => stop().catch(() => {}); },
      (error) => { if (this.stop !== mine) return; this.trouble = error?.code === "unknown_command" ? "starting" : "unreadable"; this.again = setTimeout(() => this.line && this.subscribe(), 8000); this.draw(); });
  }
  // Without a connection since when. Not before the first word, and never because of a clock that is wrong: only this device's own time counts here.
  // off: Home Assistant is there, but the integration is not running. It says so, and everything comes anew when it is back
  get lost() { return !!this.probes && (this.away || this.off || Date.now() - Math.max(this.word, this.added) > SILENT_MS); }
  time() { return (this.lost ? this.word : Date.now()) / 1000 + this.skew; }   // the server's. It stands still without a connection: then everything is as of the last word
  tick() { if (this.lost && !this.off && this.line && this.line.connected !== false && Date.now() - this.asked > SILENT_MS) this.subscribe(); this.draw(); }

  hear(m) {
    if (m.type === "away") { this.off = true; this.draw(); return; }
    if (m.type === "menu") { const old = this.menu?.version; this.menu = m; this.foods = m.foods; this.phones = m.phones; this.mine = m.mine; this.speak(); this.renew(old); }
    else if (m.type === "past") { this.past = m.past; this.finished(); }
    else if (m.type === "trail") this.trails[m.probe] = whole(m.rows);
    else if (m.type === "reading") { const rows = this.trails[m.probe] ??= []; if (m.row[0] > (rows.at(-1)?.[0] ?? 0)) this.trails[m.probe] = [...rows, m.row]; }
    else if (m.type === "now") { this.word = Date.now(); this.stations = m.stations ?? []; this.away = this.off = false; this.trouble = null; this.skew = m.time ? m.time - Date.now() / 1000 : 0; this.probes = m.probes.map((p) => (p.docked ? { ...p, air: null, tips: [null, null, null, null], core: null, rate: null } : p)); this.cooks = m.cooks; this.announce(); }
    this.draw();
  }

  // Stages are spoken when they change, readings never
  announce() {
    const news = [];
    for (const p of this.probes) {
      const c = this.cooks[p.key], stage = `${c?.id ?? ""} ${c ? this.stage(p, c) : ""}`, before = this.stages[p.key]; this.stages[p.key] = stage;
      if (before != null && before !== stage && c) news.push(this.spoken(p, c));
      if (before != null && before.split(" ")[0] !== (c?.id ?? "")) { delete this.views[p.key]; delete this.read[p.key]; }
      else if (before != null && before !== stage && /resting|reached/.test(stage + before)) delete this.views[p.key];
    }
    if (news.length) this.live.textContent = news.join(" ");
  }
  spoken(p, c) { return spoken(p, c, c && food(this.food(c.food)), this.time()); }

  // ---- what somebody pressed ----
  // more: what goes with it. bar: what is said about it, at once. The answer of the server, or false
  async ask(what, more, bar) {
    if (this.lost) { this.say(t("no_connection"), { bad: true }); return false; }
    this.greasy = Date.now(); if (bar) this.say(...bar);
    const lost = () => this.say(t("not_saved"), { bad: true, again: [what, more, bar] }), slow = setTimeout(lost, SLOW_MS);
    try {
      const done = await this.home.callWS({ type: PREFIX + what, ...more }), undo = bar?.[1]?.undo;
      if (undo?.probe) { if (done?.press) undo.press = done.press; else { delete bar[1].undo; if (this.bar?.undo === undo) { this.bar.undo = null; this.draw(); } } }   // the number of this press. Without one nothing changed
      if (this.bar?.again?.[1] === more) bar ? this.say(...bar) : this.hush(); return done ?? true;
    }
    catch (error) { const text = this.refused(error); text ? this.say(text, { bad: true }) : lost(); return false; }   // without a text the connection broke, and nobody knows whether it arrived
    finally { clearTimeout(slow); }
  }
  refused(error) { return error?.message ? told(`error.${error.code}`, error.message) : ""; }
  // What was pressed, for ten seconds with the way back, or until it is tried again. While the focus is on it, it stays
  say(text, { undo = null, bad = false, again = null, badge = "" } = {}) {
    this.bar = { text, undo, bad, again, badge, id: Date.now() }; clearTimeout(this.quieting);
    const wait = (ms) => { this.quieting = setTimeout(() => (this.root.activeElement?.closest(".bar") && Date.now() - this.bar.id < 5 * UNDO_MS ? wait(1000) : this.hush()), ms); }; if (!again) wait(undo ? UNDO_MS : bad ? 7000 : 4500);
    this.draw(); if (undo && this.keyed) this.over.querySelector(".bar .key")?.focus({ preventScroll: true });   // nobody finds it by Tab in that time
  }
  hush() { this.bar = null; this.draw(); }

  food(id) { return this.foods.find((f) => f.id === id) ?? { id, name: t("food.other"), short: t("short.other"), look: "other", marks: [], span: [80, 212] }; }
  get warm() { const now = this.time(); return (this.probes ?? []).filter((p) => this.cooks[p.key] || (p.heard && p.core != null && now - p.heard < RECENT)).sort((a, b) => a.number - b.number); }
  // A cold one that went silent with nothing on it was put away, and that is no trouble
  get active() { return this.warm.filter((p) => !this.done(p) && !this.idles(p) && (this.cooks[p.key] || !this.quiet(p) || p.core > 90 || p.air > 100)); }
  // Out of its dock, with nothing on it, and as warm as the kitchen: it waits on the counter
  idles(p) { const [low, high] = ROOM_TEMPERATURE, within = (v) => v == null || (v >= low && v <= high); return !this.cooks[p.key] && within(p.core) && p.air != null && within(p.air); }
  // The cook that was finished on this probe, while nothing else is on it. New is what it reads after a silence, what is cold, and what is in the heat and much cooler than that food was
  done(p) {
    const c = this.cooks[p.key] ? null : this.past.find((x) => x.probe === p.key); if (!c) return null;
    const rows = (this.trails[p.key] ?? []).filter((r) => r[0] > c.ended), was = core(this.old(c).at(-1));
    return rows.some((r, i) => { const v = core(r); return r[0] - (rows[i - 1]?.[0] ?? c.ended) > 600 || (v != null && (v < 60 || (r[1] >= 95 && v < was - 20))); }) ? null : c;
  }
  age(p) { return p.heard ? Math.max(0, this.time() - p.heard) : null; }
  quiet(p) { return p.docked ? false : p.quiet || !p.heard || this.age(p) > QUIET; }
  stage(p, c) { return stageOf(p, c, this.quiet(p)); }
  // The probe's readings as far as they belong to this food
  rows(p, c = this.cooks[p.key]) { const all = this.trails[p.key] ?? []; if (!c) return all; const mine = all.filter((r) => r[0] >= c.began - 60 && (!c.bare || r[0] <= c.bare)); return mine.length ? mine : all.slice(-1); }
  // The last time this food was cooked and came out
  last(c) { return this.past.find((x) => x.food === c.food && x.out && x.pulled != null && x.id !== c.id); }

  // ---- building ----
  build() {
    const root = this.root = this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${styles}</style><div class="page" style="--aspect:${ASPECT}"><div class="top"></div><div class="base"><div class="scroll" data-scroll><div class="wrap"></div></div><div class="under"></div></div><div class="over"></div><p class="hush" aria-live="polite"></p></div><div class="screen"></div>`;
    for (const [name, el] of Object.entries({ page: ".page", top: ".top", base: ".base", scroller: ".scroll", wrap: ".wrap", under: ".under", over: ".over", live: ".hush", screen: ".screen" })) this[name] = root.querySelector(el);
    root.addEventListener("pointerdown", (e) => { this.held = e.target.closest?.("[data-do]"); for (const el of [this.page, this.screen]) el.toggleAttribute("data-touch", e.pointerType === "touch"); });
    for (const end of ["pointerup", "pointercancel"]) root.addEventListener(end, () => setTimeout(() => { this.held = null; if (this.late) this.draw(); }, 60));
    root.addEventListener("click", (e) => { const key = e.target.closest("[data-do]"); if (key) { if (key.href && !e.ctrlKey && !e.metaKey) e.preventDefault(); this.held = null; this.keyed = e.detail === 0; this.press(key.dataset); } });   // keyed: by keyboard or screen reader
    root.addEventListener("input", (e) => { if (e.target.type === "range") { const o = this.open, of = o.is === "method" ? "heat" : "at"; if (Date.now() - (this.opened ?? 0) < NEW_MS) return this.draw(e.target.value = Math.round(shown(o[of] ?? o.guess))); o[of] = inside(Number(e.target.value)); if (of === "heat") o.guess = o.heat; this.draw(); } else if (e.target.type === "color") { this.open.color = e.target.value.toLowerCase(); this.draw(); } });
    root.addEventListener("change", (e) => { if (e.target.name === "note") this.review({ note: e.target.value.trim() }); });
    root.addEventListener("keydown", (e) => { for (const el of [this.page, this.screen]) el.removeAttribute("data-touch"); if (e.key === "Escape" && this.open) this.close(); else if (e.key === "Enter" && e.target.dataset?.enter) this.press({ do: e.target.dataset.enter, id: e.target.dataset.id }); else if (e.key === "Tab" && this.open) this.around(e); });
    this.scroller.addEventListener("scroll", () => { this.busy = Date.now(); this.uncover(); const head = this.wrap.querySelector(".solo > .head"), more = this.wrap.querySelector("[data-k=more]"), past = this.scroller.scrollTop > (head ? head.offsetHeight - 30 : more ? more.offsetTop - this.scroller.offsetTop - 90 : 1e9); if (past !== this.scrolled) { this.scrolled = past; this.draw(); } }, { passive: true });
    this.watch = new ResizeObserver(([{ contentRect }]) => { const w = Math.round(contentRect.width), h = Math.round(contentRect.height); if (w !== this.w || h !== this.h) { this.w = w; this.h = h; this.draw(); } }); if (this.isConnected) this.watch.observe(this.page);
    this.draw();
  }
  // The focus goes round inside a panel
  around(e) {
    const all = [...this.root.querySelectorAll(".over button:not(:disabled), .over input, .over a, .screen button")], here = all.indexOf(this.root.activeElement), next = e.shiftKey ? here - 1 : here + 1;
    if (here < 0 || next < 0 || next >= all.length) { e.preventDefault(); all.at(e.shiftKey ? -1 : 0)?.focus(); }
  }

  draw() {
    if (!this.page || !this.w || this.spoke == null) return;
    this.late = !!this.held; const had = this.root.activeElement;
    const lay = (el, html) => { const box = document.createElement("div"); box.innerHTML = html; patch(el, box, this.held); }, o = this.open, far = o?.is === "far";
    this.wide = this.w >= 860 && this.h >= 600;
    for (const el of [this.page, this.screen]) el.classList.toggle("lost", this.lost);
    this.page.classList.toggle("whole", !!this.whole); const red = this.alarmed; if (red && !this.red && !o && Date.now() - (this.busy ?? 0) > 4000) this.scroller.scrollTo({ top: 0 });   // it has to come out: that is seen, unless somebody is reading something
    this.red = red; this.page.classList.toggle("alarm", red); this.over.classList.toggle("away", !!this.closing);
    lay(this.top, this.lost && !far ? this.gone() : "");
    lay(this.wrap, this.body()); lay(this.under, this.dock());
    lay(this.over, this.sheet() + (far ? "" : this.toast())); lay(this.screen, far ? this.far() : "");
    this.base.inert = !!o; this.page.style.setProperty("--dock", `${this.under.offsetHeight}px`);
    this.paint(); this.listen();
    const find = (what) => this.root.querySelector(what);
    if (o && this.entering && find(".close")) { this.entering = false; find(".close").focus({ preventScroll: true }); }   // a new cook's panel appears only when the server has told of it
    else if (this.arrived && !o) { this.arrived = false; if (this.keyed) (find(".head-of .round") ?? find(".name"))?.focus({ preventScroll: true }); }
    else if (had && !had.isConnected && !o) ((this.keyed && find(".bar .key")) || find(".dock .key") || find(".keys .key") || find(".name") || find(".head-of .round"))?.focus({ preventScroll: true });   // its key is gone, so the next one takes the focus
  }
  gone() { return `<div class="gone" role="alert">${shape("quiet")}<span>${t(this.off && !this.away ? "off.since" : "lost.since", { clock: clock(this.time()) })}</span></div>`; }
  toast() { const b = this.bar; return b ? `<div class="bar ${b.bad ? "bad" : ""} ${this.open && this.open.is !== "far" ? "top" : ""}" role="status" data-k="bar ${b.id}">${b.badge}<span>${esc(b.text)}</span>${b.undo ? `<button class="key" data-do="undo">${t("undo")}</button>` : b.again ? `<button class="key" data-do="again">${t("try_again")}</button>` : ""}</div>` : ""; }

  // Photos and curves are drawn by their own modules, into places that stay
  paint() {
    for (const el of this.root.querySelectorAll("[data-host=picture]")) if (el.drawn !== el.dataset.shows && el.clientWidth) { el.drawn = el.dataset.shows; picture(el, JSON.parse(el.dataset.shows)); }
    for (const el of this.root.querySelectorAll("[data-host=idle]")) if (!el.drawn && el.clientWidth) { el.drawn = true; idle(el); }
    for (const el of this.root.querySelectorAll("[data-host=chart]")) if (el.clientWidth) this.curve(el);
  }
  curve(el) {
    const { id, old } = el.dataset, c = old ? this.past.find((x) => x.id === old) : this.cooks[id], p = this.probes.find((x) => x.key === id);
    if (old && !c) return;
    const rows = old ? this.old(c) : this.trails[id] ?? [], last = !old && c ? this.last(c) : null, low = !old && this.wide && this.active.length === 1 && (!this.tall || !c), own = this.view(old ?? id, c), view = low && own === "inside" ? "all" : own, height = low ? el.clientHeight : !old && this.wide && this.active.length === 1 ? Math.round(this.h * 0.66) : this.w >= 600 && this.h < 600 ? this.scroller.clientHeight - 104 : undefined;   // no higher than what can be seen of it
    const count = old ? sensors(rows) : p.sensors ?? 4, sign = [rows.length, rows[0]?.[0], rows.at(-1)?.[0], view, [...this.dark], this.tall, el.clientWidth, height, count, signature(), c?.alert, c?.out, c?.bare, c?.forecast?.at, c?.marks?.length, JSON.stringify(c?.rest ?? 0), last?.id, this.lost, p?.docked].join();
    if (el.drawn === sign || !rows.length) return;
    chart(el, { rows, sensors: count, spot: c ? c.spot ?? null : null, target: c?.alert ?? null, forecast: old || !c || (c.forecast && vague(c.forecast)) ? null : c.forecast, out: c?.out ?? null, bare: c?.bare ?? null, began: c?.began ?? null, seen: c?.seen ?? true, pulled: c?.pulled ?? null, id: c?.id ?? id, marks: c?.marks ?? [], rest: this.slow(c) ? null : c?.rest ?? null, said: c?.said ?? [],
      gaps: old ? (c.gaps ?? []).map(([a, b]) => [c.began + a, c.began + b]) : null, now: old ? rows.at(-1)[0] : this.time(), past: last ? { rows: this.old(last), name: food(this.food(last.food)), day: day(last.began), out: last.out } : null,
      hidden: low && c ? this.hidden(c.spot ?? middle(rows), count).add("air") : this.hidden(c?.spot ?? middle(rows), count), view: view === "own" ? null : view, live: !old, docked: !old && !!p.docked, stopped: this.lost, height, low, onread: (row, time, ahead) => this.reading(old ?? id, row, time, ahead), onview: (name) => { this.views[old ?? id] = name ?? "own"; this.draw(); } });
    el.drawn = sign;
  }
  view(key, c) { return this.views[key] ?? (c?.out && !c.ended ? "rest" : "all"); }
  old(c) { return whole(c.curve).map((r) => [c.began + r[0], ...r.slice(1)]); }
  reading(key, row, time, ahead) { this.read[key] = time == null ? null : { row, time, ahead }; cancelAnimationFrame(this.painting); this.painting = requestAnimationFrame(() => { this.draw(); this.uncover(); }); }
  // On a phone the photo stays under the strip while the curves scroll by. The line with what is read then moves down, out from under it
  uncover() {
    for (const line of this.wrap.querySelectorAll(".cc-read:not([hidden])")) {
      const photo = [...this.wrap.querySelectorAll(".scene")].find((s) => getComputedStyle(s).position === "sticky"), moved = Number(line.dataset.moved ?? 0);
      const by = photo ? Math.max(0, Math.min(line.parentElement.offsetHeight - 60, Math.round(photo.getBoundingClientRect().bottom - line.getBoundingClientRect().top + moved))) : 0;
      if (by !== moved) { line.dataset.moved = by; line.style.transform = by ? `translateY(${by}px)` : ""; }
    }
  }

  // ---- the page ----
  body() {
    if (!this.probes) { const why = this.off ? "off" : this.trouble; return why ? `<div class="empty">${this.corner()}<div class="idle" data-host="idle"></div><h1>${t(`${why}.title`)}</h1><p>${t(`${why}.text`)}</p></div>` : ""; }
    const screen = this.managed(); if (screen) return screen;
    const on = this.active, rest = () => this.wanted() + this.beside() + this.earlier() + this.links();
    if (!on.length) return this.empty() + this.wanted() + this.earlier() + this.links();
    if (on.length === 1) return this.solo(on[0]) + rest();
    if (on.length === 2 && this.w >= 700) return `<div class="pair-wide" style="--n:2">${on.map((p) => this.half(p)).join("")}</div>${this.meal(on)}${rest()}`;
    const p = this.chosen(on), c = this.cooks[p.key], says = this.says(p, c);
    return `<div class="duos" style="--n:${this.w < 700 ? 1 : on.length > 4 && this.w >= 1100 ? 3 : 2}">${on.map((x) => this.duo(x)).join("")}</div>${this.meal(on)}<section class="probe chosen" data-k="more" aria-label="${esc(p.name)}"><nav class="which ${on.length > 3 ? "many" : ""}" style="--n:${on.length}" aria-label="${t("which")}">${on.map((x) => this.tab(x, x === p)).join("")}</nav>
      ${c ? this.scene(p, c) : ""}${says ? `<p class="says">${says}</p>` : ""}${this.facts(p, c)}${this.how(p, c)}${this.card(p, c)}</section>${rest()}`;
  }
  // Several dishes for one table: which one is ready first, and how long the others take after it
  meal(on) {
    const now = this.time(), all = on.map((p) => ({ p, c: this.cooks[p.key], f: this.cooks[p.key]?.forecast })).filter(({ c }) => c && !c.out && c.alert != null), due = all.filter(({ p, c }) => this.stage(p, c) === "reached"), wide = ({ f }) => f.rough || vague(f);
    const list = all.filter((x) => !due.includes(x) && x.f && x.f.late > now).sort((a, b) => wide(a) - wide(b) || a.f.likely - b.f.likely), called = ({ p }) => { const name = this.name(p, true); return `<b>${esc(name)}${on.filter((x) => this.name(x, true) === name).length > 1 ? ` (${esc(p.name)})` : ""}</b>`; };
    if (!list.length || due.length + list.length < 2 || (!due.length && wide(list[0]))) return "";
    const when = (x) => (wide(x) ? t("meal.not_before", { food: called(x), clock: clock(900 * Math.floor(x.f.early / 900)) }) : t("meal.at", { food: called(x), clock: clock(300 * Math.round(x.f.likely / 300)) }));
    return `<p class="meal" data-k="meal">${due.length ? `${t("meal.now", { list: due.map(called).join(", ") })} ` : ""}${list.length ? t(due.length ? "meal.then" : "meal.first", { list: list.map(when).join(", ") }) : ""}</p>`;
  }
  beside() { const free = this.warm.filter((p) => this.done(p) || this.idles(p)); return free.length ? `<div class="card" data-k="beside"><ul class="probes">${free.map((p) => this.spare(p)).join("")}</ul></div>` : ""; }
  chosen(on) { return on.find((x) => x.key === this.shown) ?? on[0]; }
  // While the cards are scrolled away, this says whose turn it is
  tab(p, on) {
    const c = this.cooks[p.key], stage = this.stage(p, c), says = /reached|quiet|docked/.test(stage);
    return `<button class="key ${says ? stage : ""}" data-do="which" data-id="${p.key}" aria-pressed="${on}" aria-label="${esc(`${p.name}, ${this.name(p)}, ${degrees(this.reads(p))}${says ? `, ${word(stage)}` : ""}`)}">${badge(p)}<span><strong>${degrees(this.reads(p))}</strong><span>${says ? shape(stage) + (stage === "reached" ? t(this.cooks[p.key]?.wraps ? "wrap.short" : "reached.short") : word(stage)) : esc(this.name(p, true))}</span></span></button>`;
  }
  name(p, short) { const c = this.cooks[p.key]; return !c || c.food === "other" ? p.name : food(this.food(c.food), short); }

  solo(p) {
    const c = this.cooks[p.key], asks = this.unsaid(c), stage = this.stage(p, c), strip = this.strip(p, c, true);
    return `${this.wide ? "" : strip}<section class="probe solo ${stage === "reached" ? "reached" : ""} ${this.stale(p, c)} ${asks ? "asks" : ""} ${this.tall ? "tall" : ""}" data-k="${p.key}" aria-label="${esc(this.spoken(p, c))}">${this.wide ? strip : ""}${this.head(p, c)}${asks ? "" : this.scene(p, c)}${this.facts(p, c)}${this.how(p, c)}
      ${!asks && this.still ? this.keys(p, c) : ""}${!asks ? "" : `<div class="card what" data-k="what"><h2>${t("what")}</h2>${this.dishes(p)}</div>`}${this.card(p, c)}</section>`;
  }
  // The one probe on the page has to come out: then the red goes up to the edge of the screen
  get alarmed() { const on = this.probes && !this.managing ? this.active : []; return on.length === 1 && !this.wide && this.stage(on[0], this.cooks[on[0].key]) === "reached"; }
  unsaid(c) { return !c || (c.auto && !c.out); }
  slow(c) { return !!(c && this.food(c.food).slow); }
  stale(p, c) { return (p.docked || this.quiet(p)) && !c?.bare ? "stale" : ""; }
  half(p) {
    const c = this.cooks[p.key], stage = this.stage(p, c);
    return `<section class="probe ${stage === "reached" ? "reached" : ""} ${this.stale(p, c)}" data-k="${p.key}" aria-label="${esc(this.spoken(p, c))}">${this.strip(p, c, p === this.active[0])}${this.head(p, c, this.active.some((x) => this.says(x, this.cooks[x.key])))}${c ? this.scene(p, c) : ""}${this.facts(p, c)}${c ? this.keys(p, c) : `<div class="keys">${this.asks(p)}</div>`}${this.how(p, c)}${this.card(p, c)}</section>`;
  }
  asks(p) { return `<button class="key" data-do="is" data-id="${p.key}" data-on="other">${t("quick")}</button><button class="key red" data-do="what" data-id="${p.key}">${t("choose")}</button>`; }
  // One of several on a phone: what has to be seen without scrolling, and its own keys. A tap on it opens the rest below
  duo(p) {
    const c = this.cooks[p.key], stage = this.stage(p, c);
    return `<section class="duo ${stage === "reached" ? "reached" : ""} ${this.stale(p, c)}" data-k="${p.key}" aria-label="${esc(`${p.name}, ${this.name(p)}`)}">${this.strip(p, c, p === this.active[0], true)}
      <button class="look" data-do="which" data-id="${p.key}" data-on="look" aria-label="${esc(`${this.spoken(p, c)} ${t("show_curves")}`)}">${this.temp(p, c)}${this.row(p, c, true)}</button><div class="keys" style="--cols:${c ? this.cols(c) : "1fr 1fr"}">${c ? this.main(p, c) : this.asks(p)}</div></section>`;
  }
  // The first one on the page has the way back, or the key that opens Home Assistant's side bar where that is hidden
  get drawer() { const { dockedSidebar, kioskMode, auth } = this.home; return (this.slim || dockedSidebar === "always_hidden") && !kioskMode && !auth?.external?.config?.hasSidebar; }
  // Where somebody came from who opened the page with a card or a link on a dashboard, so that the way back is where Home Assistant has it too
  get came() { const from = history.state?.from, own = this.way?.prefix || `/${this.menu?.page ?? "cook"}`; return typeof from === "string" && from !== own && !from.startsWith(`${own}/`) ? from : null; }
  drawerKey() { return this.came ? `<button class="round" data-do="leave" aria-label="${t("back")}">${icon("left")}</button>` : this.drawer ? `<button class="round" data-do="drawer" aria-label="${t("drawer")}">${icon("menu")}</button>` : ""; }
  corner() { return `<div class="corner">${this.drawerKey()}${this.menu?.manage && this.probes ? `<button class="round" data-do="go" data-id="settings" aria-label="${t("settings")}">${icon("tune")}</button>` : ""}</div>`; }
  strip(p, c, first, several) {
    const age = this.age(p), key = first ? this.drawerKey() : "", mini = this.scrolled && !this.wide && this.active.length === 1, away = age == null || this.quiet(p) || p.docked;
    // Readings come every few seconds. That is only worth a word when they do not
    const says = !away && age > OLD ? `<span class="age old">${t("heard", { ago: ago(age) })}</span>` : several && !away && p.air != null && !c?.out ? `<span class="age">${t("air")} <b>${degrees(p.air)}</b></span>` : "";
    return `<header class="strip ${key ? "back" : ""} ${this.stage(p, c) === "reached" ? "reached" : ""}" data-k="strip">${key}<button class="name" data-do="what" data-id="${p.key}" aria-label="${esc(c ? t("change_what", { probe: p.name, food: this.name(p) }) : t("say_what", { probe: p.name }))}">${badge(p)}<b>${esc(this.name(p))}</b>${icon("down", 18)}</button>
      ${mini && !(p.docked && !c?.bare) ? `<span class="mini" data-k="mini">${this.stage(p, c) === "reached" ? `<small>${t(this.cooks[p.key]?.wraps ? "wrap.short" : "reached.short")}</small> ` : ""}${degrees(this.reads(p))}</span>` : says}<button class="round" data-do="far" data-on="${p.key}" aria-label="${t("far.open")}">${icon("large", 24)}</button></header>`;
  }
  // The number that is shown. A target that is not reached does not stand there as if it was
  reads(p, c = this.cooks[p.key]) { const v = c?.bare ? c.peak : p.core; return v != null && c?.alert != null && !c.out && v < c.alert && Math.round(shown(v)) >= Math.round(shown(c.alert)) ? inside(Math.round(shown(v)) - 1) : v; }
  // What has to be done now that the target is reached: a brisket gets wrapped and goes on
  asks(c) { return c?.wraps ? t("time_to_wrap") : word("reached"); }
  temp(p, c) { const v = this.reads(p, c); return v == null && p.docked ? "" : `<div class="temp ${degrees(v ?? 0).length > 3 ? "long" : ""}">${big(v)}${c?.bare ? `<small>${t("highest")}</small>` : ""}</div>`; }
  head(p, c, even) { const says = this.says(p, c) || (even ? "&nbsp;" : ""); return `<div class="head">${this.temp(p, c)}${this.row(p, c)}${says ? `<p class="says">${says}</p>` : ""}</div>`; }

  // Left what a chef does next or waits for, right what it is measured against
  // It heats so fast that it will be warmer after resting than somebody wants: then how warm that is, or null
  misses(c, p) {
    if (!c || c.out || c.plate == null || this.slow(c)) return null;
    if (c.stage === "reached") { const top = whole1(Math.min(HOTTEST, (p?.core ?? c.alert) + c.rise)); return top > c.plate + 3 ? top : null; }
    const r = c.forecast?.rest; return r && !c.forecast.rough && r.low > c.plate + 2 ? whole1(r.likely) : null;
  }
  // Something big that rests for hours and is no longer warm enough to be kept
  kept(p, c) { if (!this.slow(c) || !(p.core < 140)) return ""; const rows = this.rows(p, c).filter((x) => x[0] >= c.out), last = rows.findLast((x) => core(x, c.spot) >= 140), since = last && rows.find((x) => x[0] > last[0]); return since ? `<em>${t("kept", { goal: goal(140), clock: clock(since[0]) })}</em>` : ""; }
  // Poultry and ground meat that rest below what the USDA names. least: how warm they get, or got
  raw(c, p) {
    const f = this.food(c.food); if (f.least == null || !/^(turkey|chicken|ground)$/.test(f.id)) return "";
    const s = restState(this.rows(p, c), c, this.time()), x = hope(c.rest, s, this.time()), top = Math.max(s?.highest ?? c.peak ?? 0, x?.high ?? 0); if (!(top > 0) || top >= f.least - 0.5 || (!x && !s)) return "";
    return `<em>${t(x ? "raw.will" : "raw.did", { goal: goal(f.least) })}</em> ${t(f.id === "ground" ? "below.ground" : "below.poultry", { goal: goal(f.least) })}`;
  }
  row(p, c, small) {
    const now = this.time(), stage = this.stage(p, c), f = c?.forecast, tag = small ? "div" : "button", press = small ? "" : `data-do="target" data-id="${p.key}"`, foods = c && this.food(c.food);
    const left = (b, sub, kind = "") => `<div class="left"><b class="${kind}" style="--l:${plain(b)}">${b}</b><span>${sub}</span></div>`, over = c?.alert != null && p.core >= c.alert, aim = c?.alert != null && goal(c.alert);
    const right = (b, sub, kind = "") => `<div class="goal"><b class="${kind}">${b}</b><span>${sub}</span></div>`, state = shape(stage) + word(stage);
    const miss = this.misses(c, p), target = c?.alert != null ? `<${tag} class="goal" ${press} aria-label="${t("target.now", { goal: aim, stage: word(stage) })}"><b>${over || stage === "reached" ? aim : t("to_goal", { goal: aim })}</b><span class="${miss != null ? "amber" : ""}">${miss != null ? t("on_plate", { goal: t("about", { what: goal(miss) }) }) : stage === "soon" && !over ? state : c.plate != null ? t("on_plate", { goal: goal(c.plate) }) : t("target")}</span></${tag}>` : c && !small ? `<${tag} class="goal" ${press}><b class="word">${t("no_target")}</b><span>${t("set_target")}</span></${tag}>` : "";
    const pacing = c && !c.out && p.rate != null && Math.abs(p.rate) < 1 && p.air > 120 && now - c.began < 2700 && p.core < 100 ? left(t("warming"), t("middle_soon"), "wide") : p.rate == null ? left(t("measuring"), t("pace_soon"), "wide") : left(pace(p.rate), t("in_10"));
    if (stage === "quiet") return `<div class="row">${left(p.heard ? ago(this.age(p)) : t("stage.quiet"), c?.out ? t("closer") : p.heard ? t("last_heard", { when: clock(p.heard) }) : t("out_of_reach"), "amber")}${c?.out ? right(t("out_for", { span: span(now - c.out) }), state, "word") : target || right(t("stage.quiet"), shape("quiet") + t("out_of_reach"), "word")}</div>`;
    if (stage === "docked") return `<div class="row">${left(word("docked"), p.battery == null ? "" : t("battery.at", { n: percent(p.battery) }), "wide")}${c?.out ? right(t("out_for", { span: span(now - c.out) }), "", "word") : target}</div>`;
    if (!c) return `<div class="row">${pacing}</div>`;
    if (c.out) {
      const rest = now - c.out > 180 ? restState(this.rows(p, c), c, now) : null, up = c.pulled == null ? null : c.bare ? c.peak - c.pulled : p.core == null ? null : p.core - c.pulled;
      const does = c.bare ? t("stage.bare") : rest?.state === "past" ? t("rest.past") : rest?.state === "top" ? t(this.carves(c, rest.highest) ? "rest.carve" : "rest.top") : t(now - c.out < 60 ? "just_out" : "rest.rising");
      return `<div class="row">${left(does, up == null ? t("since", { clock: clock(c.out) }) : t("since_out", { more: more(up), degrees: degrees(c.pulled) }), "wide")}${right(span((c.bare ?? now) - c.out), t(c.bare ? "rested" : "out_since"), "time")}</div>`;
    }
    if (stage === "reached") { const waits = this.waits(c); return `<div class="row">${left(this.asks(c), this.quiet(p) ? t("last_heard", { when: ago(this.age(p)) }) : waits > 90 ? t("reached_ago", { goal: aim, span: span(waits) }) : t("it_reached", { goal: aim }), "wide")}${target}</div>`; }
    if (stage === "going") return `<div class="row">${left(word("going"), t("going.air", { air: degrees(p.air), was: degrees(c.going.was) }), "wide amber")}${target}</div>`;
    if (c.alert == null) return `<div class="row">${c.stalled ? left(t("stalled_for", { span: span(now - (c.still ?? now)) }), t("stall_long"), "wide") : pacing}${target}</div>`;
    if (over) return `<div class="row">${left(t("reached_goal", { goal: aim }), t("one_more"), "wide")}${target}</div>`;
    if (stage === "stalled") return `<div class="row">${left(t("stalled_for", { span: span(now - (c.still ?? now)) }), t("stall_long"), "wide")}${target}</div>`;
    if (f && f.late - now < 60) return `<div class="row">${left(t("any_moment"), t("almost", { goal: aim }), "wide")}${target}</div>`;
    if (!f) return `<div class="row">${this.cool(p, c) ? left(t("not_hot"), t("not_hot.air", { air: degrees(p.air) }), "wide amber") : p.rate > 1 && now - c.began > 2700 ? pacing : left(t("warming"), t("time_soon"), "wide")}${target}</div>`;
    // Hours ahead nobody knows the time. Then the earliest moment is what somebody can plan with
    if (vague(f)) return `<div class="row">${left(t("not_before", { clock: clock(900 * Math.floor(f.early / 900)) }), t("time_closer"), "wide")}${target}</div>`;
    return `<div class="row">${f.rough || f.likely - now < 60 ? left(spans(f.early - now, f.late - now), t("ready", { when: between(f.early, f.late) }), "wide") : left(ahead(f.likely - now), t("ready", { when: between(f.early, f.late) }))}${target}</div>`;
  }
  // The air cannot bring it there: it is no warmer than the target, and it had time to become so
  cool(p, c) { return !c.out && c.alert != null && p.air != null && p.air <= c.alert && this.time() - c.began > 1500; }
  carves(c, top) { const { least } = this.food(c.food); return CARVED.test(c.food) && (least == null || top >= least); }
  // For how long it has been ready
  waits(c) { const first = (this.trails[c.probe] ?? []).findLast((r) => r[0] >= c.began && core(r, c.spot) < c.alert); return first ? this.time() - first[0] : 0; }
  // When that will be, as fine as anybody can know it
  summit(c, x) { const at = 300 * Math.round((c.out + x.after) / 300); return at > this.time() ? `, ${t("about", { what: clock(at) })}` : ""; }
  // One line more, only when there is something that a chef has to know
  says(p, c) {
    if (!c) return "";
    const f = c.forecast, now = this.time();
    if (this.quiet(p) && !c.bare) {   // what was known still helps, and foil is what holds the signal back most often
      const said = f && c.alert != null && !c.out && c.stage !== "reached" && !vague(f) && f.late > now ? t("says.as_of", { when: between(f.early, f.late), clock: clock(p.heard) }) : "", foil = !c.out && c.marks?.findLast((m) => m.kind === "wrapped") ? t("says.foil") : "";
      return [said, foil].filter(Boolean).join(" ");
    }
    if (c.bare) return t("says.bare"); if (p.docked) return t("says.docked");
    if (c.out && c.by_itself) return `${t("says.by_itself", { clock: clock(c.out) })}<button data-do="back" data-id="${p.key}">${t("not_out")}</button>`;
    if (c.auto && !c.out) return `${t("says.auto", { clock: clock(c.began) })}${this.active.length === 1 ? "" : ` <button data-do="what" data-id="${p.key}">${t("what")}</button>`}`;
    if (c.waits && !c.out) return t("says.waits");
    if (p.missing?.length) return t("says.missing", { list: p.missing.map((n) => t(`spot.${n - 1}`)).join(", "), n: p.missing.length });
    if (c.out) { const cold = this.raw(c, p) || this.kept(p, c); if (cold) return cold; const x = this.slow(c) ? null : hope(c.rest, restState(this.rows(p, c), c, now)); if (!x) return "";
      const top = t("says.top", { range: range(x.low, x.high), when: this.summit(c, x) }); return c.plate != null && x.low > c.plate + 2 ? `<em>${top}</em> ${t("says.over", { goal: goal(c.plate) })}` : top; }
    if (c.stage === "reached") { const top = whole1(Math.max(c.plate ?? 0, Math.min(HOTTEST, (p.core ?? c.alert) + c.rise))); return this.slow(c) || c.rise < 2 ? "" : t(c.plate != null && top > c.plate + 3 ? "says.rises_over" : "says.rises", { goal: goal(top), plate: goal(c.plate ?? 0) }); }
    if (c.going) return t("says.going", { clock: clock(c.going.since) });
    if (this.misses(c, p) != null) return t("says.misses", { goal: goal(c.plate), range: range(f.rest.low, f.rest.high) });
    if (f?.rest && c.alert != null && !f.rough && !vague(f) && !this.slow(c) && f.late - now >= 60) return `${t("says.table", { clock: clock(300 * Math.round((f.likely + f.rest.after) / 300)) })}${c.plate == null && c.rise >= 2 ? `<span class="line">${t("after_rest", { range: range(f.rest.low, f.rest.high) })}</span>` : ""}`;
    return "";
  }
  // ---- the photo ----
  photo(shows, k = "") { return `<div class="food" data-host="picture" data-k="photo ${k}" data-shows="${esc(JSON.stringify({ ...shows, tips: shows.tips?.map((v) => (v == null ? null : Math.round(v * 2) / 2)), most: shows.most && { tips: shows.most.tips.map((v) => (v == null ? null : Math.round(v))), air: shows.most.air == null ? null : Math.round(shows.most.air / 5) * 5 }, air: shows.air == null ? null : Math.round(shows.air / 5) * 5 }))}"></div>`; }
  // The hottest that every sensor has been until then: meat stays cooked while it cools
  most(rows, until) { const some = rows.filter((r) => r[0] <= until), top = (i) => some.reduce((a, r) => (r[i] == null || (a != null && a >= r[i]) ? a : r[i]), null); return some.length ? { tips: [2, 3, 4, 5].map(top), air: top(1) } : null; }
  scene(p, c) {
    const rows = this.rows(p, c), read = this.read[p.key], ahead = read?.ahead != null, row = read ? read.row : rows.at(-1) ?? null, spot = c?.spot ?? middle(rows), base = c?.out && row?.[0] > c.out + 30 ? rows.findLast((r) => r[0] <= c.out) : null;
    const look = c ? this.food(c.food).look : "other", away = p.docked || this.quiet(p), grey = read && !ahead ? !row : away && !c?.bare, tips = (row ?? rows.at(-1))?.slice(2, 6) ?? p.tips, air = row?.[1] ?? p.air;
    // Of a moment that is still to come only the middle is expected, so the photo stays as it is and has no numbers
    const when = read ? `<div class="when" data-k="when"><b>${clock(read.time)}</b>${row ? (this.time() - read.time < 3600 ? ago(this.time() - read.time) : "") : ahead ? t("expected", { what: degrees(read.ahead) }) : t("not_heard")}</div>` : base && !grey && lined(look, base.slice(2, 6)) ? `<div class="ring" data-k="ring"><i></i> ${t("when_out")}</div>` : "";
    return this.stand({ look, tips, air, spot, probe: (c?.bare || p.docked) && !read ? null : p.color, ghost: base?.slice(2, 6) ?? null, most: c ? this.most(rows, read?.time ?? Infinity) : null, grey, steam: !!c?.out && !read && this.time() - c.out < 300 && !grey }, row, spot, base, when, p.key, read ? [] : p.missing);
  }
  // The numbers stand on the needle where the sensors are, each on one of its marks. Every other one hangs below it, and those of a pair lean
  // away from each other, so that they never touch. A sensor that says it has no
  // reading stands there empty
  stand(shows, row, spot, base, when, k, missing = []) {
    const dyes = tones(spot), at = ([x, y]) => `left:${(x * 100).toFixed(2)}%;top:${(y * 100).toFixed(2)}%`, place = (v, xy, i, colour, was) => {
      const none = missing.includes(i + 1), side = `${i % 2 ? "under" : "up"} ${i < 2 ? "first" : i < 4 ? "second" : ""} ${i === spot ? "core" : i === 4 ? "aired" : ""} ${none ? "blank" : ""}`;
      if (v == null && !none) return "";
      return `<i class="dot ${side}" style="${at(xy)};--c:${colour}"></i><span class="value ${side}" style="${at(xy)}">${none ? t("no_reading") : `${i === 4 ? degrees(v) : degrees(v, i === spot ? 1 : 0)}${was != null ? `<small>${more(v - was)}</small>` : i === 4 ? `<small>${t("air.small")}</small>` : ""}`}</span>`; };
    const values = row ? [0, 1, 2, 3].map((i) => place(row[2 + i], NEEDLE.tips[i], i, dyes[i], base?.[2 + i])).join("") + place(row[1], NEEDLE.air, 4, AIR) : "";
    return `<div class="scene" data-k="scene ${k}"><div class="frame">${this.photo(shows, k)}<div class="marks-on" aria-hidden="true" data-k="values">${shows.probe == null ? "" : values}</div>${when}</div></div>`;
  }

  facts(p, c) {
    const rows = this.rows(p, c), now = this.time(), list = [], add = (b, sub, kind = "") => list.push(`<li class="${kind}"><b>${b}</b><span>${sub}</span></li>`);
    if (c?.out) {
      const rest = restState(rows, c, now);
      if ((rest?.highest ?? c.peak) - (p.core ?? 0) >= 0.5 || c.bare) add(degrees(rest?.highest ?? c.peak, 1), t(rest && !rest.heardAll ? "highest_heard" : "highest"));
      if (c.pulled != null) add(degrees(c.pulled), t("came_out_at"));
      if (!c.bare && p.air != null) add(degrees(p.air), t(this.quiet(p) ? "air_then" : "air.small")); else add(clock(c.out), t("came_out"));
    } else if (p.docked || this.quiet(p)) {   // what it did when it was last heard says nothing about now
      if (p.air != null) add(degrees(p.air), t("air_then"));
      if (c && !c.waits) add(span(heated(c, now)), t("in_heat"));
      if (p.battery != null && p.battery <= 20) add(percent(p.battery), t("battery"), "low");
    } else {
      const r = rate(rows, c?.spot) ?? p.rate, how = trend(rows, c?.spot), e = edge(rows, c?.spot);
      if (p.air != null) add(degrees(p.air), t("air.small"));
      if (c?.alert != null && r != null) add(pace(r), how && how !== "steady" ? t(`in_10.${how}`) : t("in_10")); else if (e) add(degrees(e.value), t("at_outside"));
      const since = c?.waits ? null : c?.began ?? p.began, long = c ? heated(c, now) : now - since; if (since) add(long < 30 ? t("span.min", { m: 0 }) : span(long), t((c ?? p).seen ? "in_heat" : "measured"));
    }
    return list.length ? `<ul class="facts">${list.join("")}</ul>` : "";
  }
  // ---- the curves ----
  card(p, c) {
    if (!(this.trails[p.key]?.length > 1)) return `<section class="card curve" data-k="curve ${p.key}"><p class="nothing">${t("curve_soon")}</p></section>`;
    const low = this.wide && this.active.length === 1 && c;   // on a large screen the curves lie low below number and photo, until somebody wants more of them
    return `<section class="card curve" data-k="curve ${p.key}" aria-label="${t("curves")}">${this.chips(c, p.sensors ?? 4, low)}<div class="chart" data-host="chart" data-id="${p.key}" data-k="chart ${p.key}"></div>${c && !(low && !this.tall) ? this.tabs(p.key, c) + this.deeper(p, c) : ""}</section>`;
  }
  chip(id, name, colour) { return `<button class="chip" data-do="line" data-id="${id}" aria-pressed="${!this.dark.has(id)}" style="--c:${colour}"><i></i><span>${name}</span></button>`; }
  // The middle, the air and the target are always there. What else somebody wants to see is switched on here
  chips(c, count, low) {
    const last = c && !c.ended ? this.last(c) : null;
    return `<div class="chips" role="group" aria-label="${t("lines")}" data-k="chips">${count > 1 ? this.chip("others", t("all_sensors", { n: count }), "#c2935a") : ""}${last ? this.chip("past", t("last_time.of", { day: day(last.began) }), "#c9c9c4") : ""}${low ? `<button class="chip more" data-do="tall">${t(this.tall ? "curves.less" : "curves.more")}</button>` : ""}</div>`;
  }
  // The lines that are not drawn
  hidden(spot, count) { const off = new Set(this.dark.has("past") ? ["past"] : []); if (this.dark.has("others")) for (let i = 0; i < count; i++) if (i !== spot) off.add(i); return off; }
  tabs(key, c, ended) {
    const list = ended ? ["all", ...(c.out ? ["rest"] : []), "inside"] : [...(c?.out ? ["rest"] : []), "all", "60", "20", "inside"], view = this.view(key, c), rows = ended ? this.old(c) : this.trails[key] ?? [];
    return `<div class="tabs" role="group" aria-label="${t("views")}">${list.filter((id) => (id !== "inside" || sensors(rows) > 1) && (id === view || differs(id, { rows, began: c?.began, now: this.time() }))).map((id) => `<button class="key" data-do="view" data-id="${key}" data-on="${id}" aria-pressed="${id === view}">${t(`view.${id}`)}</button>`).join("")}</div>`;
  }
  // What a chef asks next: how even it is, how steady the oven, and whether the time can be trusted
  deeper(p, c) {
    if (!c) return "";
    const rows = this.rows(p, c), e = c.out ? null : edge(rows, c.spot), air = c.out ? null : air15(rows, null, c.began), move = c.out ? null : agree(c), last = c.out ? null : this.last(c), against = last && versus(rows, this.old(last), c, last), dipped = c.out ? [] : dips(rows, { from: c.began }), list = [], add = (b, sub) => list.push(`<li><b>${b}</b><span>${sub}</span></li>`);
    if (e) add(more(e.more), t(e.more < 0 ? "outside_cooler" : "outside_middle"));
    if (air) add(degrees(air.average), shownBy(air.swing) < 1 ? t("air_steady") : t("air_swings", { by: by(air.swing) }));
    if (move && move.word !== "steady") add(t(`moved.${move.word}`, { span: span(move.moved) }), t("ready_against", { clock: clock(move.then) }));
    if (against != null) add(Math.abs(against) < 180 ? t("same_as") : t(against > 0 ? "ahead_of" : "behind_of", { span: span(Math.abs(against)) }), t("than_on", { day: day(last.began) }));
    if (dipped.length) add(t("times", { n: dipped.length }), t("air_dipped", { clock: clock(dipped.at(-1).at) }));
    return list.length ? `<ul class="facts deeper">${list.join("")}</ul>` : "";
  }

  // ---- the keys ----
  main(p, c, tag = "") {
    const who = this.active.length > 1 ? `, ${p.name}, ${this.name(p)}` : "", key = (what, name, kind = "", mark = "") => `<button class="key ${kind}" data-do="${what}" data-id="${p.key}" ${who ? `aria-label="${esc(name + who)}"` : ""}>${mark}${name}</button>`, target = this.unsaid(c) ? key("what", t("what_is_it")) : key("target", t(c.alert == null ? "set_target" : "target"));
    // Finish stands apart, and never where "It is out" was: a second touch there only opens the note
    if (c.out) return key("end", t("finish"), c.bare ? "white" : "", tag) + key("back", t("back_in.short"), this.raw(c, p) ? "white apart" : "apart") + key("note", t("note"));
    if (c.stage === "reached" && c.wraps) return target + key("out", t("is_out")) + key("wrapped", t("kind.wrapped"), "white", tag);
    if (c.stage === "reached") return target + key("note", t("note")) + key("out", t("is_out"), "white", tag);
    return target + key("note", t("note")) + key("out", t("is_out"), "", tag);
  }
  cols(c) { return c.out ? "4fr 6fr 3fr" : c.stage === "reached" ? "3fr 3fr 6fr" : "5fr 3fr 5fr"; }
  keys(p, c) { return `<div class="keys" style="--cols:${this.cols(c)}">${this.main(p, c)}</div>`; }
  // Where the page has no room for a dock, the keys stand below the photo
  get still() { return this.wide || this.w <= 270; }
  // Of several probes the chosen one has its keys here while the cards are scrolled away
  dock() {
    const tight = this.w <= 270 && this.probes && !this.managing && this.active.length === 1 ? this.active[0] : null;   // everything twice as large: then at least this key stays in sight
    if (tight && this.stage(tight, this.cooks[tight.key]) === "reached") return `<div class="dock" style="--cols:1fr"><button class="key white" data-do="${this.cooks[tight.key].wraps ? "wrapped" : "out"}" data-id="${tight.key}">${t(this.cooks[tight.key].wraps ? "kind.wrapped" : "is_out")}</button></div>`;
    const on = this.probes && !this.still && !this.managing ? this.active : [], p = on.length === 1 ? on[0] : on.length && this.w < 700 && this.scrolled ? this.chosen(on) : null, c = p && !(on.length === 1 && this.unsaid(this.cooks[p.key])) && this.cooks[p.key];
    return c ? `<div class="dock" style="--cols:${this.cols(c)}">${this.main(p, c, on.length > 1 ? badge(p) : "")}</div>` : "";
  }

  // ---- nothing in use, the foods, and what was cooked before ----
  empty() {
    const none = !this.probes.length;
    return `${this.corner()}<div class="none"><div class="idle" data-host="idle" data-k="idle"></div><div class="empty"><h1>${t(none ? "none.title" : "empty.title")}</h1><p>${t(none ? (this.menu?.manage ? "none.text" : "none.ask") : "empty.text")}</p></div>
      ${none ? (this.menu?.manage ? `<div class="keys" style="--cols:1fr"><button class="key red" data-do="go" data-id="add">${t("add.title")}</button></div>` : "") : `<div class="card"><ul class="probes">${this.probes.map((p) => this.spare(p)).join("")}</ul></div>`}</div>`;
  }
  // A probe with nothing on it. One that has just been used says so, and does not ask by itself what it is on
  spare(p) {
    const c = this.warm.includes(p) && this.done(p), rests = !c && this.idles(p) && this.warm.includes(p), says = rests ? t("on_counter", { degrees: degrees(p.core) }) : c && p.core > 90 ? t("finished_reads", { food: food(this.food(c.food)), degrees: degrees(p.core) }) : p.docked ? t("stage.docked") : p.heard ? (this.age(p) < 60 ? t("heard_now") : t("last_heard", { when: this.since(p.heard) })) : t("never_heard");
    return `<li data-k="${p.key}">${badge(p)}<span><b>${esc(p.name)}</b><span>${says}</span></span>${c || rests ? `<button class="key" data-do="what" data-id="${p.key}" aria-label="${esc(`${t("new_food")}, ${p.name}`)}">${t("new_food")}</button>` : p.battery == null ? "" : `<span class="side ${p.battery <= 20 ? "low" : ""}">${t("battery.at", { n: percent(p.battery) })}</span>`}</li>`;
  }
  stowed(p) { return p.dock_seen ? t("docked_at", { when: this.since(p.dock_seen) }) : t("stage.docked"); }
  since(at) { const s = this.time() - at; return s < 86400 ? ago(s) : day(at); }
  dishes(p, chosen) {
    const often = (f) => this.past.filter((c) => c.food === f.id).length;   // what is cooked here comes first
    return `<button class="key quick" data-do="is" data-id="${p.key}" data-on="other" ${chosen ? `aria-pressed="${chosen === "other"}"` : ""}>${icon("play", 26)}<span><b>${t("quick")}</b><span>${t("quick.why")}</span></span></button><h3>${t("or_choose")}</h3><div class="foods">${this.foods.filter((f) => f.id !== "other").map((f, i) => [f, often(f) * 100 - i]).sort((a, b) => b[1] - a[1]).map(([f]) => this.dish(f, `data-do="is" data-id="${p.key}" data-on="${f.id}" ${chosen ? `aria-pressed="${f.id === chosen}"` : ""}`)).join("")}</div>`;
  }
  dish(f, does) { return `<button class="dish" ${does}><span class="tile">${this.photo({ look: f.look, small: true })}</span><span>${esc(food(f))}</span></button>`; }
  highest(c) { return (c.out && c.cut) || c.gaps?.some(([, b]) => c.out && c.began + b > c.out) ? "highest_heard" : "highest"; }
  verdict(c) { return c.verdict ? `<span class="verdict">${(c.verdict === "right" ? icon("check", 20) : shape(c.verdict === "under" ? "past" : "rising"))}${t(`verdict.${c.verdict}`)}</span>` : ""; }
  // How warm it was when it was eaten, or came out if that is what counts for this food
  result(c) { return this.food(c.food).rise != null && c.out ? c.peak : c.pulled ?? c.peak; }
  // The temperature to begin with the next time: what somebody wrote down, what turned out right, or what was wanted then
  wish(id) {
    const { rise } = this.food(id);
    for (const c of this.past) if (c.food === id) { const v = c.aim ?? (c.verdict === "right" ? this.result(c) : c.verdict || rise != null ? c.plate : c.alert); if (v != null) return whole1(v); }
    return null;
  }
  // The last cook, while nobody said how it was. It is asked here and not when Finish is pressed: by then nobody has tasted it
  get untold() { const [first] = this.past; return this.past.filter((c) => !c.verdict && !c.aim && this.time() - c.ended < FRESH && first.ended - c.ended < 6 * 3600 && !this.hushed?.has(c.id)).slice(0, 4); }
  taste() {
    return this.untold.map((c, _, all) => this.outcome(c, all.length > 1)).join("");
  }
  outcome(c, several) {
    const f = this.food(c.food), cold = /^(turkey|chicken|ground)$/.test(f.id) && c.peak < f.least - 0.5 ? `<p class="amber">${t(c.food === "ground" ? "below.ground" : "below.poultry", { goal: goal(f.least) })}</p>` : "", named = c.food !== "other";
    return `<div class="card taste" data-k="taste ${c.id}"><h2>${several ? `${badge({ ...(this.probes.find((x) => x.key === c.probe) ?? {}), color: c.color, number: this.probes.find((x) => x.key === c.probe)?.number })} ` : ""}${named ? t("how_was", { food: esc(food(this.food(c.food))) }) : t("what_was")}</h2><p class="quiet">${t("highest.at", { top: degrees(c.peak) })}${this.time() - c.ended < 60 ? "" : `, ${this.since(c.ended)}`}</p>${cold}
      ${named ? this.verdicts(c) : `<div class="keys" style="--cols:2fr 1fr"><button class="key" data-do="name" data-id="${c.id}">${t("name_it")}</button><button class="key line" data-do="hush" data-id="${c.id}">${t("not_now")}</button></div>`}</div>`;
  }
  verdicts(c) { return `<div class="three">${VERDICTS.map((id) => `<button class="key" data-do="verdict" data-id="${id}" data-on="${c.id}" aria-pressed="${c.verdict === id}">${t(`verdict.${id}`)}</button>`).join("")}</div>`; }
  // A notebook: one page for each food, with the last time on it and the others behind it
  earlier() {
    if (!this.past.length) return "";
    const foods = [...new Set(this.past.map((c) => c.food))].map((id) => this.past.filter((c) => c.food === id)), list = this.all ? foods : foods.slice(0, 6);
    return `${this.taste()}<section class="before"><h2>${t("before")}</h2><ul class="past">${list.map((all) => { const [c] = all, f = this.food(c.food), air = oven(this.old(c), c);
      return `<li data-k="${c.food}"><button data-do="past" data-id="${c.id}"><span class="tile">${this.photo({ look: f.look, ...this.eaten(c), spot: c.spot ?? 0, probe: null, small: true })}</span>
        <span><b>${esc(food(f))}</b><span class="how">${c.out && c.pulled != null ? t(`${this.highest(c)}.out`, { out: degrees(c.pulled), top: degrees(c.peak) }) : t("highest.at", { top: degrees(c.peak) })}</span><span>${[span((c.out ?? c.ended) - c.began), air != null && t("oven.about", { degrees: degrees(5 * Math.round(air / 5)) })].filter(Boolean).join(", ")}</span><span>${day(c.began)}${all.length > 1 ? `, <i>${t("cooked_times", { n: all.length })}</i>` : ""}</span>${this.verdict(c)}${c.note ? `<span class="note">${esc(c.note)}</span>` : ""}</span>${icon("right", 20)}</button></li>`; }).join("")}</ul>${foods.length > list.length ? `<button class="key line" data-do="all">${t("show_all", { n: foods.length })}</button>` : ""}</section>`;
  }
  // The photo shows it as it was eaten: every depth as warm as it was when the middle was at its highest
  eaten(c) { const rows = this.old(c), at = c.out ? rows.find((r) => r[0] >= c.out && core(r, c.spot) >= c.peak - 0.6) ?? rows.findLast((r) => r[0] <= c.out) : rows.findLast((r) => r[0] <= c.ended); return { tips: at?.slice(2, 6).map((v) => v ?? c.peak) ?? imagined(c.peak ?? 140), air: 300, most: sensors(rows) > 1 && at ? this.most(rows, at[0]) : null }; }
  // ---- the panels ----
  frame(title, inner, foot = "", kind = "", label = title) { const o = this.open; return `<div class="shade" data-do="close" data-on="shade"></div><div class="sheet ${kind}" role="dialog" aria-modal="true" aria-label="${esc(label)}" data-k="sheet ${o.is} ${o.id ?? ""}"><div class="title">${o.badge ?? ""}<h2>${esc(title)}</h2><button class="close" data-do="close" aria-label="${t("close")}">${icon("close")}</button></div><div class="body">${inner}</div>${foot ? `<div class="foot">${foot}</div>` : ""}</div>`; }
  sheet() {
    const o = this.open; if (!o || o.is === "far" || !this.probes) return "";
    const p = this.probes.find((x) => x.key === o.id), c = this.cooks[o.id];
    const frame = (title, inner, foot, kind) => this.frame(title, inner, foot, kind, p ? `${p.name}. ${title}` : title);
    if (o.is === "what" && p) return frame(c ? t("what_on", { probe: p.name }) : t("what"), this.dishes(p, c?.food) + (c ? `<section><button class="key line" data-do="end" data-id="${p.key}" data-on="mistake">${t("stop_cook")}</button></section>` : ""), "", "broad");
    if (o.is === "target" && c) return this.target(p, c, frame);
    if (o.is === "method" && c) return this.howPanel(p, c, frame);
    if (o.is === "note" && c) return frame(t("note"), `<div class="three">${KINDS.map((k) => `<button class="key" data-do="mark" data-id="${k}">${t(`kind.${k}`)}</button>`).join("")}</div>
      <div class="say"><input type="text" name="noted" data-enter="write" maxlength="60" placeholder="${t("kind.other")}" aria-label="${t("kind.other")}" enterkeyhint="done"><button class="key" data-do="write">${t("save")}</button></div>${this.noted(c, p.key, t("so_far"))}`);
    if (o.is === "forget") return frame(t("forget.title"), `<p class="quiet">${t("forget.text")}</p>`, `<div class="keys" style="--cols:1fr 1fr"><button class="key" data-do="keep">${t("keep")}</button><button class="key red apart" data-do="forget" data-id="${o.id}">${t("delete")}</button></div>`);
    const old = this.past.find((x) => x.id === o.id);
    if (o.is === "past" && old) return this.story(old, frame);
    if (o.is === "name" && old) return frame(t("what_was"), `<div class="foods">${this.foods.filter((f) => f.id !== "other").map((f) => this.dish(f, `data-do="named" data-id="${old.id}" data-on="${f.id}"`)).join("")}</div>`, "", "broad");
    return this.sheets(o, p, c);
  }
  noted(c, id, title = t("notes")) { const list = c.marks ?? []; return list.length ? `<h3 class="over-list">${title}</h3><ul class="noted">${list.toReversed().map((m) => `<li data-k="${m.at}"><b>${esc(m.kind === "other" ? m.text || t("note") : m.kind === "heat" && m.text ? t("heat_to", { heat: m.text }) : t(`kind.${m.kind}`))}</b><span class="quiet">${clock(m.at)}</span>${id ? `<button class="round" data-do="unmark" data-id="${id}" data-on="${m.at}" aria-label="${t("remove")}">${icon("close", 20)}</button>` : ""}</li>`).join("")}</ul>` : ""; }

  // A chef thinks of the plate, and the food goes on rising after it came out. So for whatever rests, the plate is what is chosen (o.plate), and the
  // page says when it rings. o.at is in °F, in whole degrees of the unit that is shown
  target(p, c, frame) {
    const o = this.open, f = this.food(c.food), [low, high] = f.span, rises = f.rise != null, plate = rises && o.plate, rise = rises ? Math.min(MOST, c.rise ?? f.rise) : 0, at = Math.round(shown(o.at)), out = plate ? whole1(o.at - rise) : o.at, served = plate ? o.at : o.at + rise;
    const names = f.marks.map(([name, v]) => { const own = whole1(plate || !rises ? v : v - rise); return [mark(name), Math.round(shown(own)), own, v]; }), stops = Array.from({ length: 9 }, (_, i) => albedo(f.look, low + ((high - low) * i) / 8 + (plate || !rises ? 0 : rise))).join(), near = names.toSorted((a, b) => Math.abs(a[1] - at) - Math.abs(b[1] - at))[0], exact = near && near[1] === at;
    const last = this.last(c), rose = last ? last.peak - last.pulled : 0, better = last && this.highest(last) !== "highest" ? ".heard" : "", rest = c.forecast?.rest;
    // Always one line, so that nothing moves under the finger
    const later = p.core != null && out <= p.core ? t("is_at", { degrees: degrees(p.core) }) : plate ? (c.worked_out ? t("rings_at", { goal: goal(out) }) : t("rings_earlier")) : rises ? t("on_plate_about", { range: rest && c.alert != null && Math.abs(o.at - c.alert) <= 8 ? range(rest.low + o.at - c.alert, rest.high + o.at - c.alert) : range(served - rise * 0.4, served + rise * 0.4) }) : t("rings_there");
    const before = last ? `<li>${[t(rose >= 1 ? `last_out.rose${better}` : "last_out", { out: degrees(last.pulled), top: degrees(last.peak) }), last.verdict && t(`it_was.${last.verdict}`)].filter(Boolean).join(" ")}${last.note ? ` <b>\u201c${esc(last.note)}\u201d</b>` : ""}</li>` : "", below = f.least != null && served < f.least - 0.5 ? `<li class="amber">${t(["turkey", "chicken"].includes(f.id) ? "below.poultry" : f.id === "ground" ? "below.ground" : "below.pork", { goal: goal(f.least) })}</li>` : "";
    const said = `${t("say.degrees", { n: at })}${near && Math.abs(near[1] - at) < 5 ? `, ${exact ? near[0] : t("about", { what: near[0] })}` : ""}`, ringing = this.phones.filter((ph) => o.phones.includes(ph.key)).map((ph) => ph.name), nudge = (by, sign, label) => `<button class="key" data-do="nudge" data-id="${by}" aria-label="${label}">${sign}</button>`;
    return frame(t("target.for", { food: food(f) }), `<div class="aim"><div>${rises ? `<div class="tabs seg" role="group" aria-label="${t("target.kind")}">${["plate", "pull"].map((id) => `<button class="key" data-do="mode" data-id="${id}" aria-pressed="${(id === "plate") === plate}">${t(`mode.${id}`)}</button>`).join("")}</div>` : ""}<div class="dial"><div class="frame">${this.photo({ look: f.look, tips: imagined(served), air: 300, spot: 0, probe: f.look === "other" ? p.color : null }, "dial")}</div><output><small>${t(plate ? "mode.plate" : "mode.pull")}</small>${goal(o.at)}</output><span class="side">${p.core == null ? "" : t("now_at", { degrees: degrees(p.core) })}</span></div>
      <div class="fine ${names.length ? "" : "coarse"}">${names.length ? "" : nudge(-5, "\u22125", t("less", { n: 5 }))}${nudge(-1, icon("minus", 28), t("one_less"))}<input type="range" min="${Math.ceil(shown(low) - 0.01)}" max="${Math.floor(shown(high) + 0.01)}" step="1" value="${at}" aria-label="${t("target.temperature")}" aria-valuetext="${esc(said)}" style="--inside:linear-gradient(90deg,${stops})">${nudge(1, icon("plus", 28), t("one_more_degree"))}${names.length ? "" : nudge(5, "+5", t("more_by", { n: 5 }))}</div><ul class="hints"><li class="first">${later}</li>${below}${before}</ul></div>
      <div>${/^(turkey|chicken)$/.test(f.id) ? `<h3 class="where">${t("where_probe")}</h3>` : ""}<div class="levels">${names.map(([name, v, own, real]) => `<button class="level" data-do="level" data-id="${v}" aria-pressed="${v === at}" ${p.core != null && own <= p.core ? "data-passed" : ""}><i style="--c:${albedo(f.look, real)}"></i>${esc(name)}${v === at ? icon("check", 22) : ""}<strong>${goal(own)}</strong></button>`).join("")}</div>${/^(turkey|chicken)$/.test(f.id) ? `<p class="quiet small">${t("whole_bird")}</p>` : ""}${this.thickness(f, o)}<div class="who">${this.phones.length ? `<h3>${t("who_rings")}</h3>${this.phones.map((ph) => `<button class="key" data-do="who" data-id="${ph.key}" aria-pressed="${o.phones.includes(ph.key)}">${o.phones.includes(ph.key) ? icon("check", 20) : ""}${esc(ph.name)}</button>`).join("")}<p>${t("rings_silent")}</p>` : this.menu.manage ? `<button class="key" data-do="go" data-id="phones">${t("choose_phones")}</button>` : ""}</div></div></div>`,
      `<p class="ringing ${ringing.length ? "" : "amber"}">${ringing.length ? t("rings_on", { phones: esc(ringing.join(", ")) }) : t(this.phones.length ? "rings_none" : this.menu.manage ? "no_phones" : "no_phones.ask")}</p><div class="keys" style="--cols:${c.alert == null ? "1fr" : "2fr 3fr"}">${c.alert == null ? "" : `<button class="key line" data-do="free" data-id="${p.key}">${t("no_target")}</button>`}<button class="key red" data-do="set" data-id="${p.key}" ${p.core != null && o.at <= p.core && c.stage !== "reached" ? "disabled" : ""}>${p.core != null && o.at <= p.core && c.stage !== "reached" ? t("already", { degrees: degrees(p.core) }) : plate ? t(ringing.length ? "ring_plate" : "on_plate", { goal: goal(o.at) }) : t(ringing.length ? "ring_at" : "set_at", { goal: goal(out) })}</button></div>`, "broad");
  }
  // The needle has a notch every half inch, so whoever holds it beside a steak sees how thick it is. The band is the steak
  thickness(f, o) {
    if (!f.cut) return "";
    const says = (inch) => (inCelsius() ? (inch * 2.54).toLocaleString(language(), { minimumFractionDigits: 1, maximumFractionDigits: 1 }) : `${Math.floor(inch) || ""}${{ 0: "", 0.25: "\u00bc", 0.5: "\u00bd", 0.75: "\u00be" }[inch % 1]}`), unit = t(inCelsius() ? "thick.cm" : "thick.inch"), chosen = THICK.find((inch) => Math.abs(inch * 2.54 - (o.thick ?? -9)) < 0.1);
    return `<div class="thick" data-k="thick"><h3>${t("thick")}</h3><p>${t(inCelsius() ? "thick.how.cm" : "thick.how")}</p><div class="needle" role="group" aria-label="${t("thick")}" style="--to:${(chosen ?? 0) / 2};--c:${albedo(f.look, 128)}"><i></i>${THICK.map((inch, i) => { const from = i ? (inch + THICK[i - 1]) / 2 : 0, to = ((THICK[i + 1] ?? inch) + inch) / 2; return `<button data-do="thick" data-id="${inch}" aria-pressed="${inch === chosen}" aria-label="${says(inch)} ${unit}" style="--from:${from / 2};--wide:${(to - from) / 2};--at:${(100 * (inch - from)) / (to - from || 1)}%"><b>${says(inch)}</b></button>`; }).join("")}</div></div>`;
  }
  // ---- how it is cooked ----
  // One line below the facts. Until somebody has said it, it asks; nobody has to answer
  how(p, c) {
    if (!c || c.out || this.unsaid(c) || (!c.method && this.stage(p, c) === "reached")) return "";
    const says = c.method ? `${t(`method.${c.method}`)}${c.heat == null ? "" : `, ${goal(c.heat)}`}` : t("method.ask");
    return `<button class="how-line ${c.method ? "" : "open"}" data-do="method" data-id="${p.key}" data-k="how" aria-label="${esc(c.method ? `${t("method.title")} ${says}` : says)}">${drawn(c.method ?? "oven", 34)}<span><b>${says}</b>${c.method ? "" : `<span>${t("method.why")}</span>`}</span>${icon("right", 20)}</button>`;
  }
  howPanel(p, c, frame) {
    const o = this.open, ways = this.menu.methods ?? {}, span = o.method && ways[o.method], knows = span && o.heat != null, [low, high] = span ? [5 * Math.ceil(shown(span[0]) / 5), 5 * Math.floor(shown(span[1]) / 5)] : [], at = span ? Math.round(shown(o.heat ?? o.guess)) : 0;
    const same = o.method === c.method && (o.heat ?? null) === (c.heat ?? null), turned = c.method && !same, was = c.method && `${t(`method.${c.method}`)}${c.heat == null ? "" : ` ${goal(c.heat)}`}`;
    const step = (by, sign, label) => `<button class="key" data-do="warmer" data-id="${by}" aria-label="${label}">${sign}</button>`;
    return frame(t("method.title"), `<div class="two-sides"><div class="ways" role="group" aria-label="${t("method.title")}">${Object.keys(ways).map((w) => `<button class="way-of" data-do="way" data-id="${w}" aria-pressed="${w === o.method}">${drawn(w, 56)}<b>${t(`method.${w}`)}</b></button>`).join("")}</div>
      ${!o.method ? `<p class="told">${t("method.why")}</p>` : `<div class="warmth ${knows ? "" : "off"}" data-k="warmth ${span ? 1 : 0}">${!span ? "" : `<div class="at"><span>${t(`method.${o.method}.at`)}</span><output>${knows ? goal(o.heat) : "\u2013"}</output></div>
        <div class="fine">${step(-5, icon("minus", 28), t("less", { n: 5 }))}<input type="range" min="${low}" max="${high}" step="5" value="${at}" aria-label="${t(`method.${o.method}.at`)}" aria-valuetext="${knows ? t("say.degrees", { n: at }) : t("method.unknown")}" style="--inside:linear-gradient(90deg,#5b2a12,#c8500f 55%,#ffb347)">${step(5, icon("plus", 28), t("more_by", { n: 5 }))}</div>
        <button class="key line" data-do="unknown" aria-pressed="${!knows}">${knows ? "" : icon("check", 20)}${t("method.unknown")}</button>`}<p class="told">${turned ? `${t("method.from_now", { was: esc(was) })} ` : ""}${t(`method.${o.method}.how`)}</p></div>`}</div>`,
      `<div class="keys" style="--cols:${c.method ? "2fr 3fr" : "1fr"}">${c.method ? `<button class="key line" data-do="unsay" data-id="${p.key}">${t("method.none")}</button>` : ""}<button class="key red" data-do="say" data-id="${p.key}" ${o.method ? "" : "disabled"}>${!o.method ? t("method.choose") : t("save")}</button></div>`, "broad");
  }
  // A cook of the past. The photo follows the finger on its curve
  story(c, frame) {
    const f = this.food(c.food), rows = this.old(c), read = this.read[c.id], spot = c.spot ?? middle(rows), at = c.out ?? c.ended, still = rows.findLast((r) => r[0] <= at) ?? rows[0], rest = restState(rows, c), high = rest && rows.find((r) => r[0] >= rest.at && core(r, spot) != null), first = high ?? still, row = read ? read.row : first, base = c.out && (read?.time ?? first[0]) > c.out ? still : null, count = sensors(rows), air = oven(rows, c);
    const fact = (b, sub) => `<div><b>${b}</b><span>${sub}</span></div>`, color = c.color ?? this.probes.find((p) => p.key === c.probe)?.color ?? "#2b2b2b", others = this.past.filter((x) => x.food === c.food), named = c.food !== "other";
    const when = `<div class="when" data-k="when"><b>${clock(read?.time ?? high?.[0] ?? at)}</b>${read ? (read.row ? "" : t("not_heard")) : t(high ? "highest" : c.out ? "came_out" : "the_end")}</div>`;
    // What the next one begins with. Whoever says that it was over or under also knows by how much
    const aim = c.aim, begins = named && c.verdict ? (aim == null ? `<p class="quiet">${t(f.rise != null ? "begins.plate" : "begins.pull", { goal: goal(whole1(this.result(c))) })}</p>` : `<div class="again"><span>${t(f.rise != null ? "next.plate" : "next.pull")}</span><button class="key" data-do="shift" data-id="-1" aria-label="${t("one_less")}">${icon("minus", 24)}</button><b>${goal(aim)}</b><button class="key" data-do="shift" data-id="1" aria-label="${t("one_more_degree")}">${icon("plus", 24)}</button></div>`) : "";
    const asks = `<section data-k="asks"><h3>${t(named ? "how_was_it" : "what_was")}</h3>${named ? this.verdicts(c) + begins : `<button class="key" data-do="name" data-id="${c.id}">${t("name_it")}</button>`}<input type="text" name="note" maxlength="300" value="${esc(c.note)}" placeholder="${t("next_time")}" aria-label="${t("next_time")}" enterkeyhint="done"></section>`;
    return frame(food(f), `${others.length > 1 ? `<div class="dates" role="group" aria-label="${t("before")}">${others.map((x) => `<button class="key" data-do="past" data-id="${x.id}" aria-pressed="${x.id === c.id}">${day(x.began)}${others.some((y) => y !== x && day(y.began) === day(x.began)) ? `<br>${clock(x.began)}` : ""}</button>`).join("")}</div>` : ""}<p class="quiet below-title">${[day(c.began), clock(c.began), esc(c.name), esc(c.by)].filter(Boolean).join(", ")}</p><div class="two-sides"><div>${this.stand({ look: f.look, tips: (row ?? first).slice(2, 6), air: row?.[1] ?? 300, spot, probe: color, ghost: base?.slice(2, 6) ?? null, most: count > 1 ? this.most(rows, read?.time ?? first[0]) : null, grey: !row }, row, spot, base, when, c.id)}
      <div class="four-facts">${c.out && c.pulled != null ? fact(degrees(c.pulled), t("came_out_at")) : ""}${fact(degrees(c.peak), t(this.highest(c)))}${fact(span(at - c.began), t(c.seen === false ? "measured" : "in_heat"))}${c.heat != null ? fact(goal(c.heat), t(`method.${c.method}`)) : air != null ? fact(degrees(5 * Math.round(air / 5)), t("oven")) : ""}${c.out ? fact(span((c.bare ?? c.ended) - c.out), t("rested")) : ""}</div>${asks}</div>
      <div><div class="card inner">${this.chips(c, count)}<div class="chart" data-host="chart" data-old="${c.id}" data-id="${c.probe}" data-k="chart ${c.id}"></div>${this.tabs(c.id, c, true)}</div>${this.noted(c)}
      <section class="stack"><button class="key line" data-do="table" data-id="${c.id}">${t("save_table")}</button><button class="key line" data-do="sure" data-id="${c.id}">${t("delete_cook")}</button></section></div></div>`, "", "broad");
  }
  // Only what has to be read from three metres away
  far() {
    const on = this.active, now = this.time(), shows = (p) => this.reads(p), most = Math.max(1, ...on.map((p) => degrees(shows(p) ?? 0).length - 1));   // all as large as the longest allows
    return `<div class="far ${on.length > 1 ? "pair" : ""}" style="--across:${Math.ceil(Math.sqrt(on.length))};--n:${most}" role="dialog" aria-modal="true" aria-label="${t("far.open")}" data-k="far" ${on.length > 3 ? `data-many="${on.length}"` : ""}>${this.lost ? this.gone() : ""}${on.map((p) => {
      const c = this.cooks[p.key], stage = this.stage(p, c), f = c?.forecast, rough = f && (f.rough || f.likely - now < 60), rest = c?.out && now - c.out > 180 ? restState(this.rows(p, c), c, now) : null, over = c?.alert != null && !c.out && p.core >= c.alert, aim = c?.alert != null && goal(c.alert), heard = t("heard", { ago: ago(this.age(p) ?? 0) });
      const does = c?.out && !c.bare ? (rest?.state === "past" ? t("rest.past") : rest?.state === "top" ? t(this.carves(c, rest.highest) ? "rest.carve" : "rest.top") : t("rest.rising")) : "";
      const said = stage === "docked" ? [word("docked"), "wide"] : stage === "quiet" ? [heard, "amber wide"] : c?.bare ? [t("highest_out", { degrees: degrees(c.pulled) }), "wide"] : stage === "reached" ? [this.asks(c), "wide"] : stage === "going" ? [word("going"), "amber wide"] : stage === "stalled" ? [t("stalled_for", { span: span(now - (c.still ?? now)) }), "wide"] : over ? [t("reached_goal", { goal: aim }), "wide"] : does ? [does, "wide"]
        : f && c.alert != null && f.late - now > 60 ? (vague(f) ? [t("not_before", { clock: clock(900 * Math.floor(f.early / 900)) }), "wide"] : [rough ? spans(f.early - now, f.late - now) : ahead(f.likely - now), rough ? "wide" : ""]) : [p.rate == null ? "&nbsp;" : t("pace_in_10", { more: pace(p.rate) }), "wide"];
      const list = [aim && !c.out && stage !== "reached" ? (over ? aim : t("to_goal", { goal: aim })) : "", c?.out && !c.bare ? t("resting_for", { span: span(now - c.out) }) : "", stage === "reached" && this.quiet(p) ? heard : "", p.air != null && !/quiet|docked/.test(stage) && !c?.bare ? `${t("air")} ${degrees(p.air)}` : ""].filter(Boolean), value = shows(p);
      return `<section class="wall ${stage === "reached" ? "reached" : ""} ${this.stale(p, c)}" data-k="${p.key}" aria-label="${esc(this.spoken(p, c))}"><div class="who-is">${badge(p)}${esc(this.name(p))}</div><div class="temp">${big(value)}</div><div class="now ${said[1]}" style="--l:${plain(said[0])}">${said[0]}</div>${stage === "reached" ? `<button class="key white" data-do="${c.wraps ? "wrapped" : "out"}" data-id="${p.key}">${t(c.wraps ? "kind.wrapped" : "is_out")}</button>` : `<div class="sub">${list.map((one) => `<span>${one}</span>`).join("")}</div>`}</section>`; }).join("") || `<section class="wall"><div class="now wide">${t("far.none")}</div></section>`}
      <button class="close" data-do="close" aria-label="${t("far.close")}">${icon("close", 28)}</button>${this.dozes ? `<p>${t("far.dozes")}</p>` : ""}${this.toast()}</div>`;
  }
  async wake() { if (this.open?.is !== "far" || this.lock) return; try { const lock = await navigator.wakeLock.request("screen"); if (this.open?.is !== "far") return lock.release(); this.lock = lock; this.dozes = false; lock.addEventListener("release", () => { if (this.lock === lock) this.lock = null; }); } catch { this.dozes = document.visibilityState === "visible"; } this.draw(); }
  sleep() { this.lock?.release().catch(() => {}); this.lock = null; }

  show(open) {
    clearTimeout(this.closing); this.closing = null;
    if (!this.open) this.back = this.root.activeElement;
    this.open = open; this.opened = Date.now(); this.entering = true; this.draw();
  }
  close() {
    if (this.closing || !this.open) return;
    if (this.open.is === "past") {
      const c = this.past.find((x) => x.id === this.open.id), note = this.over.querySelector("[name=note]")?.value.trim(); delete this.read[this.open.id];
      if (c && note != null && note !== (c.note ?? "")) this.review({ note });   // Escape takes the panel away without a word from the field
    }
    const end = () => { this.closing = null; this.open = null; this.shut = Date.now(); this.sleep(); this.draw(); if (this.back?.isConnected && !this.root.activeElement?.closest(".bar")) this.back.focus({ preventScroll: true }); };
    if (this.open.is === "far") return end();
    this.closing = setTimeout(end, 150); this.draw();
  }
  // Finish was pressed and the cook is with the others now, or it was too short for that
  finished() { if (!this.ended) return; const id = this.ended; this.ended = null; if (!this.past.some((c) => c.id === id) && this.bar?.undo) this.say(t("too_short"), { undo: this.bar.undo }); else this.scroller.scrollTo({ top: 0 }); }
  async review(more, id = this.open?.id) {
    const c = this.past.find((x) => x.id === id); if (!c) return false;
    const before = { verdict: c.verdict ?? null, note: c.note ?? "", aim: c.aim ?? null, food: c.food }; Object.assign(c, more); this.draw();
    const done = await this.ask("review", { cook: c.id, verdict: c.verdict ?? null, note: c.note ?? "", ...("aim" in more ? { aim: c.aim } : {}), ...("food" in more ? { food: c.food } : {}) }); if (!done) { Object.assign(c, before); this.draw(); }
    return done;
  }

  async press({ do: what, id, on }) {
    const c = this.cooks[id], p = this.probes?.find((x) => x.key === id), o = this.open;
    if (Date.now() - (this.greasy ?? 0) < GREASY_MS && /^(is|out|back|end|set|free|mark|undo|forget|verdict)$/.test(what)) return;
    if (/^(end|back)$/.test(what) && Date.now() - (this.pulled ?? 0) < 1500) return;
    if (/^(level|nudge|who|mode|thick|way|warmer|unknown|say|unsay|set|free|mark)$/.test(what) && Date.now() - (this.opened ?? 0) < NEW_MS) return;   // the second tap of the finger that chose the food
    if (what === "out" && Date.now() - (this.shut ?? 0) < 1200) return;   // it lies where the key of the panel was
    const pressed = (text) => (this.active.length > 1 && p ? [`${this.name(p, true)}: ${text}`, { undo: { probe: id }, badge: badge(p) }] : [text, { undo: { probe: id } }]);
    if (what === "drawer") this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
    else if (what === "leave") history.back();
    else if (what === "what") this.show({ is: "what", id, badge: badge(p) });
    else if (what === "close") this.close();
    else if (what === "far") { this.show({ is: "far" }); this.wake(); }
    else if (what === "which") { this.shown = id; this.draw(); if (on) this.wrap.querySelector(".which").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }); }
    else if (what === "is") {
      const f = this.food(on), alert = c?.plate ?? c?.alert, fits = alert == null || (alert >= f.span[0] && alert <= f.span[1] && (c.plate == null || f.rise != null));
      if (c?.food === on && !c.auto) return this.close();
      if (o) { this.open = null; this.closing = null; }
      const fresh = !c || c.auto; if (fresh) this.scroller?.scrollTo({ top: 0 });
      const done = await (!fresh ? this.ask("change", { probe: id, food: on, ...(fits ? {} : { alert: null }) }, pressed(c.food === "other" && alert == null ? food(f) : t(alert == null ? "changed_to" : fits ? "changed_to.still" : "changed_to.unfit", { food: food(f), goal: alert == null ? "" : goal(alert) }))) : this.ask("start", { probe: id, food: on, phones: this.mine ? [this.mine] : [] }, pressed(t("started", { food: food(f) }))));
      if (done && on !== "other" && (fresh || !fits)) this.aim(id, on);   // a quick cook asks nothing
    }
    else if (what === "target") { if (c && !c.out) this.aim(id); }
    else if (what === "level" || what === "nudge") { const input = this.over.querySelector("input[type=range]"); input.value = what === "level" ? id : Math.round(shown(o.at)) + Number(id); o.at = inside(Number(input.value)); this.draw(); }
    else if (what === "mode") { const plate = id === "plate", rise = Math.min(MOST, this.cooks[o.id].rise ?? this.food(this.cooks[o.id].food).rise); if (o.plate !== plate) { const [low, high] = this.food(this.cooks[o.id].food).span; o.at = Math.max(low, Math.min(high, whole1(o.at + (plate ? rise : -rise)))); o.plate = plate; this.draw(); } }
    else if (what === "thick") { const cm = Number(id) * 2.54; o.thick = o.thick != null && Math.abs(o.thick - cm) < 0.1 ? null : cm; this.draw(); }
    else if (what === "method") {   // it begins with what was said, or with how this food was cooked the last time
      const last = this.past.find((x) => x.food === c.food && x.method), said = c.method ? c : last ?? {}; if (c.out) return;
      this.show({ is: "method", id, badge: badge(p), method: said.method ?? null, heat: said.heat ?? null, guess: said.heat ?? this.guess(said.method) });
    }
    else if (what === "way") { const guess = this.cooks[o.id].method === id && this.cooks[o.id].heat != null ? this.cooks[o.id].heat : this.guess(id); if (o.method !== id) Object.assign(o, { method: id, heat: guess, guess }); this.draw(); }
    else if (what === "warmer") { const [low, high] = this.menu.methods[o.method], v = 5 * Math.round(shown(o.heat ?? o.guess) / 5) + (o.heat == null ? 0 : Number(id)); o.guess = o.heat = Math.max(low, Math.min(high, inside(v))); this.draw(); }
    else if (what === "unknown") { o.heat = o.heat == null ? o.guess : null; this.draw(); }
    else if (what === "say" || what === "unsay") { const { method, heat } = what === "say" ? o : { method: null, heat: null }; this.close(); if (method !== c.method || heat !== c.heat) this.ask("change", { probe: id, method, heat }, pressed(method ? `${t(`method.${method}`)}${heat == null ? "" : `, ${goal(heat)}`}` : t("method.none"))); }
    else if (what === "who") { o.phones = o.phones.includes(id) ? o.phones.filter((x) => x !== id) : [...o.phones, id]; this.draw(); }
    else if (what === "set" || what === "free") { const { at, phones, plate, thick } = o, out = plate ? whole1(at - Math.min(MOST, c.rise)) : at; this.close(); this.ask("change", { probe: id, ...(what === "free" ? { alert: null } : plate ? { plate: at } : { alert: at }), phones, ...(this.food(c.food).cut ? { thick } : {}) }, pressed(what === "set" ? plate && phones.length ? t("on_plate", { goal: goal(at) }) : t(phones.length ? "rings_at.said" : "target.mute", { goal: goal(out) }) : t("no_target"))); }
    else if (what === "out") { this.pulled = Date.now(); this.ask("out", { probe: id }, pressed(t("out_at", { clock: clock(this.time()) }))); }
    else if (what === "back") { const over = c?.alert != null && p?.core >= c.alert, dish = c?.food, next = over && c.onward; if (await this.ask("back", { probe: id }, pressed(next ? t("back_in.next", { goal: goal(next) }) : t(over ? "back_in.free" : "back_in"))) && over && !next) this.aim(id, dish); }   // the old target lies behind it, so it asks for a new one
    else if (what === "end") { if (o) this.close(); this.ended = c.id; if (!await this.ask("end", { probe: id }, pressed(t(on ? "stopped" : "finished")))) this.ended = null; }
    else if (what === "again") { const [asked, more, bar] = this.bar.again; if (asked === "end") this.ended = this.cooks[more.probe]?.id; this.ask(asked, more, bar ?? [t("saved")]); }
    else if (what === "undo") { const { probe, press, mark, kind } = this.bar.undo; if (o && o.is !== "far") this.close();
      if (mark) { const at = this.cooks[mark]?.marks.filter((m) => m.kind === kind).at(-1)?.at; if (at) this.ask("unmark", { probe: mark, at }, [t("taken_back")]); } else this.ask("undo", { probe, ...(press ? { press } : {}) }, [t("taken_back")]); }
    else if (what === "note") this.show({ is: "note", id, badge: badge(p) });
    else if (what === "wrapped" || (what === "mark" && id === "wrapped" && this.cooks[o?.id]?.wraps && !this.cooks[o.id].out)) {   // the target was only the moment to wrap it
      const probe = what === "wrapped" ? id : o.id, { onward } = this.cooks[probe]; if (o) this.close();
      this.ask("mark", { probe, kind: "wrapped", text: "" }, [onward == null ? t("kind.wrapped") : t("wrapped.next", { goal: goal(onward) }), { undo: { probe }, badge: this.active.length > 1 ? badge(this.probes.find((x) => x.key === probe)) : "" }]);
    }
    else if (what === "mark" || what === "write") {
      const text = what === "write" ? this.over.querySelector("[name=noted]").value.trim() : ""; if (what === "write" && !text) return this.over.querySelector("[name=noted]").focus();
      const kind = text ? "other" : id, probe = o.id; this.close(); this.ask("mark", { probe, kind, text }, [t("noted", { text: text || t(`kind.${kind}`) }), { undo: { mark: probe, kind }, badge: this.active.length > 1 ? badge(this.probes.find((x) => x.key === probe)) : "" }]);
    }
    else if (what === "unmark") this.ask("unmark", { probe: id, at: Number(on) });
    else if (what === "line") { const line = /^\d$/.test(id) ? Number(id) : id; this.dark = new Set(this.dark); if (!this.dark.delete(line)) this.dark.add(line); this.draw(); }
    else if (what === "view") { this.views[id] = on; this.draw(); }
    else if (what === "past") this.show({ is: "past", id });
    else if (what === "verdict") {
      const old = this.past.find((x) => x.id === on), verdict = old.verdict === id ? null : id, [low, high] = this.food(old.food).span, next = verdict === "under" || verdict === "over" ? Math.max(low, Math.min(high, whole1(this.result(old) + (verdict === "under" ? 5 : -5)))) : null;
      this.review({ verdict, aim: next }, on); if (!o && verdict) this.show({ is: "past", id: on });   // there somebody says by how much, and writes a note
    }
    else if (what === "shift") { const old = this.past.find((x) => x.id === o.id), [low, high] = this.food(old.food).span; this.review({ aim: Math.max(low, Math.min(high, inside(Math.round(shown(old.aim)) + Number(id)))) }); }
    else if (what === "name") this.show({ is: "name", id });
    else if (what === "named") { this.show({ is: "past", id }); this.review({ food: on }, id); }
    else if (what === "hush") { (this.hushed ??= new Set()).add(id); this.draw(); }
    else if (what === "tall") { this.tall = !this.tall; this.draw(); if (this.tall) this.wrap.querySelector(".curve")?.scrollIntoView({ block: "start" }); else this.scroller.scrollTo({ top: 0 }); }
    else if (what === "table") { const old = this.past.find((x) => x.id === id), rows = this.old(old); if (await hand(table(old, rows, food(this.food(old.food))))) this.say(t("saved")); }
    else if (what === "sure") this.show({ is: "forget", id });
    else if (what === "keep") this.show({ is: "past", id: o.id });
    else if (what === "forget") { this.close(); this.ask("forget", { cook: id }, [t("deleted")]); }
    else if (what === "all") { this.all = true; this.draw(); }
    else this.manage(what, id, on, p);
  }
  // What the page suggests for a way to cook, in Celsius in whole tens. What this food had there the last time comes first
  guess(method) { const span = this.menu.methods?.[method], food = this.cooks[this.open?.id]?.food; if (!span) return null; return this.past.find((x) => x.food === food && x.method === method && x.heat != null)?.heat ?? inside(inCelsius() ? 10 * Math.round(shown(span[2]) / 10) : span[2]); }
  // The panel for the target. It begins with the target there is, or the one of the last time
  aim(id, dish = this.cooks[id].food) {
    const c = this.cooks[id], f = this.food(dish), p = this.probes.find((x) => x.key === id), [low, high] = f.span, set = c?.plate ?? c?.alert, fits = c?.food === dish && set >= low && set <= high, plate = f.rise != null && (!fits || c.plate != null);
    const at = Math.min(high, Math.max(low, (fits ? set : null) ?? this.wish(dish) ?? whole1(f.marks[f.usual ?? 0]?.[1] ?? Math.max(130, (p.core ?? 100) + 20))));
    this.show({ is: "target", id, badge: badge(p), at, plate, thick: c?.thick ?? null, phones: c?.alert != null || c?.phones.length || !this.mine ? [...(c?.phones ?? [])] : [this.mine] });
  }
}
customElements.get("chefiq-page") ?? customElements.define("chefiq-page", ChefiqPage);
