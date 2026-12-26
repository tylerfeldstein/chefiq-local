// The page of Chef iQ (local): what is cooking, as Home Assistant's panel <chefiq-page>.
//
// One photo of the food, cut open where the probe sits, with the measured numbers standing on the needle; above it the temperature that a chef
// reads from across the kitchen, below it the curves. Reading back in the curves takes the photo along. Everything comes from the integration over
// Home Assistant's own connection (docs/developers says what the two tell each other). manage.js has the screens for thermometers, phones, reach and
// settings, food.js draws the photos, chart.js the curves, numbers.js knows every derived number and words.js every word.
//
// The files are served from a folder whose name changes with their content, so a browser may keep them for ever.
import { chart, differs } from "./chart.js";
import { ASPECT, NEEDLE, albedo, free, idle, picture } from "./food.js";
import { manage } from "./manage.js";
import { agree, air15, core, dips, edge, hope, middle, rate, restState, sensors, trend, whole } from "./numbers.js";
import { badge, esc, icon, shape, stageOf } from "./parts.js";
import { hand, table } from "./table.js";
import { ago, ahead, between, by, clock, day, degrees, food, goal, inside, language, mark, more, pace, percent, range, shown, shownBy, signature, span, spans, speak, spoken, t, told } from "./words.js";
import { styles } from "./styles.js";

const PREFIX = "chefiq_local/";
const UNDO_MS = 10000;      // how long the way back is shown
const GREASY_MS = 600;      // a second touch this soon after a press is the same wet finger
const OLD = 60, QUIET = 180;   // seconds without a reading: amber, and then the number no longer counts
const SLOW_MS = 5000;       // an answer that takes longer may never come
const SILENT_MS = 20000;    // the server speaks every 5 seconds. After this long without a word the connection is gone, whatever it says itself
const COLOURS = ["#8468e8", "#f573b0", "#35b7e6", "#ffe529"], AIR = "#ee6c10";
const KINDS = ["turned", "basted", "wrapped", "off_heat", "on_heat", "heat"], VERDICTS = ["under", "right", "over"];
const imagined = (v) => [0, 3, 10, 26].map((d) => v + d);   // the sensors in food that is v in the middle

const face = new FontFace("Commissioner", `url(${new URL("./fonts/commissioner.woff2", import.meta.url)})`, { weight: "300 800", display: "swap" });
face.load().then((loaded) => document.fonts.add(loaded), () => {});   // without it the page uses Home Assistant's own font

const word = (stage) => t(`stage.${stage}`);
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

