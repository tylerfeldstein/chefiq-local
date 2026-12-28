// What the card for dashboards draws. It sits among other cards, so its colours are those of the theme, light or dark; only the end of the thermometer
// has its own. A tap opens the page.
import { badge, esc, shape, stageOf } from "./parts.js";
import { QUIET, RECENT, ago, ahead, clock, day, degrees, food, goal, more, signature, span, spans, speak, spoken, t, vague, worth } from "./words.js";

const LOOK = `
:host { display: block; height: 100%; } ha-card { height: 100%; box-sizing: border-box; overflow: hidden; container-type: inline-size; } a { display: flex; flex-direction: column; min-height: 100%; box-sizing: border-box; color: var(--primary-text-color); text-decoration: none; -webkit-tap-highlight-color: transparent; border-radius: inherit; }
a:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; } @media (hover: hover) { a:hover { background: color-mix(in srgb, var(--primary-text-color) 5%, transparent); } }
h2 { margin: 0; padding: 16px 16px 4px; font-size: var(--ha-font-size-l, 16px); font-weight: var(--ha-font-weight-medium, 500); line-height: 1.3; }
.badge { flex: none; width: 34px; height: 25px; border-radius: 6px 13px 13px 6px; display: grid; place-items: center; font-style: normal; font-size: 15px; font-weight: 700; line-height: 1; background: linear-gradient(#ffffff45, #fff0 45%, #0003), var(--ceramic); box-shadow: 0 0 0 1px color-mix(in srgb, var(--primary-text-color) 28%, transparent); }
.one { padding: 8px 16px; display: grid; grid-template-columns: 34px minmax(0, 1fr) auto; align-items: center; column-gap: 12px; } .one + .one { border-top: 1px solid var(--divider-color); } .one { flex: 1 0 auto; align-content: center; } .one:first-child { padding-top: 16px; } .one:last-child { padding-bottom: 16px; }
.name { font-size: 15px; font-weight: 500; line-height: 1.3; overflow-wrap: anywhere; } .sub { font-size: 14px; line-height: 1.35; color: var(--secondary-text-color); display: flex; align-items: center; gap: 6px; flex-wrap: wrap; } .sub b { font-weight: 600; color: var(--primary-text-color); } .shape { flex: none; width: 15px; height: 15px; }
.temp { font-size: 40px; font-weight: 600; line-height: 1; letter-spacing: -.03em; font-feature-settings: "tnum"; } .old .temp { font-size: 22px; font-weight: 500; letter-spacing: 0; color: var(--secondary-text-color); } .reached.old .temp { color: inherit; } .sub.warns b { color: var(--warning-color, #b26a00); } .lost .sub, .old .sub { color: var(--warning-color, #b26a00); } .reached.old .sub { color: #fff; }
.line { grid-column: 1 / -1; height: 4px; margin-top: 9px; border-radius: 2px; background: color-mix(in srgb, var(--primary-text-color) 14%, transparent); overflow: hidden; } .line i { display: block; height: 100%; border-radius: 2px; background: var(--primary-color); transition: width .6s; }
.reached { background: var(--error-color); color: #fff; } .reached .sub, .reached .sub b { color: #fff; } .reached .line { background: #ffffff55; } .reached .line i { background: #fff; } .none { padding: 22px 16px; color: var(--secondary-text-color); font-size: 15px; }
@container (max-width: 250px) { .one { column-gap: 8px; padding: 8px 12px; } .temp { font-size: 30px; } .sub { grid-column: 1 / -1; } } @media (prefers-reduced-motion: reduce) { .line i { transition: none; } }`;

