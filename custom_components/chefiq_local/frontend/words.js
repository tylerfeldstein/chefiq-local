// Every word and every number that somebody reads or hears. In here °F becomes the unit of the house, and moments become the clock of whoever looks:
// everything else counts in °F and Unix seconds. The words themselves are in locales/, one file for each language.
//
// Another language: copy locales/en.js, translate the right side of each line, and add it to LANGUAGES. What is missing in it is said in English.
import en from "./locales/en.js";

const LANGUAGES = { de: () => import("./locales/de.js") };
const known = (v) => v != null && Number.isFinite(v);

let words = en, celsius = false, look = {}, plural = new Intl.PluralRules("en"), sign = "", ready = Promise.resolve("");
export const signature = () => sign;                       // changes with whatever changes what is written here
export const language = () => (words === en ? "en" : look.language ?? "en");   // of the words, not of the numbers
export const inCelsius = () => celsius;

// locale and zone: hass.locale and the time zone of the house. unit: "F" or "C". The answer, once its words are there, is the new signature
export function speak(locale = {}, zone, unit) {
  const next = [locale.language, locale.number_format, locale.time_format, locale.time_zone, zone, unit].join();
  if (next === sign) return ready;
  sign = next; celsius = unit === "C";
  const { language = "en" } = locale, name = [language, language.split("-")[0]].find((l) => l === "en" || LANGUAGES[l]) ?? "en";
  // Digits and clocks as Home Assistant itself shows them (its profile page)
  const digits = { comma_decimal: "en-US", decimal_comma: "de", space_comma: "fr", quote_decimal: "de-CH", none: "en-US", system: undefined }, own = locale.number_format in digits ? digits[locale.number_format] : language;
  const half = locale.time_format === "12" || (locale.time_format !== "24" && !!new Intl.DateTimeFormat(locale.time_format === "system" ? undefined : language, { hour: "numeric" }).resolvedOptions().hour12);
  look = { language: name === "en" && !/^en/.test(language) ? "en" : language, digits: own, half, zone: locale.time_zone === "server" ? zone : undefined }; made.clear();
  return ready = (async () => {
    const said = name === "en" ? en : (await LANGUAGES[name]().catch(() => ({ default: en }))).default;
    if (next !== sign) return ready;   // somebody changed it in the meantime: done is only who has the words of the last one
    words = said; plural = new Intl.PluralRules(said === en ? "en" : name); return sign;
  })();
}

// The words for a key. {name} in them is filled in. Where there is one and many of something, n chooses. What people typed has to be escaped before it comes here if it goes into HTML
export const t = (key, values) => {
  let text = words[key] ?? en[key] ?? key;
  if (typeof text === "object") text = text[plural.select(values.n)] ?? text.other;
  return values ? text.replace(/\{(\w+)\}/g, (all, name) => values[name] ?? all) : text;
};
export const has = (key) => key in en;
// The server says some things in English: foods, their marks and refusals. fallback is what it said
export const told = (key, fallback) => (has(key) ? t(key) : fallback);

const made = new Map();   // an Intl object costs far more than its use
const maker = (kind, language, options) => { const key = JSON.stringify([kind, language, options]); if (!made.has(key)) made.set(key, new Intl[kind](language, options)); return made.get(key); };
const number = (v, digits) => maker("NumberFormat", look.digits, { minimumFractionDigits: digits, maximumFractionDigits: digits, useGrouping: false }).format(Number(v.toFixed(digits)) || 0).replace("-", "−");
export const comma = () => number(0.5, 1).includes(",");   // whether decimals have a comma here