class ChefiqPage extends manage(HTMLElement) {
  trails = {}; foods = []; phones = []; past = []; stations = []; probes = null; cooks = {}; stages = {}; skew = 0;
  open = null; bar = null; views = {}; read = {}; dark = new Set(["past"]); shown = null;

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
  get warm() { const now = this.time(); return (this.probes ?? []).filter((p) => this.cooks[p.key] || (p.heard && p.core != null && now - p.heard < 600)).sort((a, b) => a.number - b.number); }
  // A cold one that went silent with nothing on it was put away, and that is no trouble
  get active() { return this.warm.filter((p) => !this.done(p) && (this.cooks[p.key] || !this.quiet(p) || p.core > 90 || p.air > 100)); }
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
    root.addEventListener("input", (e) => { if (e.target.type === "range") { this.open.at = inside(Number(e.target.value)); this.draw(); } else if (e.target.type === "color") { this.open.color = e.target.value.toLowerCase(); this.draw(); } });
    root.addEventListener("change", (e) => { if (e.target.name === "note") this.review({ note: e.target.value.trim() }); });
    root.addEventListener("keydown", (e) => { for (const el of [this.page, this.screen]) el.removeAttribute("data-touch"); if (e.key === "Escape" && this.open) this.close(); else if (e.key === "Enter" && e.target.dataset?.enter) this.press({ do: e.target.dataset.enter, id: e.target.dataset.id }); else if (e.key === "Tab" && this.open) this.around(e); });
    this.scroller.addEventListener("scroll", () => { this.uncover(); const head = this.wrap.querySelector(".solo > .head"), more = this.wrap.querySelector("[data-k=more]"), past = this.scroller.scrollTop > (head ? head.offsetHeight - 30 : more ? more.offsetTop - this.scroller.offsetTop - 90 : 1e9); if (past !== this.scrolled) { this.scrolled = past; this.draw(); } }, { passive: true });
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
    this.page.classList.toggle("whole", !!this.whole); this.over.classList.toggle("away", !!this.closing);
    lay(this.top, this.lost && !far ? this.gone() : "");
    lay(this.wrap, this.body()); lay(this.under, this.dock());
    lay(this.over, this.sheet() + this.toast()); lay(this.screen, far ? this.far() : "");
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
    const rows = old ? this.old(c) : this.trails[id] ?? [], last = !old && c ? this.last(c) : null, view = this.view(old ?? id, c), height = !old && this.wide && this.active.length === 1 ? el.clientHeight : this.w >= 600 && this.h < 600 ? this.scroller.clientHeight - 104 : undefined;   // no higher than what can be seen of it
    const count = old ? sensors(rows) : p.sensors ?? 4, sign = [rows.length, rows[0]?.[0], rows.at(-1)?.[0], view, [...this.dark], el.clientWidth, height, count, signature(), c?.alert, c?.out, c?.bare, c?.forecast?.at, c?.marks?.length, JSON.stringify(c?.rest ?? 0), last?.id, this.lost, p?.docked].join();
    if (el.drawn === sign || !rows.length) return;
    chart(el, { rows, sensors: count, spot: c ? c.spot ?? null : null, target: c?.alert ?? null, forecast: old || !c ? null : c.forecast, out: c?.out ?? null, bare: c?.bare ?? null, began: c?.began ?? null, seen: c?.seen ?? true, pulled: c?.pulled ?? null, id: c?.id ?? id, marks: c?.marks ?? [], rest: c?.rest ?? null, said: c?.said ?? [],
      gaps: old ? (c.gaps ?? []).map(([a, b]) => [c.began + a, c.began + b]) : null, now: old ? rows.at(-1)[0] : this.time(), past: last ? { rows: this.old(last), name: food(this.food(last.food)), day: day(last.began), out: last.out } : null,
      hidden: this.dark, view: view === "own" ? null : view, live: !old, docked: !old && !!p.docked, stopped: this.lost, height, onread: (row, time, ahead) => this.reading(old ?? id, row, time, ahead), onview: (name) => { this.views[old ?? id] = name ?? "own"; this.draw(); } });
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
    const on = this.active;
    if (!on.length) return this.empty() + this.wanted() + this.earlier() + this.links();
    if (on.length === 1) return this.solo(on[0]) + this.wanted() + this.beside() + this.earlier() + this.links();
    if (this.w >= 700) return `<div class="pair-wide" style="--n:${on.length === 2 || this.w < 1100 ? 2 : on.length === 4 ? 2 : 3}">${on.map((p) => this.half(p)).join("")}</div>${this.wanted()}${this.beside()}${this.earlier()}${this.links()}`;
    const p = this.chosen(on), c = this.cooks[p.key], says = this.says(p, c);
    return `${on.map((x) => this.duo(x)).join("")}<section class="probe" data-k="more" aria-label="${esc(p.name)}"><nav class="which ${on.length > 3 ? "many" : ""}" style="--n:${on.length}" aria-label="${t("which")}">${on.map((x) => this.tab(x, x === p)).join("")}</nav>
      ${c ? this.scene(p, c) : ""}${says ? `<p class="says">${says}</p>` : ""}${this.facts(p, c)}${this.card(p, c)}</section>${this.wanted()}${this.beside()}${this.earlier()}${this.links()}`;
  }
  beside() { const free = this.warm.filter((p) => this.done(p)); return free.length ? `<div class="card" data-k="beside"><ul class="probes">${free.map((p) => this.spare(p)).join("")}</ul></div>` : ""; }
  chosen(on) { return on.find((x) => x.key === this.shown) ?? on[0]; }
  // While the cards are scrolled away, this says whose turn it is
  tab(p, on) {
    const c = this.cooks[p.key], stage = this.stage(p, c), says = /reached|quiet|docked/.test(stage);
    return `<button class="key ${says ? stage : ""}" data-do="which" data-id="${p.key}" aria-pressed="${on}" aria-label="${esc(`${p.name}, ${this.name(p)}, ${degrees(p.core)}${says ? `, ${word(stage)}` : ""}`)}">${badge(p)}<span><strong>${degrees(p.core)}</strong><span>${says ? shape(stage) + word(stage) : esc(this.name(p, true))}</span></span></button>`;
  }
  name(p, short) { const c = this.cooks[p.key]; return !c || c.food === "other" ? p.name : food(this.food(c.food), short); }

  solo(p) {
    const c = this.cooks[p.key], stage = this.stage(p, c);
    return `<section class="probe solo ${stage === "reached" ? "reached" : ""} ${this.stale(p, c)} ${c ? "" : "asks"}" data-k="${p.key}" aria-label="${esc(this.spoken(p, c))}">${this.strip(p, c, true)}${this.head(p, c)}${c ? this.scene(p, c) + this.facts(p, c) : `${this.facts(p, c)}`}
      ${c && this.still ? this.keys(p, c) : ""}${c ? "" : `<div class="card what" data-k="what"><h2>${t("what")}</h2>${this.dishes(p)}</div>`}${this.card(p, c)}</section>`;
  }
  stale(p, c) { return (p.docked || this.quiet(p)) && !c?.bare ? "stale" : ""; }
  half(p) {
    const c = this.cooks[p.key], stage = this.stage(p, c);
    return `<section class="probe ${stage === "reached" ? "reached" : ""} ${this.stale(p, c)}" data-k="${p.key}" aria-label="${esc(this.spoken(p, c))}">${this.strip(p, c, p === this.active[0])}${this.head(p, c)}${c ? this.scene(p, c) : ""}${this.facts(p, c)}${c ? this.keys(p, c) : `<div class="keys">${this.asks(p)}</div>`}${this.card(p, c)}</section>`;
  }
  asks(p) { return `<button class="key" data-do="is" data-id="${p.key}" data-on="other">${t("quick")}</button><button class="key red" data-do="what" data-id="${p.key}">${t("choose")}</button>`; }
  // One of several on a phone: what has to be seen without scrolling, and its own keys. A tap on it opens the rest below
  duo(p) {
    const c = this.cooks[p.key], stage = this.stage(p, c), row = this.rows(p, c).at(-1);
    return `<section class="duo ${stage === "reached" ? "reached" : ""} ${this.stale(p, c)}" data-k="${p.key}" aria-label="${esc(`${p.name}, ${this.name(p)}`)}">${this.strip(p, c, p === this.active[0])}${c ? `<div class="thumb">${this.photo({ look: this.food(c.food).look, tips: (row ?? [0, 0, ...p.tips]).slice(2, 6), air: row?.[1] ?? p.air, spot: c.spot ?? middle(this.rows(p, c)), probe: p.color, small: true, grey: stage === "quiet" })}</div>` : ""}
      <button class="look" data-do="which" data-id="${p.key}" data-on="look" aria-label="${esc(`${this.spoken(p, c)} ${t("show_curves")}`)}">${this.temp(p, c)}${this.row(p, c, true)}</button><div class="keys" style="--cols:${c ? this.cols(c) : "1fr 1fr"}">${c ? this.main(p, c) : this.asks(p)}</div></section>`;
  }

  // The first one on the page has the key that opens Home Assistant's side bar, where that is hidden
  get drawer() { const { dockedSidebar, kioskMode, auth } = this.home; return (this.slim || dockedSidebar === "always_hidden") && !kioskMode && !auth?.external?.config?.hasSidebar; }
  drawerKey() { return this.drawer ? `<button class="round" data-do="drawer" aria-label="${t("drawer")}">${icon("menu")}</button>` : ""; }
  corner() { return `<div class="corner">${this.drawerKey()}${this.menu?.manage && this.probes ? `<button class="round" data-do="go" data-id="settings" aria-label="${t("settings")}">${icon("tune")}</button>` : ""}</div>`; }
  strip(p, c, first) {
    const age = this.age(p), key = first ? this.drawerKey() : "", mini = this.scrolled && !this.wide && this.active.length === 1;
    const old = age > OLD, says = age == null || this.quiet(p) ? "" : `<span class="age ${old ? "old" : ""}">${old ? t("heard", { ago: ago(age) }) : age < 20 ? t("just_now") : t("seconds_ago", { n: 10 * Math.round(age / 10) })}</span>`;
    return `<header class="strip ${key ? "back" : ""}">${key}<button class="name" data-do="what" data-id="${p.key}" aria-label="${esc(c ? t("change_what", { probe: p.name, food: this.name(p) }) : t("say_what", { probe: p.name }))}">${badge(p)}<b>${esc(this.name(p))}</b>${icon("down", 18)}</button>
      ${mini && !(p.docked && !c?.bare) ? `<span class="mini" data-k="mini">${degrees(c?.bare ? c.peak : p.core)}</span>` : says}<button class="round" data-do="far" data-on="${p.key}" aria-label="${t("far.open")}">${icon("large", 24)}</button></header>`;
  }
  temp(p, c) { const v = c?.bare ? c.peak : p.core; return v == null && p.docked ? "" : `<div class="temp ${degrees(v ?? 0).length > 3 ? "long" : ""}">${big(v)}${c?.bare ? `<small>${t("highest")}</small>` : ""}</div>`; }
  head(p, c) { const says = this.says(p, c); return `<div class="head">${this.temp(p, c)}${this.row(p, c)}${says ? `<p class="says">${says}</p>` : ""}</div>`; }

  // Left what comes next: the time, the action, or how far it rose. Right the target and the stage
  row(p, c, plain) {
    const now = this.time(), stage = this.stage(p, c), f = c?.forecast, what = `<span>${shape(stage)}${word(stage)}</span>`, tag = plain ? "div" : "button", press = plain ? "" : `data-do="target" data-id="${p.key}"`;
    const left = (b, sub, kind = "") => `<div class="left"><b class="${kind}">${b}</b><span>${sub}</span></div>`, over = c?.alert != null && p.core >= c.alert, aim = c?.alert != null && goal(c.alert);
    const target = c?.alert != null ? `<${tag} class="goal" ${press} aria-label="${t("target.now", { goal: aim, stage: word(stage) })}"><b>${over || stage === "reached" ? aim : t("to_goal", { goal: aim })}</b>${stage === "reached" ? `<span>${t("is_target")}</span>` : what}</${tag}>` : c ? `<${tag} class="goal" ${press}><b class="word">${t("no_target")}</b>${what}</${tag}>` : "";
    const rises = p.rate == null ? left(t("measuring"), t("pace_soon"), "wide") : left(pace(p.rate), t("in_10"));
    if (stage === "quiet") return `<div class="row">${left(p.heard ? ago(this.age(p)) : t("stage.quiet"), c?.out ? t("closer") : t("last_heard", { when: p.heard ? clock(p.heard) : t("never") }), "amber wide")}${c?.out ? `<div class="goal"><b class="word">${t("out_for", { span: span(now - c.out) })}</b>${what}</div>` : target || `<div class="goal"><b class="word">${t("stage.quiet")}</b><span>${shape("quiet")}${t("out_of_reach")}</span></div>`}</div>`;
    if (stage === "docked") return `<div class="row">${left(word("docked"), p.battery == null ? "" : t("battery.at", { n: percent(p.battery) }), "wide")}${c?.out ? `<div class="goal"><b class="word">${t("out_for", { span: span(now - c.out) })}</b></div>` : aim ? target.replace(what, `<span>${t("target")}</span>`) : ""}</div>`;
    if (!c) return `<div class="row">${rises}</div>`;
    if (c.out) {
      const rest = now - c.out > 180 ? restState(this.rows(p, c), c, now) : null, x = c.bare ? null : hope(c.rest, rest), up = c.pulled == null ? null : c.bare ? c.peak - c.pulled : p.core == null ? null : p.core - c.pulled;
      return `<div class="row">${up == null ? left(t("stage.resting"), t("since", { clock: clock(c.out) })) : left(more(up, 1), plain && x ? `${t("since_out_top", { range: range(x.low, x.high) })}${this.summit(c, x)}` : t("since_out", { degrees: degrees(c.pulled) }))}<div class="goal"><b class="word">${now - c.out < 60 ? t("just_out") : t(c.bare ? "rested_for" : "resting_for", { span: span((c.bare ?? now) - c.out) })}</b>${c.bare ? `<span>${shape("bare")}${word("bare")}</span>` : rest?.state ? `<span>${shape(rest.state)}${t(`rest.${rest.state}`)}</span>` : what}</div></div>`;
    }
    if (stage === "reached") return `<div class="row">${left(word("reached"), this.quiet(p) ? t("last_heard", { when: ago(this.age(p)) }) : t("it_reached", { goal: aim }), word("reached").length > 11 ? "wide" : "")}${target}</div>`;
    if (c.alert == null) return `<div class="row">${rises}${target}</div>`;
    if (over) return `<div class="row">${left(t("reached_goal", { goal: aim }), t("one_more"), "wide")}${target}</div>`;
    if (f && f.late - now < 60) return `<div class="row">${left(t("any_moment"), t("almost", { goal: aim }), "wide")}${target}</div>`;
    if (!f) return `<div class="row">${stage === "stalled" ? left(word("stalled"), t("stall_long"), "wide") : left(t("warming"), t("time_soon"), "wide")}${target}</div>`;
    const ready = t("ready", { when: between(f.early, f.late) });
    return `<div class="row">${f.rough || f.likely - now < 60 ? left(spans(f.early - now, f.late - now), ready, "wide") : left(ahead(f.likely - now), ready)}${target}</div>`;
  }
  // When that will be, as fine as anybody can know it
  summit(c, x) { const at = 300 * Math.round((c.out + x.after) / 300); return at > this.time() ? ` ${t("about", { what: clock(at) })}` : ""; }
  // One line more, only when there is something that a chef has to know
  says(p, c) {
    if (!c || this.quiet(p)) return "";
    if (c.bare) return t("says.bare"); if (p.docked) return t("says.docked");
    if (c.out && c.by_itself) return `${t("says.by_itself", { clock: clock(c.out) })}<button data-do="back" data-id="${p.key}">${t("not_out")}</button>`;
    if (p.missing?.length) return t("says.missing", { list: p.missing.join(", "), n: p.missing.length });
    const rest = c.forecast?.rest; if (rest) return t("after_rest", { range: range(rest.low, rest.high) });
    if (!c.out && c.alert != null && c.stage !== "reached" && p.air != null && p.air <= c.alert && this.time() - c.began > 2700) return t("says.cool", { air: degrees(p.air), goal: goal(c.alert) });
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
    const when = read ? `<div class="when" data-k="when"><b>${clock(read.time)}</b>${row ? (this.time() - read.time < 3600 ? ago(this.time() - read.time) : "") : ahead ? t("expected", { what: degrees(read.ahead) }) : t("not_heard")}</div>` : base && !grey ? `<div class="ring" data-k="ring"><i></i> ${t("when_out")}</div>` : "";
    return this.stand({ look, tips, air, spot, probe: (c?.bare || p.docked) && !read ? null : p.color, ghost: base?.slice(2, 6) ?? null, most: c ? this.most(rows, read?.time ?? Infinity) : null, grey, steam: !!c?.out && !read && this.time() - c.out < 300 && !grey }, row, spot, base, when, p.key, read ? [] : p.missing);
  }
  // The numbers stand on the needle where the sensors are. Every other one hangs below it, so that they never touch. A sensor that says it has no
  // reading stands there empty
  stand(shows, row, spot, base, when, k, missing = []) {
    const at = ([x, y]) => `left:${(x * 100).toFixed(2)}%;top:${(y * 100).toFixed(2)}%`, place = (v, xy, i, name, colour, was) => {
      const none = missing.includes(i + 1), side = `${i % 2 ? "under" : "up"} ${i === spot ? "core" : ""} ${none ? "blank" : ""}`;
      if (v == null && !none) return "";
      return `<i class="dot ${side}" style="${at(xy)};--c:${colour}">${name}</i><span class="value ${side}" style="${at(xy)}">${none ? t("no_reading") : `${i === 4 ? degrees(v) : degrees(v, 1)}${was != null ? `<small>${more(v - was)}</small>` : i === 4 ? `<small>${t("air.small")}</small>` : ""}`}</span>`; };
    const values = row ? [0, 1, 2, 3].map((i) => place(row[2 + i], NEEDLE.tips[i], i, i + 1, COLOURS[i], base?.[2 + i])).join("") + place(row[1], NEEDLE.air, 4, "", AIR) : "";
    return `<div class="scene" data-k="scene ${k}"><div class="frame">${this.photo(shows, k)}<div class="marks-on" aria-hidden="true" data-k="values">${shows.probe == null ? "" : values}</div>${when}</div></div>`;
  }

  facts(p, c) {
    const rows = this.rows(p, c), now = this.time(), list = [], add = (b, sub) => list.push(`<li><b>${b}</b><span>${sub}</span></li>`);
    if (c?.out) {
      const rest = restState(rows, c, now), x = c.bare ? null : hope(c.rest, rest);
      add(degrees(rest?.highest ?? c.peak, 1), t(rest && !rest.heardAll ? "highest_heard" : "highest"));
      if (x) add(range(x.low, x.high), `${t("expected_top")}${this.summit(c, x)}`);
      if (!c.bare && p.air != null) add(degrees(p.air), t(this.quiet(p) ? "air_then" : "air.small")); else add(clock(c.out), t("came_out"));
    } else if (p.docked || this.quiet(p)) {   // what it did when it was last heard says nothing about now
      if (c) add(span(now - c.began), t("in_heat"));
      if (p.air != null) add(degrees(p.air), t("air_then"));
      if (p.battery != null) add(percent(p.battery), t("battery"));
    } else {
      const r = rate(rows, c?.spot) ?? p.rate, how = trend(rows, c?.spot), e = edge(rows, c?.spot);
      if (c?.alert != null && r != null) add(pace(r), how && how !== "steady" ? t(`in_10.${how}`) : t("in_10")); else if (e) add(degrees(e.value), t("at_outside"));
      if (p.air != null) add(degrees(p.air), t("air.small"));
      const since = c?.began ?? p.began; if (since) add(now - since < 30 ? t("span.min", { m: 0 }) : span(now - since), t((c ?? p).seen ? "in_heat" : "measured"));
    }
    return list.length ? `<ul class="facts">${list.join("")}</ul>` : "";
  }

  // ---- the curves ----
  card(p, c) {
    if (!(this.trails[p.key]?.length > 1)) return `<section class="card curve" data-k="curve ${p.key}"><p class="nothing">${t("curve_soon")}</p></section>`;
    return `<section class="card curve" data-k="curve ${p.key}" aria-label="${t("curves")}">${this.chips(c, p.sensors ?? 4)}<div class="chart" data-host="chart" data-id="${p.key}" data-k="chart ${p.key}"></div>${c ? this.tabs(p.key, c) : ""}${c && this.last(c) ? `<div class="chips">${this.chip("past", t("last_time"), "#c9c9c4")}</div>` : ""}${this.deeper(p, c)}</section>`;
  }
  chip(id, name, colour, long = name) { return `<button class="chip" data-do="line" data-id="${id}" aria-pressed="${!this.dark.has(/^\d$/.test(id) ? Number(id) : id)}" aria-label="${long}" style="--c:${colour}"><i></i><span>${name}</span></button>`; }
  // Above the curve, in one line: what each colour is. While a moment is read, the chart puts its values there
  chips(c, count) {
    return `<div class="chips" role="group" aria-label="${t("lines")}">${this.chip("air", t("air"), AIR)}${c?.alert != null ? this.chip("goal", t("target"), "var(--lit)") : ""}${COLOURS.slice(0, count).map((x, i) => (count > 1 ? this.chip(i, i + 1, x, t("sensor", { n: i + 1 })) : this.chip(i, t("middle"), x))).join("")}</div>`;
  }
  tabs(key, c, ended) {
    const list = ended ? ["all", ...(c.out ? ["rest"] : []), "inside"] : [...(c?.out ? ["rest"] : []), "all", "60", "20", "inside"], view = this.view(key, c), rows = ended ? this.old(c) : this.trails[key] ?? [];
    return `<div class="tabs" role="group" aria-label="${t("views")}">${list.filter((id) => id !== "inside" || sensors(rows) > 1).map((id) => `<button class="key" data-do="view" data-id="${key}" data-on="${id}" aria-pressed="${id === view}" ${id !== view && !differs(id, { rows, began: c?.began, now: this.time() }) ? "disabled" : ""}>${t(`view.${id}`)}</button>`).join("")}</div>`;
  }
  // What a chef asks next: how even it is, how steady the oven, and whether the time can be trusted
  deeper(p, c) {
    if (!c) return "";
    const rows = this.rows(p, c), e = c.out ? null : edge(rows, c.spot), air = c.out ? null : air15(rows), move = c.out ? null : agree(c), dipped = c.out ? [] : dips(rows, { from: c.began }), list = [], add = (b, sub) => list.push(`<li><b>${b}</b><span>${sub}</span></li>`);
    if (e) add(more(e.more), t(e.more < 0 ? "outside_cooler" : "outside_middle"));
    if (air) add(degrees(air.average), shownBy(air.swing) < 1 ? t("air_steady") : t("air_swings", { by: by(air.swing) }));
    if (move) add(move.word === "steady" ? t("unchanged") : t(`moved.${move.word}`, { span: span(move.moved) }), t("ready_against", { clock: clock(move.then) }));
    if (dipped.length) add(t("times", { n: dipped.length }), t("air_dipped", { clock: clock(dipped.at(-1).at) }));
    return list.length ? `<ul class="facts deeper">${list.join("")}</ul>` : "";
  }

  // ---- the keys ----
  main(p, c, tag = "") {
    const who = this.active.length > 1 ? `, ${p.name}, ${this.name(p)}` : "", key = (what, name, kind = "", mark = "") => `<button class="key ${kind}" data-do="${what}" data-id="${p.key}" ${who ? `aria-label="${esc(name + who)}"` : ""}>${mark}${name}</button>`, target = key("target", c.alert == null ? t("set_target") : t("target.at", { goal: goal(c.alert) }), c.alert == null && c.food !== "other" && this.active.length === 1 ? "red" : "");
    // Finish stands apart, and never where "It is out" was: a second touch there only opens the note
    if (c.out) return key("end", t("finish"), c.bare ? "red" : "", tag) + key("back", t("back_in"), "apart") + key("note", t("note"));
    if (c.stage === "reached") return target + key("note", t("note")) + key("out", t("is_out"), "white", tag);
    return target + key("note", t("note")) + key("out", t("is_out"), c.stage === "soon" ? "red" : "", tag);
  }
  cols(c) { return c.out ? "4fr 6fr 3fr" : c.stage === "reached" ? "3fr 3fr 6fr" : "5fr 3fr 5fr"; }
  keys(p, c) { return `<div class="keys" style="--cols:${this.cols(c)}">${this.main(p, c)}</div>`; }
  // Where the page has no room for a dock, the keys stand below the photo
  get still() { return this.wide || this.w <= 270; }
  // Of several probes the chosen one has its keys here while the cards are scrolled away
  dock() {
    const on = this.probes && !this.still && !this.managing ? this.active : [], p = on.length === 1 ? on[0] : on.length && this.w < 700 && this.scrolled ? this.chosen(on) : null, c = p && this.cooks[p.key];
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
    const c = this.warm.includes(p) && this.done(p), says = c && p.core > 90 ? t("finished_reads", { food: food(this.food(c.food)), degrees: degrees(p.core) }) : p.docked ? t("stage.docked") : p.heard ? (this.age(p) < 60 ? t("heard_now") : t("last_heard", { when: this.since(p.heard) })) : t("never_heard");
    return `<li data-k="${p.key}">${badge(p)}<span><b>${esc(p.name)}</b><span>${says}</span></span>${c ? `<button class="key" data-do="what" data-id="${p.key}">${t("new_food")}</button>` : p.battery == null ? "" : `<span class="side ${p.battery <= 20 ? "low" : ""}">${t("battery.at", { n: percent(p.battery) })}</span>`}</li>`;
  }
  stowed(p) { return p.dock_seen ? t("docked_at", { when: this.since(p.dock_seen) }) : t("stage.docked"); }
  since(at) { const s = this.time() - at; return s < 86400 ? ago(s) : day(at); }
  dishes(p, chosen) {
    const often = (f) => this.past.filter((c) => c.food === f.id).length;   // what is cooked here comes first
    return `<button class="key quick" data-do="is" data-id="${p.key}" data-on="other" ${chosen ? `aria-pressed="${chosen === "other"}"` : ""}>${icon("play", 26)}<span><b>${t("quick")}</b><span>${t("quick.why")}</span></span></button><h3>${t("or_choose")}</h3><div class="foods">${this.foods.filter((f) => f.id !== "other").map((f, i) => [f, often(f) * 100 - i]).sort((a, b) => b[1] - a[1]).map(([f]) => `<button class="dish" data-do="is" data-id="${p.key}" data-on="${f.id}" ${chosen ? `aria-pressed="${f.id === chosen}"` : ""}><span class="tile">${this.photo({ look: f.look, small: true })}</span><span>${esc(food(f))}</span></button>`).join("")}</div>`;
  }
  highest(c) { return (c.out && c.cut) || c.gaps?.some(([, b]) => c.out && c.began + b > c.out) ? "highest_heard" : "highest"; }
  verdict(c) { return c.verdict ? `<span class="verdict">${(c.verdict === "right" ? icon("check", 20) : shape(c.verdict === "under" ? "past" : "rising"))}${t(`verdict.${c.verdict}`)}</span>` : ""; }
  earlier() {
    if (!this.past.length) return "";
    const list = this.all ? this.past : this.past.slice(0, 6);
    return `<section class="before"><h2>${t("before")}</h2><ul class="past">${list.map((c) => { const f = this.food(c.food), row = this.old(c).findLast((r) => r[0] <= (c.out ?? c.ended));
      return `<li data-k="${c.id}"><button data-do="past" data-id="${c.id}"><span class="tile">${this.photo({ look: f.look, tips: row?.slice(2, 6).map((v) => v ?? c.peak) ?? imagined(c.peak ?? 140), air: 300, spot: c.spot ?? 0, probe: null, small: true })}</span>
        <span><b>${esc(food(f))}</b><span>${day(c.began)}, <i>${span((c.out ?? c.ended) - c.began)}</i></span><span>${c.out && c.pulled != null ? t(`${this.highest(c)}.out`, { out: degrees(c.pulled), top: degrees(c.peak) }) : t("highest.at", { top: degrees(c.peak) })}</span>${this.verdict(c)}</span>${icon("right", 20)}</button></li>`; }).join("")}</ul>${this.past.length > list.length ? `<button class="key line" data-do="all">${t("show_all", { n: this.past.length })}</button>` : ""}</section>`;
  }

  // ---- the panels ----
  frame(title, inner, foot = "", kind = "", label = title) { const o = this.open; return `<div class="shade" data-do="close" data-on="shade"></div><div class="sheet ${kind}" role="dialog" aria-modal="true" aria-label="${esc(label)}" data-k="sheet ${o.is} ${o.id ?? ""}"><div class="title">${o.badge ?? ""}<h2>${esc(title)}</h2><button class="close" data-do="close" aria-label="${t("close")}">${icon("close")}</button></div><div class="body">${inner}</div>${foot ? `<div class="foot">${foot}</div>` : ""}</div>`; }
  sheet() {
    const o = this.open; if (!o || o.is === "far" || !this.probes) return "";
    const p = this.probes.find((x) => x.key === o.id), c = this.cooks[o.id];
    const frame = (title, inner, foot, kind) => this.frame(title, inner, foot, kind, p ? `${p.name}. ${title}` : title);
    if (o.is === "what" && p) return frame(c ? t("what_on", { probe: p.name }) : t("what"), this.dishes(p, c?.food) + (c ? `<section><button class="key line" data-do="end" data-id="${p.key}" data-on="mistake">${t("stop_cook")}</button></section>` : ""), "", "broad");
    if (o.is === "target" && c) return this.target(p, c, frame);
    if (o.is === "note" && c) return frame(t("note"), `<div class="three">${KINDS.map((k) => `<button class="key" data-do="mark" data-id="${k}">${t(`kind.${k}`)}</button>`).join("")}</div>
      <div class="say"><input type="text" name="noted" data-enter="write" maxlength="60" placeholder="${t("kind.other")}" aria-label="${t("kind.other")}" enterkeyhint="done"><button class="key" data-do="write">${t("save")}</button></div>${this.noted(c, p.key, t("so_far"))}`);
    if (o.is === "forget") return frame(t("forget.title"), `<p class="quiet">${t("forget.text")}</p>`, `<div class="keys" style="--cols:1fr 1fr"><button class="key" data-do="keep">${t("keep")}</button><button class="key red apart" data-do="forget" data-id="${o.id}">${t("delete")}</button></div>`);
    const old = this.past.find((x) => x.id === o.id);
    if (o.is === "past" && old) return this.story(old, frame);
    return this.sheets(o, p, c);
  }
  noted(c, id, title = t("notes")) { const list = c.marks ?? []; return list.length ? `<h3 class="over-list">${title}</h3><ul class="noted">${list.toReversed().map((m) => `<li data-k="${m.at}"><b>${esc(m.kind === "other" ? m.text || t("note") : t(`kind.${m.kind}`))}</b><span class="quiet">${clock(m.at)}</span>${id ? `<button class="round" data-do="unmark" data-id="${id}" data-on="${m.at}" aria-label="${t("remove")}">${icon("close", 20)}</button>` : ""}</li>`).join("")}</ul>` : ""; }

  // The slider moves in whole degrees of the unit that is shown; o.at is the same in °F, as it is sent
  target(p, c, frame) {
    const o = this.open, f = this.food(c.food), [low, high] = f.span, at = Math.round(shown(o.at)), names = f.marks.map(([name, v]) => [mark(name), Math.round(shown(v)), v]), stops = Array.from({ length: 9 }, (_, i) => albedo(f.look, low + ((high - low) * i) / 8)).join(), near = names.toSorted((a, b) => Math.abs(a[1] - at) - Math.abs(b[1] - at))[0], exact = near && near[1] === at;
    const rest = c.forecast?.rest, off = c.alert == null ? 99 : o.at - c.alert, last = this.last(c), rose = last ? last.peak - last.pulled : 0, better = last && this.highest(last) !== "highest" ? ".heard" : "", aim = goal(o.at);
    // What it will be when it is eaten stands beside the number, because that is what is chosen here. Always one line, so that nothing moves under the finger
    const later = p.core != null && o.at <= p.core ? t("is_at", { degrees: degrees(p.core) }) : rest && Math.abs(off) <= 8 ? t("after_rest", { range: range(rest.low + off, rest.high + off) }) : rose >= 1 ? t(`as_last${better}`, { degrees: degrees(o.at + rose) }) : t("rise_soon");
    const before = last ? `<li>${[t(rose >= 1 ? `last_out.rose${better}` : "last_out", { out: degrees(last.pulled), top: degrees(last.peak) }), last.verdict && t(`it_was.${last.verdict}`)].filter(Boolean).join(" ")}${last.note ? `<br><b>“${esc(last.note)}”</b>` : ""}</li>` : "";
    const said = `${t("say.degrees", { n: at })}${near && Math.abs(near[1] - at) < 5 ? `, ${exact ? near[0] : t("about", { what: near[0] })}` : ""}`, rings = o.phones.length;
    return frame(t("target.for", { food: food(f) }), `<div class="aim"><div><div class="dial"><div class="frame">${this.photo({ look: f.look, tips: imagined(o.at), air: 300, spot: 0, probe: null }, "dial")}</div><output><small>${t("take_out_at")}</small>${aim}</output><span class="side">${p.core == null ? "" : t("now_at", { degrees: degrees(p.core) })}</span></div>
      <div class="fine"><button class="key" data-do="nudge" data-id="-1" aria-label="${t("one_less")}">${icon("minus", 28)}</button><input type="range" min="${Math.ceil(shown(low) - 0.01)}" max="${Math.floor(shown(high) + 0.01)}" step="1" value="${at}" aria-label="${t("target.temperature")}" aria-valuetext="${esc(said)}" style="--inside:linear-gradient(90deg,${stops})"><button class="key" data-do="nudge" data-id="1" aria-label="${t("one_more_degree")}">${icon("plus", 28)}</button></div><ul class="hints"><li>${later}</li>${before}</ul></div>
      <div><div class="levels">${names.map(([name, v, real]) => `<button class="level" data-do="level" data-id="${v}" aria-pressed="${v === at}"><i style="--c:${albedo(f.look, real)}"></i>${esc(name)}${v === at ? icon("check", 22) : ""}<strong>${goal(inside(v))}</strong></button>`).join("")}</div><div class="who">${this.phones.length ? `<h3>${t("who_rings")}</h3>${this.phones.map((ph) => `<button class="key" data-do="who" data-id="${ph.key}" aria-pressed="${o.phones.includes(ph.key)}">${o.phones.includes(ph.key) ? icon("check", 20) : ""}${esc(ph.name)}</button>`).join("")}<p>${t(rings ? "rings_silent" : "rings_none")}</p>` : `<p>${t(this.menu.manage ? "no_phones" : "no_phones.ask")}</p>${this.menu.manage ? `<button class="key" data-do="go" data-id="phones">${t("choose_phones")}</button>` : ""}`}</div></div></div>`,
      `<div class="keys" style="--cols:${c.alert == null ? "1fr" : "2fr 3fr"}">${c.alert == null ? "" : `<button class="key line" data-do="free" data-id="${p.key}">${t("no_target")}</button>`}<button class="key red" data-do="set" data-id="${p.key}">${t(rings ? "ring_at" : "set_at", { goal: aim })}</button></div>`, "broad");
  }

  // A cook of the past. The photo follows the finger on its curve
  story(c, frame) {
    const f = this.food(c.food), rows = this.old(c), read = this.read[c.id], spot = c.spot ?? middle(rows), at = c.out ?? c.ended, still = rows.findLast((r) => r[0] <= at) ?? rows[0], rest = restState(rows, c), high = rest && rows.find((r) => r[0] >= rest.at && core(r, spot) != null), first = high ?? still, row = read ? read.row : first, base = c.out && (read?.time ?? first[0]) > c.out ? still : null, count = sensors(rows);
    const fact = (b, sub) => `<div><b>${b}</b><span>${sub}</span></div>`, color = c.color ?? this.probes.find((p) => p.key === c.probe)?.color ?? "#2b2b2b";
    const when = `<div class="when" data-k="when"><b>${clock(read?.time ?? high?.[0] ?? at)}</b>${read ? (read.row ? "" : t("not_heard")) : t(high ? "highest" : c.out ? "came_out" : "the_end")}</div>`;
    const asks = `<section data-k="asks"><h3>${t("how_was_it")}</h3><div class="three">${VERDICTS.map((id) => `<button class="key" data-do="verdict" data-id="${id}" aria-pressed="${c.verdict === id}">${t(`verdict.${id}`)}</button>`).join("")}</div><input type="text" name="note" maxlength="300" value="${esc(c.note)}" placeholder="${t("next_time")}" aria-label="${t("next_time")}" enterkeyhint="done"></section>`, fresh = this.open.fresh;
    return frame(food(f), `<p class="quiet below-title">${[day(c.began), clock(c.began), esc(c.name), esc(c.by)].filter(Boolean).join(", ")}</p><div class="two-sides"><div>${this.stand({ look: f.look, tips: (row ?? first).slice(2, 6), air: row?.[1] ?? 300, spot, probe: color, ghost: base?.slice(2, 6) ?? null, most: count > 1 ? this.most(rows, read?.time ?? first[0]) : null, grey: !row }, row, spot, base, when, c.id)}${fresh ? asks : ""}
      <div class="four-facts">${fact(span(at - c.began), t(c.seen === false ? "measured" : "in_heat"))}${c.out && c.pulled != null ? fact(degrees(c.pulled, 1), t("came_out_at")) : ""}${fact(degrees(c.peak, 1), t(this.highest(c)))}${c.out ? fact(span((c.bare ?? c.ended) - c.out), t("rested")) : ""}</div>${fresh ? "" : asks}</div>
      <div><div class="card inner">${this.chips(c, count)}<div class="chart" data-host="chart" data-old="${c.id}" data-id="${c.probe}" data-k="chart ${c.id}"></div>${this.tabs(c.id, c, true)}</div>${this.noted(c)}
      <section class="stack"><button class="key line" data-do="table" data-id="${c.id}">${t("save_table")}</button><button class="key line" data-do="sure" data-id="${c.id}">${t("delete_cook")}</button></section></div></div>`, fresh ? `<button class="key red" data-do="close" data-on="done">${t("done")}</button>` : "", "broad");
  }

  // Only what has to be read from three metres away
  far() {
    const on = this.active, now = this.time();
    return `<div class="far ${on.length > 1 ? "pair" : ""}" style="--across:${Math.ceil(Math.sqrt(on.length))}" role="dialog" aria-modal="true" aria-label="${t("far.open")}" data-k="far" ${on.length > 3 ? `data-many="${on.length}"` : ""}>${this.lost ? this.gone() : ""}${on.map((p) => {
      const c = this.cooks[p.key], stage = this.stage(p, c), f = c?.forecast, rough = f && (f.rough || f.likely - now < 60), rest = c?.out && now - c.out > 180 ? restState(this.rows(p, c), c, now) : null, over = c?.alert != null && !c.out && p.core >= c.alert, aim = c?.alert != null && goal(c.alert), heard = t("heard", { ago: ago(this.age(p) ?? 0) });
      const said = stage === "docked" ? [word("docked"), "wide"] : stage === "quiet" ? [heard, "amber wide"] : c?.bare ? [t("highest_out", { degrees: degrees(c.pulled) }), "wide"] : stage === "reached" ? [word("reached"), ""] : over ? [t("reached_goal", { goal: aim }), "wide"] : c?.out && c.pulled != null && p.core != null ? [t("rise_since", { more: more(p.core - c.pulled, 1) }), "wide"] : f && c.alert != null && f.late - now > 60 ? [rough ? spans(f.early - now, f.late - now) : ahead(f.likely - now), rough ? "wide" : ""] : [p.rate == null ? "&nbsp;" : t("pace_in_10", { more: pace(p.rate) }), "wide"];
      const under = `${aim && !c.out ? `<span>${stage === "reached" ? t("target.at", { goal: aim }) : over ? aim : t("to_goal", { goal: aim })}</span>` : ""}${stage === "reached" ? (this.quiet(p) ? `<span>${shape("quiet")}${heard}</span>` : "") : `<span>${shape(c?.bare ? stage : rest?.state ?? stage)}${!c?.bare && rest?.state ? t(`rest.${rest.state}`) : word(stage)}</span>`}`, value = c?.bare ? c.peak : p.core;
      return `<section class="wall ${stage === "reached" ? "reached" : ""} ${this.stale(p, c)}" data-k="${p.key}" style="--n:${degrees(value ?? 0).length - 1}" aria-label="${esc(this.spoken(p, c))}"><div class="who-is">${badge(p)}${esc(this.name(p))}</div><div class="temp">${big(value)}</div><div class="now ${said[1]}" style="--l:${said[0].length}">${said[0]}</div><div class="sub">${under}</div></section>`; }).join("") || `<section class="wall"><div class="now wide">${t("far.none")}</div></section>`}
      <button class="close" data-do="close" aria-label="${t("far.close")}">${icon("close", 28)}</button>${this.dozes ? `<p>${t("far.dozes")}</p>` : ""}</div>`;
  }
  async wake() { if (this.open?.is !== "far" || this.lock) return; try { const lock = await navigator.wakeLock.request("screen"); if (this.open?.is !== "far") return lock.release(); this.lock = lock; this.dozes = false; lock.addEventListener("release", () => { if (this.lock === lock) this.lock = null; }); } catch { this.dozes = document.visibilityState === "visible"; } this.draw(); }
  sleep() { this.lock?.release().catch(() => {}); this.lock = null; }

  show(open) {
    clearTimeout(this.closing); this.closing = null;
    if (!this.open) this.back = this.root.activeElement;
    this.open = open; this.entering = true; this.draw();
  }
  close() {
    if (this.closing || !this.open) return;
    if (this.open.is === "past") {
      const c = this.past.find((x) => x.id === this.open.id), note = this.over.querySelector("[name=note]")?.value.trim(); delete this.read[this.open.id];
      if (c && note != null && note !== (c.note ?? "")) this.review({ note });   // Escape takes the panel away without a word from the field
    }
    const end = () => { this.closing = null; this.open = null; this.sleep(); this.draw(); if (this.back?.isConnected && !this.root.activeElement?.closest(".bar")) this.back.focus({ preventScroll: true }); };
    if (this.open.is === "far") return end();
    this.closing = setTimeout(end, 150); this.draw();
  }
  // Finish was pressed: the finished cook opens by itself and asks how it was
  finished() { if (!this.ended) return; const id = this.ended; this.ended = null; if (this.past.some((c) => c.id === id)) this.show({ is: "past", id, fresh: true }); else if (this.bar?.undo) this.say(t("too_short"), { undo: this.bar.undo }); }
  async review(more) {
    const c = this.past.find((x) => x.id === this.open?.id); if (!c) return;
    const { verdict = null, note = "" } = c; Object.assign(c, more); this.draw();
    if (!await this.ask("review", { cook: c.id, verdict: c.verdict ?? null, note: c.note ?? "" })) { Object.assign(c, { verdict, note }); this.draw(); }
  }

  async press({ do: what, id, on }) {
    const c = this.cooks[id], p = this.probes?.find((x) => x.key === id), o = this.open;
    if (Date.now() - (this.greasy ?? 0) < GREASY_MS && /^(is|out|back|end|set|free|mark|undo|forget|verdict)$/.test(what)) return;
    if (/^(end|back)$/.test(what) && Date.now() - (this.pulled ?? 0) < 1500) return;
    const pressed = (text) => (this.active.length > 1 && p ? [`${this.name(p, true)}: ${text}`, { undo: { probe: id }, badge: badge(p) }] : [text, { undo: { probe: id } }]);
    if (what === "drawer") this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
    else if (what === "what") this.show({ is: "what", id, badge: badge(p) });
    else if (what === "close") this.close();
    else if (what === "far") { this.show({ is: "far" }); this.wake(); }
    else if (what === "which") { this.shown = id; this.draw(); if (on) this.wrap.querySelector(".which").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }); }
    else if (what === "is") {
      const f = this.food(on), alert = c?.alert, fits = alert == null || (alert >= f.span[0] && alert <= f.span[1]);
      if (c?.food === on) return this.close();
      if (o) { this.open = null; this.closing = null; }
      const done = await (c ? this.ask("change", { probe: id, food: on, ...(fits ? {} : { alert: null }) }, pressed(t(alert == null ? "changed_to" : fits ? "changed_to.still" : "changed_to.unfit", { food: food(f), goal: alert == null ? "" : goal(alert) }))) : this.ask("start", { probe: id, food: on, phones: this.mine ? [this.mine] : [] }, pressed(t("started", { food: food(f) }))));
      if (done && on !== "other" && (!c || !fits)) this.aim(id, on);   // a quick cook asks nothing
    }
    else if (what === "target") { if (c && !c.out) this.aim(id); }
    else if (what === "level" || what === "nudge") { const input = this.over.querySelector("input[type=range]"); input.value = what === "level" ? id : Math.round(shown(o.at)) + Number(id); o.at = inside(Number(input.value)); this.draw(); }
    else if (what === "who") { o.phones = o.phones.includes(id) ? o.phones.filter((x) => x !== id) : [...o.phones, id]; this.draw(); }
    else if (what === "set" || what === "free") { const { at, phones } = o; this.close(); this.ask("change", { probe: id, alert: what === "set" ? at : null, phones }, pressed(what === "set" ? t(phones.length ? "target.at" : "target.mute", { goal: goal(at) }) : t("no_target"))); }
    else if (what === "out") { this.pulled = Date.now(); this.ask("out", { probe: id }, pressed(t("out_at", { clock: clock(this.time()) }))); }
    else if (what === "back") this.ask("back", { probe: id }, pressed(t("back_in")));
    else if (what === "end") { if (o) this.close(); this.ended = c.id; if (!await this.ask("end", { probe: id }, pressed(t(on ? "stopped" : "finished")))) this.ended = null; }
    else if (what === "again") { const [asked, more, bar] = this.bar.again; if (asked === "end") this.ended = this.cooks[more.probe]?.id; this.ask(asked, more, bar ?? [t("saved")]); }
    else if (what === "undo") { const { probe, press, mark, kind } = this.bar.undo; if (o && o.is !== "far") this.close();
      if (mark) { const at = this.cooks[mark]?.marks.filter((m) => m.kind === kind).at(-1)?.at; if (at) this.ask("unmark", { probe: mark, at }, [t("taken_back")]); } else this.ask("undo", { probe, ...(press ? { press } : {}) }, [t("taken_back")]); }
    else if (what === "note") this.show({ is: "note", id, badge: badge(p) });
    else if (what === "mark" || what === "write") {
      const text = what === "write" ? this.over.querySelector("[name=noted]").value.trim() : ""; if (what === "write" && !text) return this.over.querySelector("[name=noted]").focus();
      const kind = text ? "other" : id, probe = o.id; this.close(); this.ask("mark", { probe, kind, text }, [t("noted", { text: text || t(`kind.${kind}`) }), { undo: { mark: probe, kind }, badge: this.active.length > 1 ? badge(this.probes.find((x) => x.key === probe)) : "" }]);
    }
    else if (what === "unmark") this.ask("unmark", { probe: id, at: Number(on) });
    else if (what === "line") { const line = /^\d$/.test(id) ? Number(id) : id; this.dark = new Set(this.dark); if (!this.dark.delete(line)) this.dark.add(line); this.draw(); }
    else if (what === "view") { this.views[id] = on; this.draw(); }
    else if (what === "past") this.show({ is: "past", id });
    else if (what === "verdict") { const old = this.past.find((x) => x.id === o.id); this.review({ verdict: old.verdict === id ? null : id }); }
    else if (what === "table") { const old = this.past.find((x) => x.id === id), rows = this.old(old); if (await hand(table(old, rows, food(this.food(old.food))))) this.say(t("saved")); }
    else if (what === "sure") this.show({ is: "forget", id });
    else if (what === "keep") this.show({ is: "past", id: o.id });
    else if (what === "forget") { this.close(); this.ask("forget", { cook: id }, [t("deleted")]); }
    else if (what === "all") { this.all = true; this.draw(); }
    else this.manage(what, id, on, p);
  }
  // The panel for the target. It begins with the target there is, or the one of the last time
  aim(id, dish = this.cooks[id].food) {
    const c = this.cooks[id], f = this.food(dish), p = this.probes.find((x) => x.key === id), last = this.past.find((x) => x.food === dish && x.alert != null)?.alert, [low, high] = f.span, even = (v) => inside(Math.round(shown(v)));
    const fits = c?.alert >= low && c?.alert <= high, at = Math.min(high, Math.max(low, (fits ? c.alert : null) ?? last ?? even(f.marks[Math.min(1, f.marks.length - 1)]?.[1] ?? (p.core ?? 100) + 20)));
    this.show({ is: "target", id, badge: badge(p), at, phones: c?.alert != null || c?.phones.length || !this.mine ? [...(c?.phones ?? [])] : [this.mine] });
  }
}
customElements.get("chefiq-page") ?? customElements.define("chefiq-page", ChefiqPage);
