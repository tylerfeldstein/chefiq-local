// Words, numbers and units as the page and the card write them:   node --test tests/unit/words.test.mjs
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { test } from "node:test";
import de from "../../custom_components/chefiq_local/frontend/locales/de.js";
import en from "../../custom_components/chefiq_local/frontend/locales/en.js";
import { table } from "../../custom_components/chefiq_local/frontend/table.js";
import * as n from "../../custom_components/chefiq_local/frontend/words.js";
const plain = (s) => s.replaceAll("\u00a0", " ");   // a range is never broken into two lines

const SERVER = new URL("../../custom_components/chefiq_local/", import.meta.url), PAGE = new URL("frontend/", SERVER);
const english = { language: "en", number_format: "language", time_format: "language", time_zone: "server" }, german = { ...english, language: "de" }, ZONE = "America/Denver";
const T = 1.8e9, at = (h, m = 0) => Date.UTC(2026, 11, 26, h + 7, m) / 1000;   // 26 December in Denver

test("What a number is worth while a thermometer is silent", async () => {
  await n.speak(english, ZONE, "F");
  const heard = (seconds, quiet = seconds > 180) => ({ name: "Probe 1", number: 1, heard: T - seconds, quiet, core: 83, air: 75, tips: [83, 83, 82, 80] }), cook = { spot: null, out: null, alert: 130, stage: "cooking" };
  assert.equal(n.worth(heard(20), null, T), "now"); assert.equal(n.worth(heard(20), cook, T), "now");
  assert.equal(n.worth(heard(240), null, T), "old"); assert.equal(n.worth(heard(240), cook, T), "old");   // a short silence
  assert.equal(n.worth(heard(2 * 86400), null, T), "gone"); assert.equal(n.worth(heard(2 * 86400, false), null, T), "gone"); assert.equal(n.worth({ ...heard(0), heard: null }, null, T), "gone");   // nothing is cooking: no number
  assert.equal(n.worth(heard(3 * 3600), cook, T), "old"); assert.equal(n.worth(heard(3 * 3600), { ...cook, bare: T - 9000, out: T - 9300 }, T), "now");   // the highest temperature of what is resting is no reading that gets old
  assert.equal(n.spoken(heard(2 * 86400), null, undefined, T).includes("83"), false); assert.match(n.spoken(heard(3 * 3600), cook, "Beef roast", T), /last 83 degrees/);
});

test("English in Fahrenheit", async () => {
  await n.speak(english, ZONE, "F");
  assert.equal(n.degrees(117.6), "118°"); assert.equal(n.degrees(117.64, 1), "117.6°"); assert.equal(n.degrees(null), "–"); assert.equal(n.degrees(NaN), "–"); assert.equal(n.degrees(-0.3), "0°"); assert.equal(n.degrees(-5), "−5°");
  assert.equal(n.more(6.24, 1), "+6.2°"); assert.equal(n.more(-3), "−3°"); assert.equal(n.more(0.01, 1), "0.0°"); assert.equal(n.more(-0.04, 1), "0.0°"); assert.equal(n.more(0.04, 1), "0.0°"); assert.equal(n.more(null), "–");
  assert.equal(n.span(10), "under 1 min"); assert.equal(n.span(720), "12 min"); assert.equal(n.span(3600), "1 h"); assert.equal(n.span(4210), "1 h 10 min"); assert.equal(n.span(3590), "1 h");
  assert.equal(n.long(3660), "1 hour 1 minute"); assert.equal(n.long(7500), "2 hours 5 minutes"); assert.equal(n.long(20), "less than a minute");
  assert.equal(n.ago(12), "now"); assert.equal(n.ago(50), "1 min ago"); assert.equal(n.ago(725), "12 min ago");
  assert.equal(n.clock(at(18, 42)), "6:42 PM"); assert.equal(plain(n.between(at(19, 10), at(19, 35))), "7:10 to 7:35 PM"); assert.equal(plain(n.between(at(11, 50), at(12, 10))), "11:50 AM to 12:10 PM"); assert.equal(plain(n.between(at(8, 0), at(8, 0))), "8:00 AM");
  assert.equal(plain(n.range(124.6, 129.3)), "125 to 129°"); assert.equal(plain(n.range(129.8, 130.2)), "about 130°");
});