export async function glance(card) {
  const { store, home, config } = card, { menu, now } = store;
  await speak(home.locale, home.config?.time_zone, menu?.units); if (card.store !== store) return;
  if (!card.shadowRoot) {
    card.attachShadow({ mode: "open" }).innerHTML = `<style>${LOOK}</style><ha-card><a></a></ha-card>`;
    card.shadowRoot.querySelector("a").addEventListener("click", (e) => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); const path = e.currentTarget.getAttribute("href"); history.pushState({ from: location.pathname }, "", path); window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } })); });
  }
  const link = card.shadowRoot.querySelector("a"), at = now ? now.time + Date.now() / 1000 - now.heard : 0, wants = config.probes, all = now?.probes ?? [];
  const list = wants.length ? wants.map((n) => all.find((p) => p.number === n)).filter(Boolean) : all.filter((p) => now.cooks[p.key] || (p.heard && !p.docked && p.core != null && at - p.heard < RECENT)), still = store.lost || store.off;
  const html = `${config.title ? `<h2>${esc(config.title)}</h2>` : ""}${!now ? `<p class="none">${t(store.off ? "off.title" : "asking")}</p>` : still ? `<p class="none">${t(store.off ? "off.since" : "lost.since", { clock: clock(now.time) })}</p>` : ""}${list.map((p) => one(p, now.cooks[p.key], store, at, still)).join("")}${now && !list.length && !still ? `<p class="none">${t(wants.length && all.length ? "card.gone" : "card.nothing")}</p>` : ""}`;
  if (card.drawn !== html + signature()) { card.drawn = html + signature(); link.innerHTML = html; }
  link.setAttribute("href", `/${menu?.page ?? "cook"}`);
  link.setAttribute("aria-label", t("card.open", { what: list.map((p) => spoken(p, now.cooks[p.key], called(store, now.cooks[p.key]), at)).join(" ") || t("card.nothing") + "." }));
}
const called = (store, cook) => { const f = cook && store.menu?.foods.find((x) => x.id === cook.food); return f && food(f); };

function one(p, c, store, now, still) {
  const quiet = !p.docked && (p.quiet || !p.heard || now - p.heard > QUIET), stage = stageOf(p, c, quiet), name = c && c.food !== "other" ? called(store, c) : p.name, v = p.docked ? null : c?.bare ? c.peak : p.core, f = c?.forecast, word = shape(stage) + t(`stage.${stage}`), is = still && !c?.bare && worth(p, c, now) === "now" ? "old" : worth(p, c, now);
  const over = c && !c.out && c.alert != null && v >= c.alert, aim = c?.alert != null && !c.out ? t(over || stage === "reached" ? "target.at" : "to_goal", { goal: goal(c.alert) }) : "", join = (...some) => some.filter(Boolean).join(" ");
  const slows = stage === "going" ? join(`${shape("going")}<b>${t("stage.going")}</b>`, `${t("air")} ${degrees(p.air)}`) : stage === "stalled" && c.still ? join(`${shape("stalled")}<b>${t("stalled_for", { span: span(now - c.still) })}</b>`, aim) : "";
  const says = stage === "docked" ? word : quiet && stage !== "reached" ? `${shape("quiet")}${p.heard ? t("last_heard", { when: now - p.heard < 86400 ? ago(now - p.heard) : day(p.heard) }) : t("never_heard")}` : !c ? (p.core == null ? t("card.idle") : t("card.unnamed")) : stage === "reached" ? join(`${shape("reached")}<b>${t("stage.reached")}</b>`, aim)
    : c.out ? join(shape(stage), t(c.bare ? "rested_for" : "resting_for", { span: span((c.bare ?? now) - c.out) }), c.bare ? t("highest") : c.pulled != null && v != null ? more(v - c.pulled) : "") : slows ? slows : f && !over && f.late - now >= 60 ? join(`<b>${vague(f) ? t("not_before", { clock: clock(900 * Math.floor(f.early / 900)) }) : f.rough || f.likely - now < 60 ? spans(f.early - now, f.late - now) : ahead(f.likely - now)}</b>`, aim) : join(word, aim);
  const start = Math.min(store.starts[p.key] ?? 40, v ?? 40), part = c?.alert != null && !c.out && v != null ? Math.max(0, Math.min(1, (v - start) / Math.max(1, c.alert - start))) : null;
  return `<div class="one ${stage === "reached" && !still ? "reached" : ""} ${v != null && is === "old" ? "old" : quiet && c && stage !== "reached" ? "lost" : ""}">${badge(p)}<div><div class="name">${esc(name)}</div><div class="sub ${stage === "going" ? "warns" : ""}">${says}</div></div>${is === "gone" || (v == null && !c) ? "" : `<div class="temp">${degrees(v)}</div>`}${part == null ? "" : `<div class="line"><i style="width:${(part * 100).toFixed(1)}%"></i></div>`}</div>`;
}

// The editor of Home Assistant builds itself from this
export async function form(hass, store) {
  await speak(hass?.locale, hass?.config?.time_zone, store?.menu?.units);
  const words = { title: t("card.title"), probes: t("card.probes") };
  return {
    schema: [{ name: "title", selector: { text: {} } }, { name: "probes", selector: { select: { multiple: true, mode: "list", options: (store?.now?.probes ?? []).map((p) => ({ value: String(p.number), label: p.name === `Probe ${p.number}` ? p.name : `${p.number}: ${p.name}` })) } } }],
    computeLabel: (field) => words[field.name] ?? field.name, computeHelper: (field) => (field.name === "probes" ? t("card.probes.help") : undefined),
  };
}
