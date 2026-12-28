// The screens around the cooking: thermometers and base stations, adding them, phones, reach, settings, and the first run that leads through them. They are a part of the
// page (page.js) and have addresses of their own, /cook/phones for example, so the key "back" of a phone or a browser works. Only administrators can
// change anything here; the server refuses everybody else.
import { badge, esc, icon, shape } from "./parts.js";
import { ago, bars, degrees, more, percent, shownBy, signal, t } from "./words.js";

const PREFIX = "chefiq_local/", SCREENS = ["thermometers", "add", "station", "phones", "reach", "settings"], STEPS = ["receiver", "thermometer", "station", "alarms", "done"], LAST = STEPS.length - 1;
const DOCS = "https://github.com/tylerfeldstein/chefiq-local/blob/main/docs/", GUIDES = ["install", "thermometers", "cooking", "phones", "card", "automations", "reach", "troubleshooting"];
const FAQ = "https://chefiq.com/pages/new-iq-sense-faq", PROXY = "https://esphome.io/components/bluetooth_proxy/";
const COLORS = ["#2b2b2b", "#f2c230", "#2f7fd6", "#e8632c", "#3fa66a", "#b05fc4", "#e9e4d8", "#1fb5b0", "#8a5a34"];   // as the server gives them to the numbers 1 to 9
const WATCH = 90;          // seconds that the warmth of a tip is followed
const WARMER = 3;          // °F that a tip has to rise to be the one in the hand
const PATIENCE = 6000;     // ms of silence before the page says what to check
const PRESSED = 120;       // seconds that the server waits for the double press
const LATER = "chefiq-later";
const FAILURES = ["no_window", "refused", "too_weak", "no_slot", "cannot_pair", "known"];

const meter = (dbm) => `<svg class="meter" viewBox="0 0 22 18" aria-hidden="true">${[5, 9, 13, 17].map((h, i) => `<rect x="${i * 5.6}" y="${18 - h}" width="4" height="${h}" rx="1.4" ${i < bars(dbm) ? "" : `opacity=".28"`}/>`).join("")}</svg>`;
const dbm = (v) => `${String(v).replace("-", "\u2212")} dBm`;
const strength = (dbm) => `<span class="strength">${meter(dbm)}${signal(dbm)}</span>`;
const away = (url, text) => `<a class="link" href="${url}" target="_blank" rel="noreferrer">${text}${icon("out", 18)}</a>`;
const list = (rows) => `<ul class="things">${rows.join("")}</ul>`;

// The button of a base station that a finger presses twice, and two dots that count along
const PRESS = `<svg class="press" viewBox="0 0 200 170" aria-hidden="true"><defs><linearGradient id="press-rim" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#5a5a58"/><stop offset="1" stop-color="#1c1c1c"/></linearGradient><radialGradient id="press-top" cx=".5" cy=".3" r=".8"><stop stop-color="#3d3d3c"/><stop offset="1" stop-color="#202020"/></radialGradient><linearGradient id="press-skin" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#e3b092"/><stop offset="1" stop-color="#a96f52"/></linearGradient></defs>
  <circle class="wave" cx="100" cy="62" r="38" fill="none" stroke="#f5f5f1" stroke-width="2"/><circle class="wave two" cx="100" cy="62" r="38" fill="none" stroke="#f5f5f1" stroke-width="2"/><g class="button"><circle cx="100" cy="62" r="40" fill="url(#press-rim)"/><circle cx="100" cy="62" r="34" fill="url(#press-top)"/><path d="M92 50.500a14 14 0 1 0 16 0M100 45v15" fill="none" stroke="#f5f5f1" stroke-width="3.400" stroke-linecap="round"/></g>
  <g class="finger"><path d="M104 74c5-6 14-7 20-2l42 40c9 10 8 22-1 30s-22 8-31-1l-32-46c-4-7-3-16 2-21z" fill="url(#press-skin)"/><path d="M107 79c3-4 9-5 13-2l7 7c-2 6-8 11-14 11l-6-8c-2-3-2-6 0-8z" fill="#f3d5c2" opacity=".8"/></g><circle class="count" cx="92" cy="152" r="5" fill="#f5f5f1"/><circle class="count two" cx="108" cy="152" r="5" fill="#f5f5f1"/></svg>`;