test("a sentence for each probe", async () => {
  await n.speak(english, ZONE, "F");
  const probe = { name: "Probe 1", number: 1, heard: T - 10, quiet: false, core: 118.4, air: 325.2, tips: [118.4, 121, 130, 140] }, food = "Beef roast", base = { spot: null, out: null, alert: 130, stage: "cooking", forecast: null };
  assert.equal(n.spoken({ name: "Probe 2", heard: null }, null, null, T), "Probe 2: not heard yet.");
  assert.equal(n.spoken(probe, null, null, T), "Probe 1: 118 degrees, air 325 degrees.");
  assert.equal(n.spoken(probe, base, food, T), "Probe 1, Beef roast: 118 degrees in the middle, target 130°, air 325 degrees.");
  assert.match(plain(n.spoken(probe, { ...base, forecast: { early: T + 600, late: T + 1800 } }, food, T)), /expected .* to .*M, air/);
  assert.match(n.spoken(probe, { ...base, stage: "reached" }, food, T), /take it out/);
  assert.match(n.spoken({ ...probe, quiet: true, heard: T - 240 }, { ...base, stage: "reached" }, food, T), /take it out, not heard for 4 minutes/);
  assert.match(n.spoken(probe, { ...base, stage: "soon" }, food, T), /^Probe 1, Beef roast: Soon, 118 degrees/);
  assert.equal(n.spoken(probe, { ...base, stage: "out", out: T - 840, pulled: 112, spot: 0 }, food, T), "Probe 1, Beef roast: 118 degrees in the middle, resting for 14 minutes, 6 more than when it came out, air 325 degrees.");
  assert.equal(n.spoken({ ...probe, quiet: true, heard: T - 360 }, base, food, T), "Probe 1, Beef roast: not heard for 6 minutes, last 118 degrees.");
  assert.match(n.spoken({ ...probe, heard: T - 100 }, base, food, T), /Heard 2 minutes ago\.$/);
  assert.match(n.spoken(probe, { ...base, out: T - 900, bare: T - 60, peak: 125 }, food, T), /out of the food, highest 125/);
});

test("Celsius: a temperature is converted as one, a difference as a difference", async () => {
  await n.speak(english, ZONE, "C");
  assert.equal(n.degrees(212), "100°"); assert.equal(n.degrees(32), "0°"); assert.equal(n.degrees(31.5), "0°"); assert.equal(n.degrees(14), "−10°"); assert.equal(n.degrees(130.1, 1), "54.5°");
  assert.equal(n.more(18), "+10°"); assert.equal(n.more(-18), "−10°"); assert.equal(n.more(9, 1), "+5.0°"); assert.equal(n.by(25.2), "14°"); assert.equal(n.pace(18), "+10°"); assert.equal(n.pace(17.5), "+9.7°"); assert.equal(n.pace(null), "–");
  assert.equal(n.goal(130), "54.4°"); assert.equal(n.goal(129.2), "54°"); assert.equal(plain(n.range(150, 172)), "66 to 78°"); assert.equal(n.unit(), "°C"); assert.equal(n.digits(14), "-10.0"); assert.equal(n.digits(null), "");
  for (let c = 15; c <= 100; c++) { const f = n.inside(c); assert.equal(Math.round(f * 10) / 10, f); assert.equal(n.goal(f), `${c}°`, "a whole degree stays one on its way to the server and back"); }
  await n.speak(english, ZONE, "F");
  assert.equal(n.goal(130), "130°"); assert.equal(n.goal(129.2), "129.2°"); assert.equal(n.inside(130), 130); assert.equal(n.pace(9.96), "+10°"); assert.equal(n.pace(9.9), "+9.9°"); assert.equal(n.unit(), "°F");
});