// ---- temperatures ----
export const shown = (f) => (celsius ? (f - 32) / 1.8 : f), shownBy = (difference) => (celsius ? difference / 1.8 : difference);
export const inside = (v) => Math.round((celsius ? v * 1.8 + 32 : v) * 10) / 10;           // back to °F, as fine as the server keeps it. Whole degrees Celsius stay exact
export const degrees = (f, digits = 0) => (known(f) ? `${number(shown(f), digits)}°` : "–");
export const more = (difference, digits = 0) => { if (!known(difference)) return "–"; const v = shownBy(difference); return `${Number(v.toFixed(digits)) > 0 ? "+" : ""}${number(v, digits)}°`; };
export const by = (difference, digits = 0) => (known(difference) ? `${number(shownBy(difference), digits)}°` : "–");   // a difference without its sign: "swings 14°"
export const pace = (difference) => more(difference, known(difference) && Math.abs(shownBy(difference)) < 9.95 ? 1 : 0);
// A target as it was set: 54.5° stays 54.5°, and 130° is not 130.0°
export const goal = (f) => { const v = Math.round(shown(f) * 10) / 10; return `${number(v, Number.isInteger(v) ? 0 : 1)}°`; };
const joined = (text) => text.replaceAll(" ", "\u00a0");   // so that no line ends in the middle of it
export const range = (low, high) => joined(Math.round(shown(low)) === Math.round(shown(high)) ? t("about", { what: degrees(high) }) : t("from_to", { from: number(shown(low), 0), to: degrees(high) }));
export const unit = () => (celsius ? "°C" : "°F");
export const digits = (f, places = 1) => (known(f) ? number(shown(f), places).replace("−", "-") : "");   // for a table: no sign for degrees, no long minus
export const percent = (n) => t("percent", { n });