export const manage = (Base) => class extends Base {
  place = ""; tour = null; radio = null; found = []; warmth = {}; phoneList = null; test = null; pairing = null;

  // ---- where we are ----
  get desk() { return SCREENS.includes(this.place) ? this.place : ""; }
  get managing() { return !!(this.desk || this.tour); }
  moved() {
    const place = (this.way?.path ?? "").split("/")[1] ?? ""; if (place === this.place) return;
    this.place = place; this.open = null; this.test = null; this.phoneList = null; this.unpair(); this.arrived = true; if (this.scroller) this.scroller.scrollTop = 0; this.draw();
  }
  // As Home Assistant itself goes from page to page. from: where back leads
  travel(path) { history.pushState({ from: location.pathname }, "", path); window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } })); }
  go(screen) { this.travel(`${this.way?.prefix || `/${this.menu?.page ?? "cook"}`}${screen ? `/${screen}` : ""}`); }
  leaveDesk() { if (history.state?.from) history.back(); else this.go(/add|station/.test(this.desk) ? "thermometers" : ""); }

  // Seeking costs the server something, so it lasts only as long as a screen needs it
  listen() {
    const { desk: screen, tour } = this, here = this.menu?.manage && !this.lost && this.line, seeks = here && (/add|station|reach/.test(screen) || (!screen && /receiver|thermometer|station/.test(tour)));
    if (seeks && !this.seek) this.look(); else if (!seeks && this.seek && !this.lost) this.unseek();
    if (here && !this.phoneList && !this.asking && (screen === "phones" || (!screen && tour === "alarms"))) this.fetchPhones();
  }
  look() {
    this.sought = Date.now();
    const mine = this.seek = this.line.subscribeMessage((m) => { if (this.seek === mine) this.caught(m); }, { type: `${PREFIX}seek` }, { resubscribe: false }).then((stop) => () => stop().catch(() => {}), () => { if (this.seek === mine) setTimeout(() => { if (this.seek === mine) { this.seek = null; this.draw(); } }, 8000); });
    setTimeout(() => this.draw(), PATIENCE + 100);
  }
  unseek(gone) { if (this.pairing && this.pairing.step !== "done") this.unpair(gone); if (!gone) this.seek?.then((stop) => stop?.()); this.seek = null; this.radio = null; this.found = []; this.warmth = {}; }
  caught(m) {
    if (m.type === "away") { this.radio = null; this.found = []; }
    else if (m.type === "radio") this.radio = m;
    else if (m.type === "heard") {
      const now = Date.now() / 1000; this.found = m.list;
      for (const f of m.list) { const tip = f.tips.find((v) => v != null), all = this.warmth[f.address] ??= []; if (tip != null && !f.docked && f.age < 5) all.push([now, tip]); while (all[0]?.[0] < now - WATCH) all.shift(); }
    }
    this.draw();
  }
  // Pairing with a base station: the server waits for the double press, and it stops when this subscription ends
  pair(address, name) {
    this.unpair(); const now = this.pairing = { address, name, step: "asking" };
    const told = (m) => { if (this.pairing !== now) return; if (m.type === "away") { this.unpair(); return this.draw(); } if (m.type !== "pairing") return; Object.assign(now, { step: m.step, code: m.code, until: m.left == null ? now.until : Date.now() + m.left * 1000 }); if (m.step === "waiting") now.until ??= Date.now() + PRESSED * 1000; if (/done|failed/.test(m.step)) this.settle(now); this.live.textContent = m.step === "failed" ? this.failure(now) : m.step === "waiting" ? t("pair.press") : m.step === "done" ? t("pair.done", { name: now.name }) : t("pair.connecting"); this.draw(); };
    now.stop = this.line.subscribeMessage(told, { type: `${PREFIX}station/pair`, address }, { resubscribe: false }).then((stop) => () => stop().catch(() => {}), (error) => { if (this.pairing === now) { Object.assign(now, { step: "failed", code: error?.code, text: this.refused(error) }); this.settle(now); this.draw(); } });
    now.beat = setInterval(() => { if (now.step === "waiting") this.draw(); }, 1000); this.draw();
  }
  settle(now, gone) { clearInterval(now.beat); if (!gone) now.stop?.then((stop) => stop?.()); now.stop = null; }
  unpair(gone) { if (this.pairing) this.settle(this.pairing, gone); this.pairing = null; }
  failure(now) { return t(FAILURES.includes(now.code) ? `pair.${now.code}` : "pair.failed"); }

  // The integration was updated while this page was open: the page itself is still the old one
  renew(old) { if (old && this.menu.version !== old) this.outdated = true; if (this.desk === "phones" || this.tour === "alarms") this.fetchPhones(); }
  async fetchPhones() {
    this.asking = true;
    try { this.phoneList = (await this.home.callWS({ type: `${PREFIX}phones` })).phones; this.phoneError = null; } catch (error) { this.phoneList = []; this.phoneError = this.refused(error) || t("not_saved"); }
    this.asking = false; this.draw();
  }

  // ---- what stands on the page ----
  // "" while the cooking is shown
  managed() {
    if (this.desk) return this.menu.manage ? `<div class="desk" data-k="desk ${this.desk}">${this.headOf(t(`${this.desk}.title`))}${this[`${this.desk}Screen`]()}</div>` : `<div class="desk" data-k="desk">${this.headOf(t("settings"))}<div class="card"><p>${t("admins")}</p></div></div>`;
    if (!this.menu?.manage) return "";
    if (!this.probes.length && !this.tour && !sessionStorage.getItem(LATER)) this.tour = "receiver";
    return this.tour ? this.tourScreen() : "";
  }
  headOf(title) { return `<header class="head-of"><button class="round" data-do="return" aria-label="${t("back")}">${icon("left")}</button><h1>${title}</h1></header>${this.outdated ? `<div class="card note"><p>${t("renewed")}</p><button class="key" data-do="reload">${t("load_again")}</button></div>` : ""}`; }
  // Below what is cooking: the way to everything else
  links() {
    if (!this.menu?.manage) return `<p class="admins">${t("admins")}</p>`;
    return `<nav class="card links" data-k="links" aria-label="${t("settings")}">${this.ways()}${this.entry("settings", t("settings.sub"))}</nav>`;
  }
  // A base station that is off is missed as soon as a thermometer is in use, and only then: it goes off by itself when all are in their docks
  get used() { return Object.keys(this.cooks).length > 0 || this.probes.some((p) => p.heard && !p.docked && !this.quiet(p)); }
  missed(s) { return s.use && !s.connected && this.used; }
  wanted() {
    const off = this.stations.filter((s) => this.missed(s));
    return off.length ? off.map((s) => `<div class="card note" role="status" data-k="wanted ${s.key}"><p>${t("station.wanted", { name: esc(s.name) })}</p></div>`).join("") : "";
  }
  ways() { return this.entry("thermometers", [t("thermometers.sub", { n: this.probes.length }), this.stations.length && t("stations.sub", { n: this.stations.length })].filter(Boolean).join(", ")) + this.entry("phones", this.phones.length ? t("phones.sub", { n: this.phones.length }) : `<em>${t("phones.sub.none")}</em>`) + this.entry("reach", t("reach.sub")); }
  entry(screen, sub) { return `<button class="way" data-do="go" data-id="${screen}"><span><b>${t(`${screen}.title`)}</b><span>${sub}</span></span>${icon("right", 20)}</button>`; }

  // ---- thermometers ----
  thermometersScreen() {
    return `<div class="card">${this.probes.length ? list(this.probes.map((p) => `<li data-k="${p.key}"><button class="way" data-do="probe" data-id="${p.key}">${badge(p)}<span><b>${esc(p.name)}</b><span class="${this.cooks[p.key] && this.quiet(p) ? "amber" : ""}">${this.heardBy(p)}</span><span class="pairs">${p.docked || this.quiet(p) ? "" : strength(p.signal)}${p.battery == null ? "" : `<span class="${p.battery <= 20 ? "amber" : ""}">${t("battery.at", { n: percent(p.battery) })}</span>`}</span></span>${icon("right", 20)}</button></li>`)) : `<p>${t("thermometers.none")}</p>`}</div>
      <div class="keys" style="--cols:1fr"><button class="key red" data-do="go" data-id="add">${t("add.title")}</button></div><p class="quiet aside">${t("only_these")} ${t("broadcast")}</p>
      <h2>${t("stations")}</h2>${this.stations.length ? `<p class="quiet aside">${t("station.extends")}</p><div class="card">${list(this.stations.map((s) => `<li data-k="${s.key}"><button class="way" data-do="base" data-id="${s.key}"><span class="place">${shape(this.linked(s) ? "docked" : "quiet")}</span><span><b>${esc(s.name)}</b><span class="${this.missed(s) ? "amber" : ""}">${this.state(s)}</span><span class="pairs">${this.heardAt(s).map(([p, by]) => `<span class="strength">${badge(p)}${by ? strength(by.signal) : t(p.docked ? "stage.docked" : "hears_not")}</span>`).join("")}</span></span>${icon("right", 20)}</button></li>`))}</div>` : `<div class="card"><p>${t("station.none")}</p></div>`}
      <div class="keys" style="--cols:1fr"><button class="key" data-do="go" data-id="station">${t("station.title")}</button></div>`;
  }
  // A base station: whether it is in use and there, and [probe, how it hears it] for those it told of
  linked(s) { return s.use && s.connected; }
  state(s) { return !s.use ? t("station.unused") : s.connected ? t("station.connected") : t(`station.${this.missed(s) ? "lost" : "off"}${s.heard ? ".since" : ".now"}`, { when: s.heard && this.since(s.heard) }); }
  heardAt(s) { return this.linked(s) ? this.probes.filter((p) => s.probes?.includes(p.key)).map((p) => [p, p.docked ? null : p.reach?.find((x) => x.kind === "station" && x.name === s.name)]) : []; }
  heardBy(p) { return p.docked ? this.stowed(p) : !p.heard ? t("never_heard") : this.quiet(p) ? t("last_heard", { when: this.since(p.heard) }) : p.via ? t("heard_by", { via: esc(p.via) }) : t("heard", { ago: ago(this.age(p)) }); }
  numbers(o, but) {
    return `<div class="numbers" role="group" aria-label="${t("number")}">${COLORS.map((_, i) => { const n = i + 1, other = this.probes.find((p) => p.number === n && p.key !== but); return `<button class="key" data-do="${but ? "number" : "add"}" data-id="${but ? n : o.id}" data-on="${n}" ${but ? `aria-pressed="${o.number === n}"` : ""} ${other ? `disabled aria-label="${esc(t("number.taken", { n, name: other.name }))}"` : ""}>${n}</button>`; }).join("")}</div>`;
  }
  sheets(o, p, c) {
    const fact = (name, value) => (value == null || value === "" ? "" : `<div><dt>${name}</dt><dd>${value}</dd></div>`);
    if (o.is === "probe" && p) {
      const own = !COLORS.includes(o.color), silent = p.docked || this.quiet(p);
      return this.frame(p.name, `<label class="field"><span>${t("name")}</span><input type="text" name="name" data-enter="save" data-id="${p.key}" maxlength="40" value="${esc(p.name)}" autocomplete="off" enterkeyhint="done"></label>
        <h3>${t("number")}</h3>${this.numbers(o, p.key)}<p class="quiet small">${t("number.why")}</p>
        <h3>${t("color")}</h3><div class="colors" role="group" aria-label="${t("color")}">${COLORS.map((x, i) => `<button class="swatch" data-do="color" data-id="${x}" aria-pressed="${o.color === x}" aria-label="${t(`color.${i + 1}`)}" style="--ceramic:${x}">${o.color === x ? icon("check", 22) : ""}</button>`).join("")}<label class="swatch own ${own ? "on" : ""}" style="--ceramic:${o.color}"><input type="color" name="color" value="${o.color}" aria-label="${t("color.own")}">${own ? icon("check", 22) : icon("plus", 22)}</label></div>
        <section><h3>${t("details")}</h3><dl class="details">${fact(t("state"), p.docked ? this.stowed(p) : "")}${fact(t("last_heard.name"), p.heard ? this.since(p.heard) : t("never"))}${fact(t("receivers"), silent || !p.reach?.length ? "" : p.reach.map((r) => `<span class="heard"><b>${esc(r.name)}</b>${strength(r.signal)} <small>${dbm(r.signal)}</small></span>`).join(""))}${fact(t("battery.name"), p.battery == null ? "" : percent(p.battery))}
          ${fact(t("sensors"), p.protocol ? `${t("sensors.count", { n: p.sensors })}${p.missing.length ? `. <em>${t("says.missing", { list: p.missing.join(", "), n: p.missing.length })}</em>` : ""}` : "")}${fact(t("own_middle"), !silent && p.food != null ? degrees(p.food, 1) : "")}${fact(t("chip"), !silent && p.chip != null ? degrees(p.chip) : "")}${fact(t("model"), esc(p.model))}${fact(t("protocol"), esc(p.protocol))}${fact(t("address"), esc(p.address))}</dl>
          <button class="key line" data-do="remove" data-id="${p.key}">${t("remove.this")}</button></section>`, `<button class="key red" data-do="save" data-id="${p.key}">${t("save")}</button>`);
    }
    if (o.is === "remove" && p) return this.frame(t("remove.title", { name: p.name }), `<p>${t(c ? "remove.cooking" : "remove.text")}</p>`, `<div class="keys" style="--cols:1fr 1fr"><button class="key" data-do="probe" data-id="${p.key}">${t("keep")}</button><button class="key red apart" data-do="removed" data-id="${p.key}">${t("remove")}</button></div>`);
    const s = this.stations.find((x) => x.key === o.id);
    if (o.is === "base" && s) return this.frame(s.name, `<p class="quiet">${this.state(s)}</p>${s.use && !s.connected ? `<p>${t("station.off")}</p>` : ""}<button class="way" role="switch" aria-checked="${s.use}" data-do="use" data-id="${s.key}"><span><b>${t("station.use")}</b><span>${t("station.use.why")}</span></span><i class="switch"></i></button>
      <label class="field"><span>${t("name")}</span><input type="text" name="name" data-enter="named" data-id="${s.key}" maxlength="40" value="${esc(s.name)}" autocomplete="off" enterkeyhint="done"></label>
      ${this.linked(s) ? `<h3>${t("station.hears")}</h3>${this.heardAt(s).length ? list(this.heardAt(s).map((h) => this.hearing(...h))) : `<p class="quiet">${t("station.hears.none")}</p>`}` : ""}
      <section><h3>${t("details")}</h3><dl class="details">${fact(t("signal_to_ha"), s.signal == null ? "" : `<span class="heard"><b>${esc(s.via)}</b>${strength(s.signal)} <small>${dbm(s.signal)}</small></span>`)}${fact(t("last_heard.name"), s.heard ? this.since(s.heard) : t("never"))}${fact(t("address"), esc(s.address))}</dl><div class="stack">${s.use && !s.connected ? `<button class="key line" data-do="go" data-id="station">${t("station.again")}</button><p class="quiet small">${t("station.again.why")}</p>` : ""}<button class="key line" data-do="unpair" data-id="${s.key}">${t("station.unpair")}</button></div></section>`, `<button class="key red" data-do="named" data-id="${s.key}">${t("save")}</button>`);
    if (o.is === "unpair" && s) return this.frame(t("station.unpair.title", { name: s.name }), `<p>${t("station.unpair.text")}</p>`, `<div class="keys" style="--cols:1fr 1fr"><button class="key" data-do="base" data-id="${s.key}">${t("keep")}</button><button class="key red apart" data-do="unpaired" data-id="${s.key}">${t("station.unpair.short")}</button></div>`);
    if (o.is === "number") { const f = this.found.find((x) => x.address === o.id), said = f?.suggests?.number, other = said && this.probes.find((x) => x.number === said); if (said && !other) return this.frame(t("number.is", { n: said }), "", `<div class="keys" style="--cols:1fr"><button class="key red" data-do="add" data-id="${o.id}">${t("number.add", { name: t("probe.called", { n: said }) })}</button></div>`); return this.frame(t("number.which"), `<p>${other ? t("number.says", { n: said, name: esc(other.name) }) : t("number.printed")}</p>${this.numbers(o)}`); }
    return "";
  }

  hearing(p, by, best) { return `<li data-k="${p.key}" class="plain">${badge(p)}<span><b>${esc(p.name)}</b>${best ? `<span>${t("source")}</span>` : ""}</span>${by ? `<span class="sig">${strength(by.signal)}<small>${dbm(by.signal)}</small></span>` : `<span class="quiet">${t(p.docked ? "stage.docked" : this.quiet(p) ? "stage.quiet" : "hears_not")}</span>`}</li>`; }

  // ---- adding one ----
  addScreen() {
    const { radio } = this, problem = radio?.problem, strangers = this.found.filter((f) => !f.key), ours = this.found.filter((f) => f.key);
    if (problem) return this.problem(problem);
    const rises = strangers.map((f) => this.rise(f)), most = Math.max(...rises, 0), warm = most >= WARMER ? strangers[rises.indexOf(most)] : null, waits = Date.now() - (this.sought ?? 0) > PATIENCE;
    return `<div class="card"><h2>${t("dock")}</h2><p class="quiet">${t("dock.text")}</p>
      ${strangers.length ? `<ul class="things strangers">${strangers.map((f) => this.stranger(f, f === warm, f === warm || strangers.length < 2)).join("")}</ul>${strangers.length > 1 || !strangers[0].suggests?.number ? `<p class="trick">${t("trick")}</p>` : `<p class="quiet small">${t("trick")}</p>`}`
        : `<div class="seeks" role="status"><i></i>${t(radio ? "seeking" : "asking")}</div>${waits && radio ? `<h3>${t("nothing")}</h3><ol class="checks">${["dock", "charge", "near", "foil"].map((x) => `<li>${t(`check.${x}`)}</li>`).join("")}</ol><p class="quiet small">${t("listens", { list: radio.receivers.filter((r) => r.active).map((r) => esc(r.name)).join(", ") })}</p>` : ""}`}</div>
      ${ours.length ? `<div class="card"><h3>${t("added_already")}</h3>${list(ours.map((f) => { const p = this.probes.find((x) => x.key === f.key); return p ? `<li data-k="${p.key}" class="plain">${badge(p)}<span><b>${esc(p.name)}</b>${f.docked ? `<span>${t("stage.docked")}</span>` : strength(f.signal)}</span>${icon("check", 22)}</li>` : ""; }))}</div>` : ""}`;
  }
  rise(f) { const all = this.warmth[f.address] ?? []; return all.length ? all.at(-1)[1] - Math.min(...all.map((w) => w[1])) : 0; }
  stranger(f, warm, main) {
    const { number, name } = f.suggests ?? {}, tip = f.tips.find((v) => v != null), rise = this.rise(f), taken = number && this.probes.some((p) => p.number === number), called = esc(name ?? t("thermometer"));
    return `<li data-k="${esc(f.address)}" class="${warm ? "warm" : ""}">${badge({ number: number ?? "?", color: number ? COLORS[number - 1] : "#6a6a66" })}<span class="who-is-it"><b>${called}</b>${f.docked ? `<span>${t("stage.docked")}</span>` : strength(f.signal)}${number ? (taken ? `<span class="amber">${t("number.also")}</span>` : "") : `<span>${t("number.soon")}</span>`}</span>
      ${f.docked ? "" : `<span class="tip"><b>${degrees(tip, 1)}</b>${this.spark(f)}<span class="${warm ? "up" : ""}">${warm ? t("in_hand", { more: more(rise, 1) }) : shownBy(rise) >= 0.5 ? more(rise, 1) : t("the_tip")}</span></span>`}
      <button class="key ${main ? "red" : "white"}" data-do="${number && !taken ? "add" : "ask"}" data-id="${esc(f.address)}" aria-label="${t("add.this", { name: called })}">${t("add")}</button></li>`;
  }
  // The last minute and a half of its tip, never steeper than it is worth: a scale of at least 12°
  spark(f) {
    const all = this.warmth[f.address] ?? []; if (all.length < 2) return `<svg class="spark" viewBox="0 0 96 30" aria-hidden="true"></svg>`;
    const end = all.at(-1)[0], long = Math.max(30, end - all[0][0]), low = Math.min(...all.map((w) => w[1])), high = Math.max(low + 12, ...all.map((w) => w[1])), at = ([time, v]) => `${(92 - ((end - time) / long) * 88).toFixed(1)} ${(26 - ((v - low) / (high - low)) * 22).toFixed(1)}`;
    return `<svg class="spark" viewBox="0 0 96 30" aria-hidden="true"><path d="M${all.map(at).join("L")}"/><circle cx="${at(all.at(-1)).split(" ")[0]}" cy="${at(all.at(-1)).split(" ")[1]}" r="3.500"/></svg>`;
  }
  problem(problem) { return `<div class="card" role="alert"><h2>${t(`problem.${problem}`)}</h2><p>${t(`problem.${problem}.text`)}</p><a class="key red" href="/config/${problem === "none" ? "integrations/dashboard" : "bluetooth/dashboard"}" data-do="ha" data-id="${problem === "none" ? "integrations/dashboard" : "bluetooth/dashboard"}">${t("open_ha")}</a>${problem === "none" ? `<p>${t("proxy")} ${away(PROXY, t("proxy.link"))}</p>` : ""}</div>`; }

  // ---- pairing a base station ----
  stationScreen() {
    const { radio, pairing: now } = this; if (radio?.problem) return this.problem(radio.problem);
    if (now) return this.pairingCard(now);
    const some = (radio?.stations ?? []).filter((s) => s.address), waits = Date.now() - (this.sought ?? 0) > PATIENCE;
    return `<div class="card"><ul class="good">${["use", "on", "without", "app"].map((x) => `<li>${t(`station.why.${x}`)}</li>`).join("")}</ul></div>
      <div class="card"><h2>${t("station.found")}</h2>${some.length ? list(some.map((s) => { const mine = s.key && this.stations.find((x) => x.key === s.key), there = mine && (mine.connected || !mine.use); return `<li class="plain" data-k="${esc(s.address)}"><span><b>${esc(mine?.name ?? s.name)}</b>${strength(s.signal)}${s.pairing && !mine ? `<span>${t("station.open")}</span>` : ""}</span>${there ? `<span class="quiet">${t("station.known")}</span>` : `<button class="key ${mine ? "white" : "red"}" data-do="pair" data-id="${esc(s.address)}" aria-label="${esc(t("station.pair.this", { name: s.name }))}">${t(mine ? "station.again" : "station.pair")}</button>`}</li>`; }))
        : `<div class="seeks" role="status"><i></i>${t(radio ? "seeking" : "asking")}</div>${waits && radio ? `<h3>${t("station.nothing")}</h3><ol class="checks">${["on", "app", "near"].map((x) => `<li>${t(`station.check.${x}`)}</li>`).join("")}</ol>` : ""}`}</div>`;
  }
  pairingCard(now) {
    const left = Math.max(0, Math.round((now.until - Date.now()) / 1000)), cancel = `<button class="key" data-do="stop_pairing">${t("cancel")}</button>`;
    if (now.step === "waiting") return `<div class="card pairing" data-k="waiting"><h2>${t("pair.press")}</h2><p class="quiet">${t("pair.press.text", { name: esc(now.name) })}</p>${PRESS}<div role="timer" aria-label="${t("pair.left")}"><p class="quiet small" aria-hidden="true">${t("pair.left")}</p><div class="countdown">${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}</div><div class="lapse"><i style="width:${Math.min(100, (left / PRESSED) * 100).toFixed(1)}%"></i></div></div>${cancel}</div>`;
    if (now.step === "failed") return `<div class="card" data-k="failed" role="alert"><h2>${this.failure(now)}</h2><p>${FAILURES.includes(now.code) ? t(`pair.${now.code}.text`) : now.text ? esc(now.text) : t("pair.failed.text")}</p><button class="key ${now.code === "known" ? "" : "red"}" data-do="${now.code === "known" ? "stop_pairing" : "pair"}" data-id="${esc(now.address)}">${t(now.code === "known" ? "back" : "try_again")}</button>${now.code === "known" ? "" : cancel}</div>`;
    if (now.step === "done") return `<div class="card" data-k="done" role="status"><h2>${t("pair.done", { name: esc(now.name) })}</h2><p>${t("pair.done.text")}</p>${this.tour ? "" : `<button class="key red" data-do="paired">${t("done")}</button>`}</div>`;
    return `<div class="card" data-k="connecting"><div class="seeks" role="status"><i></i>${t(now.step === "connecting" ? "pair.connecting" : "asking")}</div>${now.step === "connecting" ? `<p class="quiet">${t("pair.connecting.text")}</p>` : ""}${cancel}</div>`;
  }

  // ---- phones ----
  phonesScreen() {
    const all = this.phoneList; if (!all) return `<div class="card"><div class="seeks" role="status"><i></i>${t("asking")}</div></div>`;
    if (this.phoneError) return `<div class="card" role="alert"><p>${esc(this.phoneError)}</p><button class="key" data-do="phones_again">${t("try_again")}</button></div>`;
    if (!all.length) return `<div class="card"><h2>${t("phones.empty")}</h2><p>${t("phones.empty.text")}</p><button class="key" data-do="phones_again">${t("look_again")}</button></div>`;
    return `${this.tour ? "" : `<p class="quiet aside">${t("phones.text")}</p>`}${all.map((ph) => this.phone(ph)).join("")}`;
  }
  phone(ph) {
    const on = ph.chosen, system = t(`platform.${ph.platform}`), tested = this.test?.key === ph.key ? this.test : null, kind = tested?.kind;
    return `<div class="card phone" data-k="phone ${ph.key}"><button class="way" role="switch" aria-checked="${on}" data-do="choose" data-id="${ph.key}"><span><b>${esc(ph.name)}</b><span class="${ph.gone ? "amber" : ""}">${ph.gone ? t("phone.gone") : [esc(ph.user), system].filter(Boolean).join(", ")}</span></span><i class="switch"></i></button>
      ${ph.gone ? `<p class="quiet small">${t("phone.gone.text")}</p>` : `<div class="keys" style="--cols:1fr 1fr"><button class="key" data-do="test" data-id="${ph.key}" data-on="alarm">${t("test.alarm")}</button><button class="key" data-do="test" data-id="${ph.key}" data-on="card">${t("test.card")}</button></div>`}
      ${tested && !tested.no ? `<div class="did" role="status"><b>${t(`did.${kind}`)}</b><div class="keys" style="--cols:1fr 1fr"><button class="key" data-do="did" data-id="yes">${t("yes")}</button><button class="key" data-do="did" data-id="no">${t("no")}</button></div></div>` : ""}
      ${tested?.no ? `<div class="did" role="status"><b>${t("allow")}</b><ol class="checks">${[1, 2, 3, 4].map((i) => `help.${kind}.${ph.platform === "android" ? "android" : "ios"}.${i}`).map((key) => t(key)).filter((text) => !text.startsWith("help.")).map((text) => `<li>${text}</li>`).join("")}</ol></div>` : ""}</div>`;
  }

  // ---- reach ----
  reachScreen() {
    const { radio } = this; if (!radio) return `<div class="card"><div class="seeks" role="status"><i></i>${t("asking")}</div></div>`;
    const hears = (r) => this.probes.map((p) => { const by = p.docked || this.quiet(p) ? null : p.reach?.find((x) => x.name === r.name && (x.kind === "station") === (r.kind === "station")); return this.hearing(p, by, by && by === p.reach[0]); });   // the best comes first
    const ways = [...radio.receivers, ...this.stations.filter((s) => s.use).map((s) => ({ name: s.name, kind: "station", active: s.connected, missed: this.missed(s) }))], strangers = radio.stations.filter((s) => !s.key);
    return `${radio.problem ? this.problem(radio.problem) : `<p class="quiet aside">${t("reach.how")}</p>`}${ways.map((r) => `<div class="card" data-k="receiver ${r.kind} ${esc(r.name)}"><h2>${esc(r.name)}</h2><p class="quiet ${r.active || r.missed === false ? "" : "amber"}">${t(`kind_of.${r.kind}`)}${r.active ? "" : `. ${t(r.kind !== "station" ? "receiver.off" : r.missed ? "station.lost.now" : "station.off.now")}`}</p>${r.kind === "station" ? `<p class="quiet small">${t("station.extends")}</p>` : ""}${this.probes.length ? list(hears(r)) : ""}</div>`).join("")}
      ${strangers.length ? `<div class="card"><h2>${t("stations.near")}</h2>${list(strangers.map((s) => `<li class="plain" data-k="${esc(s.name)}"><span><b>${esc(s.name)}</b><span>${s.via ? t("heard_by", { via: esc(s.via) }) : t("heard", { ago: ago(s.age) })}</span></span>${s.signal == null ? "" : `<span class="sig">${strength(s.signal)}<small>${dbm(s.signal)}</small></span>`}</li>`))}<p class="quiet small">${t("station.why.use")}</p><button class="key" data-do="go" data-id="station">${t("station.title")}</button></div>` : ""}
      <div class="card tips"><h2>${t("better")}</h2><h3>${t("foil")}</h3><p>${t("foil.text")}</p><p>${away(FAQ, t("foil.link"))}</p><h3>${t("proxy.title")}</h3><p>${t("proxy")} ${away(PROXY, t("proxy.link"))}</p></div>`;
  }

  // ---- settings ----
  settingsScreen() {
    const { menu } = this;
    return `<nav class="card links" aria-label="${t("settings")}">${this.ways()}</nav>
      <div class="card"><label class="field"><span>${t("title")}</span><span class="say"><input type="text" name="title" data-enter="title" maxlength="40" value="${esc(menu.title)}" autocomplete="off" enterkeyhint="done"><button class="key" data-do="title">${t("save")}</button></span></label><p class="quiet small">${t("title.why")}</p>
        <button class="way" role="switch" aria-checked="${menu.sidebar}" data-do="sidebar"><span><b>${t("sidebar")}</b><span>${t("sidebar.why")}</span></span><i class="switch"></i></button>
        <button class="way" role="switch" aria-checked="${menu.auto !== false}" data-do="auto"><span><b>${t("auto")}</b><span>${t("auto.why")}</span></span><i class="switch"></i></button></div>
      <div class="card"><h3>${t("guides")}</h3><div class="guides">${GUIDES.map((g) => away(`${DOCS}${g}.md`, t(`guide.${g}`))).join("")}</div></div>
      <div class="card"><a class="way" href="/config/integrations/integration/chefiq_local" data-do="ha" data-id="integrations/integration/chefiq_local"><span><b>${t("in_ha")}</b><span>${t("in_ha.sub")}</span></span>${icon("right", 20)}</a><p class="quiet small">${t("version", { version: esc(menu.version) })}. ${t("unofficial")}</p></div>`;
  }

  // ---- the first run ----
  tourScreen() {
    const step = STEPS.indexOf(this.tour), { radio } = this, ready = [radio && !radio.problem, this.probes.length > 0, true, true, true][step], did = [ready, ready, this.stations.length > 0, this.phoneList?.some((p) => p.chosen), true][step];   // red only when there is nothing left to do here
    const inner = [
      () => (!radio ? `<div class="card"><div class="seeks" role="status"><i></i>${t("asking")}</div></div>` : radio.problem ? this.problem(radio.problem) : `<div class="card">${list(radio.receivers.map((r) => `<li class="plain"><span><b>${esc(r.name)}</b><span>${t(`kind_of.${r.kind}`)}</span></span>${r.active ? icon("check", 24) : `<span class="amber">${t("receiver.off")}</span>`}</li>`))}<p class="quiet small">${t("tour.receiver.more")}</p></div>`),
      () => this.addScreen(), () => (this.stations.length && !this.pairing ? `<div class="card">${list(this.stations.map((s) => `<li class="plain"><span><b>${esc(s.name)}</b><span>${this.state(s)}</span></span>${icon("check", 24)}</li>`))}</div>` : this.stationScreen()), () => this.phonesScreen(),
      () => `<div class="idle" data-host="idle" data-k="idle"></div><div class="card"><ul class="probes">${this.probes.map((p) => this.spare(p)).join("")}</ul></div>`][step]();
    return `<div class="desk tour" data-k="tour ${this.tour}"><header class="head-of">${this.drawerKey()}<p class="quiet">${step < LAST ? t("tour.step", { n: step + 1, of: LAST }) : ""}</p>${step < LAST ? `<button class="key line later" data-do="later">${t("later")}</button>` : ""}</header>${this.tour === "station" && this.stations.length ? `<h1>${t("tour.station.ready")}</h1>` : `<h1>${t(`tour.${this.tour}`)}</h1><p class="lead">${t(`tour.${this.tour}.text`)}</p>`}${inner}
      <div class="keys" style="--cols:${step && step < LAST ? "2fr 3fr" : "1fr"}">${step && step < LAST ? `<button class="key line" data-do="step" data-id="${step - 1}">${t("back")}</button>` : ""}<button class="key ${did ? "red" : ""}" data-do="step" data-id="${step + 1}" ${ready ? "" : "disabled"}>${t(step === LAST ? "tour.begin" : this.tour === "station" && !this.stations.length ? "tour.no_station" : this.tour === "alarms" && !this.phoneList?.some((p) => p.chosen) ? "tour.no_phone" : "tour.next")}</button></div></div>`;
  }

  // ---- what somebody pressed here ----
  async manage(what, id, on, p) {
    const o = this.open;
    if (what === "go") { if (o) { this.open = null; this.closing = null; } this.go(id); }
    else if (what === "return") this.leaveDesk();
    else if (what === "ha") this.travel(`/config/${id}`);
    else if (what === "reload") location.reload();
    else if (what === "probe") this.show({ is: "probe", id, badge: badge(p), number: p.number, color: p.color });
    else if (what === "number") { o.number = Number(id); o.badge = badge(o); this.draw(); }
    else if (what === "color") { o.color = id; o.badge = badge(o); this.draw(); }
    else if (what === "save") {
      const name = this.over.querySelector("[name=name]").value.trim(), news = { ...(o.number !== p.number ? { number: o.number } : {}), ...(o.color !== p.color ? { color: o.color } : {}), ...(name !== p.name ? { name } : {}) };
      if (!Object.keys(news).length) return this.close();
      if (await this.ask("probe/change", { probe: id, ...news })) { this.close(); this.say(t("saved")); }
    }
    else if (what === "remove") this.show({ is: "remove", id, badge: badge(p) });
    else if (what === "removed") { const { name } = p; if (await this.ask("probe/remove", { probe: id })) { this.close(); this.say(t("removed", { name })); } }
    else if (what === "ask") this.show({ is: "number", id });
    else if (what === "add") {
      const f = this.found.find((x) => x.address === id), number = on ? Number(on) : null, name = number && number !== f?.suggests?.number ? t("probe.called", { n: number }) : f?.suggests?.name ?? "";
      if (await this.ask("probe/add", { address: id, ...(number ? { number } : {}) })) { if (o) this.close(); if (!this.tour) this.say(t("added", { name })); }
    }
    else if (what === "pair") this.pair(id, this.radio?.stations.find((x) => x.address === id)?.name ?? this.pairing?.name ?? t("station"));
    else if (what === "stop_pairing") { this.unpair(); this.draw(); }
    else if (what === "paired") { this.unpair(); this.leaveDesk(); }
    else if (what === "base") this.show({ is: "base", id });
    else if (what === "use") { const s = this.stations.find((x) => x.key === id), use = !s.use; s.use = use; this.draw(); if (!await this.ask("station/change", { station: id, use })) { s.use = !use; this.draw(); } }
    else if (what === "named") { const name = this.over.querySelector("[name=name]").value.trim(); if (!name || name === this.stations.find((x) => x.key === id).name) return this.close(); if (await this.ask("station/change", { station: id, name })) { this.close(); this.say(t("saved")); } }
    else if (what === "unpair") this.show({ is: "unpair", id });
    else if (what === "unpaired") { const { name } = this.stations.find((x) => x.key === id); if (await this.ask("station/remove", { station: id })) { this.close(); this.say(t("station.unpaired", { name })); } }
    else if (what === "phones_again") { this.phoneList = null; this.draw(); }
    else if (what === "choose") {
      const ph = this.phoneList.find((x) => x.key === id); ph.chosen = !ph.chosen; this.draw();
      if (!await this.ask("phones/choose", { keys: this.phoneList.filter((x) => x.chosen).map((x) => x.key) })) this.fetchPhones();
    }
    else if (what === "test") { this.test = null; this.draw(); if (await this.ask("phones/test", { key: id, kind: on }, [t("test.sent")])) { this.test = { key: id, kind: on }; this.draw(); } }
    else if (what === "did") { if (id === "yes") { this.test = null; this.say(t("did.good")); } else { this.test.no = true; this.draw(); } }
    else if (what === "title") { const title = this.wrap.querySelector("[name=title]").value.trim(); if (title && title !== this.menu.title) await this.ask("settings", { title }) && this.say(t("saved")); }
    else if (what === "auto") { const auto = this.menu.auto === false; this.menu.auto = auto; this.draw(); if (!await this.ask("settings", { auto })) { this.menu.auto = !auto; this.draw(); } }
    else if (what === "sidebar") { const sidebar = !this.menu.sidebar; this.menu.sidebar = sidebar; this.draw(); if (!await this.ask("settings", { sidebar })) { this.menu.sidebar = !sidebar; this.draw(); } }
    else if (what === "later") { sessionStorage.setItem(LATER, "1"); this.tour = null; this.unpair(); this.arrived = true; this.draw(); }
    else if (what === "step") { this.tour = STEPS[id] ?? null; this.unpair(); this.arrived = true; this.phoneList = null; this.scroller.scrollTop = 0; this.draw(); }
  }
};