test("German", async () => {
  await n.speak(german, ZONE, "C");
  assert.equal(n.degrees(130.1, 1), "54,5°"); assert.equal(n.comma(), true); assert.equal(n.span(4210), "1 Std. 10 Min."); assert.equal(n.ago(725), "vor 12 Min."); assert.equal(n.clock(at(18, 5)), "18:05"); assert.equal(n.hour(at(18)), "18:00"); assert.equal(plain(n.between(at(18, 5), at(19))), "18:05 bis 19:00");
  assert.equal(n.long(3660), "1 Stunde 1 Minute"); assert.equal(n.food({ id: "beef-roast", name: "Beef roast" }).replaceAll("\u00ad", ""), "Rinderbraten"); assert.equal(n.mark("Rare"), "Blutig"); assert.match(plain(n.day(at(12))), /^Sa\.?, 26\. Dez/); assert.equal(n.language(), "de");
  assert.equal(n.spoken({ name: "Probe 1", heard: T - 5, core: 212, tips: [212], air: 392 }, null, null, T), "Probe 1: 100 Grad, Luft 200 Grad.");
});

test("numbers, clocks and time zones as somebody set them in the profile", async () => {
  await n.speak({ ...english, number_format: "decimal_comma", time_format: "24" }, ZONE, "F"); assert.equal(n.degrees(117.64, 1), "117,6°"); assert.equal(n.clock(at(18, 5)), "18:05"); assert.equal(n.clock(at(0, 5)), "00:05"); assert.equal(n.brief(at(9, 5)), "09:05");
  await n.speak({ ...german, number_format: "comma_decimal", time_format: "12" }, ZONE, "F"); assert.equal(n.degrees(117.64, 1), "117.6°"); assert.match(n.clock(at(18, 5)), /^6:05 PM$/); assert.equal(n.brief(at(18, 5)), "6:05");
  await n.speak(english, "Asia/Kolkata", "F"); assert.equal(n.offset(at(12)), 19800); assert.equal(n.clock(at(12)), "12:30 AM"); assert.equal(n.stamp(at(12)), "2026-12-27 00:30:00");
  await n.speak({ ...english, language: "fr" }, ZONE, "F"); assert.equal(n.t("save"), "Save", "a language that is not there yet speaks English"); assert.equal(n.language(), "en"); assert.equal(n.degrees(117.64, 1), "117,6°");
  await n.speak({ ...english, language: "de-CH" }, ZONE, "F"); assert.equal(n.t("save"), "Speichern");
  await n.speak({ ...english, language: "en-GB" }, ZONE, "F"); assert.equal(n.clock(at(18, 5)), "18:05");
  const first = n.speak(german, ZONE, "C"), second = n.speak(english, ZONE, "F"); await Promise.all([first, second]); assert.equal(n.t("save"), "Save", "the last one counts"); assert.equal(await n.speak(english, ZONE, "F"), n.signature());
});

test("one and many, and what is unknown", async () => {
  await n.speak(english, ZONE, "F");
  assert.equal(n.t("phones.sub", { n: 1 }), "1 phone is told"); assert.equal(n.t("phones.sub", { n: 2 }), "2 phones are told"); assert.equal(n.t("no such key"), "no such key"); assert.equal(n.told("error.what", "What the server said"), "What the server said"); assert.equal(n.t("about", { what: "$& 5°" }), "about $& 5°");
  assert.deepEqual([-50, -70, -85, -95, null].map(n.bars), [4, 3, 2, 1, 0]); assert.equal(n.signal(null), "No signal");
});