// ---- time ----
const pieces = (at, options) => maker("DateTimeFormat", look.language, { ...options, hourCycle: look.half ? "h12" : "h23", timeZone: look.zone }).formatToParts(new Date(at * 1000));
const join = (parts) => parts.map((p) => p.value).join("").replace(/\s/g, " ").trim();
const bare = (parts) => join(parts.filter((p, i) => p.type !== "dayPeriod" && !(p.type === "literal" && !p.value.trim() && (parts[i + 1]?.type === "dayPeriod" || parts[i - 1]?.type === "dayPeriod"))));
const minutes = (at) => pieces(at, { hour: "numeric", minute: "2-digit" });
export const clock = (at) => join(minutes(at));
export const brief = (at) => bare(minutes(at));            // without AM or PM
export const hour = (at) => (look.half ? join(pieces(at, { hour: "numeric" })) : clock(at));
// "7:10 to 7:35 PM": the half of the day is said once if both share it
export const between = (from, to) => { const a = clock(from), b = clock(to), half = (parts) => parts.find((p) => p.type === "dayPeriod")?.value; return joined(a === b ? a : t("from_to", { from: half(minutes(from)) === half(minutes(to)) ? brief(from) : a, to: b })); };
export const day = (at) => joined(maker("DateTimeFormat", look.language, { weekday: "short", month: "short", day: "numeric", timeZone: look.zone }).format(new Date(at * 1000)));
export const weekday = (at) => maker("DateTimeFormat", look.language, { weekday: "short", timeZone: look.zone }).format(new Date(at * 1000));
// Year, month, day, hour, minute and second there where the clock is
const parts = (at) => Object.fromEntries(maker("DateTimeFormat", "en-US", { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23", timeZone: look.zone }).formatToParts(new Date(at * 1000)).map((p) => [p.type, p.value]));
export const stamp = (at) => { const p = parts(at); return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}:${p.second}`; };
export const offset = (at) => { const p = parts(at), whole = Math.floor(at); return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) / 1000 - whole; };   // seconds that this clock is ahead of UTC
export const span = (seconds) => { const m = Math.round(Math.abs(seconds) / 60), h = Math.floor(m / 60); return m < 1 ? t("span.none") : m < 60 ? t("span.min", { m }) : m % 60 ? t("span.both", { h, m: m % 60 }) : t("span.h", { h }); };
export const ago = (seconds) => (seconds < 45 ? t("now") : t("ago", { span: span(Math.max(60, seconds)) }));
export const ahead = (seconds) => span(Math.max(60, seconds < 3600 ? seconds : 300 * Math.round(seconds / 300)));   // hours ahead nobody knows the minute
// "25 to 40 min": the unit is said once
export const spans = (from, to) => (ahead(from) === ahead(to) ? ahead(to) : Math.round(Math.max(60, to) / 60) < 60 ? t("span.range", { from: Math.max(1, Math.round(from / 60)), to: Math.max(1, Math.round(to / 60)) }) : t("from_to", { from: ahead(from), to: ahead(to) }));
export const vague = (f) => f.late - f.early > 4 * 3600;   // when it can be ready that much earlier or later, a time would only mislead
export const long = (seconds) => { const m = Math.round(Math.abs(seconds) / 60), h = Math.floor(m / 60); return Math.abs(seconds) < 30 ? t("long.none") : [h && t("long.h", { n: h }), (m % 60 || !h) && t("long.min", { n: Math.max(1, m % 60) })].filter(Boolean).join(" "); };

// ---- names of the server ----
export const food = (f, short = false) => (f ? told(`${short ? "short" : "food"}.${f.id}`, short ? f.short : f.name) : t("food.other"));
export const mark = (name) => told(`mark.${name}`, name);
export const signal = (dbm) => t(dbm == null ? "signal.none" : dbm >= -65 ? "signal.strong" : dbm >= -78 ? "signal.good" : dbm >= -88 ? "signal.weak" : "signal.edge");   // rough on purpose: a hand in between costs 10 dB
export const bars = (dbm) => (dbm == null ? 0 : dbm >= -65 ? 4 : dbm >= -78 ? 3 : dbm >= -88 ? 2 : 1);

// One sentence for each probe, as somebody would say it. name: of the food. now: the time of the server
// What a number of a thermometer is worth: "now" is what it reads, "old" is the last one of a food that is still cooking, or of something found a few minutes ago, and
// is shown as such. "gone" tells nobody anything any more, so there is no number
export const QUIET = 180, RECENT = 600;   // seconds: silent, and as long as a thermometer without a cook counts as in use
export const worth = (probe, cook, now) => { const old = probe.heard ? now - probe.heard : Infinity; return cook?.bare || (!probe.quiet && old <= QUIET) ? "now" : cook || old < RECENT ? "old" : "gone"; };
export const spoken = (probe, cook, name, now = Date.now() / 1000) => {
  const say = (v) => t("say.degrees", { n: Math.round(shown(v)) }), what = cook && name ? `${probe.name}, ${name}` : probe.name, old = probe.heard ? now - probe.heard : null, all = (list) => `${what}: ${list.join(", ")}.`;
  if (!probe.heard) return all([t("say.never")]);
  if (probe.docked && !cook?.bare) return all([t("say.docked")]);
  const heart = cook?.spot != null ? probe.tips?.[cook.spot] : probe.core, reached = cook?.stage === "reached" && !cook.out;
  if (probe.quiet) return all([...(reached ? [t("say.reached", { goal: goal(cook.alert) })] : []), t("say.quiet", { long: long(old) }), ...(known(heart) && worth(probe, cook, now) !== "gone" ? [t("say.last", { degrees: say(heart) })] : [])]);
  if (!known(heart)) return all([t("say.nothing")]);
  if (cook?.bare) return all([t("say.bare", { degrees: say(cook.peak ?? heart) })]);
  const list = [cook ? t("say.middle", { degrees: say(heart) }) : say(heart)];
  if (cook?.out) { const up = known(cook.pulled) ? Math.round(shownBy(heart - cook.pulled)) : 0; list.push(t("say.resting", { long: long(now - cook.out) })); if (up) list.push(t(up > 0 ? "say.more" : "say.less", { n: Math.abs(up) })); }
  else if (reached) list.push(t("say.reached", { goal: goal(cook.alert) }));
  else if (cook) {
    if (cook.going) list.push(t("stage.going")); else if (cook.stalled) list.push(t("stage.stalled")); else if (cook.stage === "soon") list.unshift(t("stage.soon"));
    if (cook.alert != null) list.push(t("say.target", { goal: goal(cook.alert) })); if (cook.plate != null) list.push(t("on_plate", { goal: goal(cook.plate) }));
    if (cook.forecast && cook.forecast.late > now) list.push(vague(cook.forecast) ? t("not_before", { clock: clock(900 * Math.floor(cook.forecast.early / 900)) }) : t("say.expected", { when: between(cook.forecast.early, cook.forecast.late) }));
  }
  if (known(probe.air)) list.push(t("say.air", { degrees: say(probe.air) }));
  return `${all(list)}${old > 60 ? ` ${t("say.heard", { long: long(old) })}` : ""}`;
};