// ---- the files of the languages ----
const texts = (v) => (typeof v === "string" ? [v] : Object.values(v)), holes = (v) => [...new Set(texts(v).flatMap((s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1])))].sort();
for (const [name, words] of Object.entries({ en, de })) test(`the file ${name}.js`, () => {
  assert.deepEqual(Object.keys(words).filter((k) => !(k in en)), [], "keys that English does not have"); assert.deepEqual(Object.keys(en).filter((k) => !(k in words)), [], "keys that are missing");
  const source = readFileSync(new URL(`locales/${name}.js`, PAGE), "utf8"), keys = [...source.replaceAll(/: "(?:[^"\\]|\\.)*"/g, ": 0").matchAll(/(?:^|[{,\s])("?[\w.\- ]+"?): (?=[0{])/gm)].map((m) => m[1].replaceAll('"', "").trim()).filter((k) => !/^(one|other)$/.test(k));
  assert.deepEqual(keys.filter((k, i) => keys.indexOf(k) !== i), [], "keys that are there twice"); assert.equal(keys.length, Object.keys(words).length);
  for (const [key, v] of Object.entries(words)) {
    assert.deepEqual(holes(v), holes(en[key]), `${key}: other places to fill in`); assert.equal(typeof v, typeof en[key], key); if (typeof v !== "string") assert.ok(v.one && v.other, key);
    for (const text of texts(v)) { assert.ok(text.trim(), key); assert.doesNotMatch(text.replaceAll(/<\/?(b|em)>/g, ""), /[<>"]/, `${key}: would break the page`); assert.doesNotMatch(text, /\p{Extended_Pictographic}/u, key); assert.doesNotMatch(text, /&(?!\s)/, key); }
  }
});
test("every key that the page asks for is there, and what the server says in English too", () => {
  const code = readdirSync(PAGE).filter((f) => f.endsWith(".js")).map((f) => readFileSync(new URL(f, PAGE), "utf8")).join("\n");
  for (const [, key] of code.matchAll(/\b(?:t|say|word)\("([\w.\-]+)"/g)) assert.ok(key in en || `stage.${key}` in en, key);
  const python = (name) => readFileSync(new URL(name, SERVER), "utf8"), foods = python("foods.py");
  for (const [, id] of foods.matchAll(/^ {4}"([\w-]+)": \{"name"/gm)) { assert.ok(`food.${id}` in en, id); assert.ok(`short.${id}` in en, id); }
  for (const [, mark] of foods.matchAll(/\("([A-Z][\w ]+)", \d/g)) assert.ok(`mark.${mark}` in en, mark);
  for (const file of readdirSync(SERVER).filter((f) => f.endsWith(".py"))) for (const [, id] of python(file).matchAll(/Refused\("(\w+)"/g)) assert.ok(`error.${id}` in en || `pair.${id}` in en, `${id} in ${file}`);
});

// ---- the table ----
const cook = (more) => ({ began: at(12), out: at(12, 1), marks: [{ at: at(12) + 28, kind: "basted" }, { at: at(12) + 31, kind: "other", text: '=foil; "2" layers' }], ...more });
const rows = [[at(12), 300, 41, 50, 60.04, 70], [at(12) + 30, 301.5, 42, null, 61, 71], [at(12) + 60, 302, 43, 52, 62, 72]];
test("a cook as a table", async () => {
  await n.speak(english, ZONE, "F");
  const { name, text } = table(cook(), rows, "Beef roast"), lines = text.split("\r\n");
  assert.equal(name, "cook-2026-12-26-beef-roast.csv"); assert.equal(text.charCodeAt(0), 0xfeff); assert.equal(lines.length, 5);
  assert.equal(lines[0].slice(1), "Time,Seconds,Air (°F),Sensor 1 (°F),Sensor 2 (°F),Sensor 3 (°F),Sensor 4 (°F),Notes"); assert.equal(lines[1], "2026-12-26 12:00:00,0,300.0,41.0,50.0,60.0,70.0,");
  assert.equal(lines[2], '2026-12-26 12:00:30,30,301.5,42.0,,61.0,71.0,"Basted (12:00 PM); =foil; ""2"" layers (12:00 PM)"'); assert.match(lines[3], /,came out \(12:01 PM\)$/);
  assert.match(table(cook({ marks: [{ at: at(12), kind: "other", text: "=1+1" }] }), rows, "x").text, /,'=1\+1 \(12:00 PM\)/, "text is no formula");
});
test("a table in German and Celsius, with one sensor", async () => {
  await n.speak(german, ZONE, "C");
  const lines = table(cook({ marks: [], out: null }), rows.map((r) => [r[0], r[1], r[2] - 40, null, null, null]), "Rinderbraten").text.split("\r\n");
  assert.equal(lines[0].slice(1), "Zeit;Sekunden;Luft (°C);Mitte (°C);Notizen"); assert.equal(lines[1], "2026-12-26 12:00:00;0;148,9;-17,2;", "a negative number is no formula"); assert.equal(table(cook(), [], "x").text.split("\r\n").length, 2);
});

test("who asked first is only done when the last words are there", async () => {
  await n.speak(english, ZONE, "F");
  const first = n.speak(german, ZONE, undefined).then(() => n.t("save")), second = n.speak(german, ZONE, "C"); assert.equal(await first, "Speichern"); await second;
});
