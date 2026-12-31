// The page and the card in a browser, as people use them: a phone of somebody who manages, a computer of somebody who does not, and a dashboard.
import { test } from "node:test";
import { KEY1, assert, here, houseFor, picture, until, wait, watch } from "./common.mjs";

houseFor({}, { browser: true });
const PHONE = { width: 390, height: 844, scale: 2, mobile: true };
const simulate = (action, data, answer) => here.house.cook.action(`chefiq_simulator.${action}`, data, answer);
const key = (does, on) => ({ selector: `[data-do="${does}"]${on ? `[data-on="${on}"]` : ""}` });
const home = async () => { if (await phone.find(key("close"))) { await phone.press({ selector: 'button[data-do="close"]' }); await wait(0.7); } while (await phone.find(key("return"))) { await phone.press(key("return")); await wait(0.7); } };
let phone, computer, told;

test("nothing was cooked yet: the page offers what is missing", async () => {
  await here.house.take(1);
  await simulate("set", { name: "Probe 1", tips: [45, 46, 48, 52], air: 68 });
  told = await watch(here.house.cook);
  phone = await here.chrome.open(here.house.cook, "/cook", PHONE);
  await phone.see("What are you cooking?", 30);
  await phone.see("None chosen yet, so nothing rings");
  computer = await here.chrome.open(here.house.guest, "/cook");
  const text = await computer.see("What are you cooking?", 30);
  assert.ok(!text.includes("Reach") && text.includes("can be changed by an administrator"), "who does not manage is told who does");
  await picture(phone, "page-first");
});

test("the second thermometer is added on the page", async () => {
  await phone.press({ text: "Thermometers" });
  await phone.press("Add a thermometer");
  await phone.see("Probe 2");
  await picture(phone, "page-add");
  await phone.press(key("add"));
  await until(() => told.now.probes.length === 2, 10, "the second one");
  await home();
});

test("both phones are chosen, and one is tried", async () => {
  await phone.press("Phones");
  for (const name of ["iPhone", "Pixel"]) await phone.press(name);
  await until(() => told.menu.phones.length === 2, 10, "both to be chosen");
  await phone.press({ ...key("test", "alarm"), near: "iPhone" });
  await phone.see("Did it ring?");
  await until(() => here.house.messages("iPhone").some((m) => m.data?.push?.sound?.critical), 5, "the alarm");
  await picture(phone, "page-phones");
  await home();
});

test("a quick cook starts with one tap, without a food, and takes notes", async () => {
  await simulate("set", { name: "Probe 1", radius: 2, oven: 400 });
  await phone.press("Quick cook", { nth: 0 });   // two thermometers share the screen, the upper one is the first
  await until(() => told.cook(KEY1)?.food === "other", 5, "the quick cook");
  await simulate("pass", { seconds: 240 });
  await wait(1);
  assert.ok(!(await phone.find(key("close"))), "it asks nothing");
  await phone.press(key("note")); await phone.press("Off the heat");
  await until(() => told.cook(KEY1).marks.at(-1)?.kind === "off_heat", 5, "the note");
  await picture(phone, "page-quick");
});

test("it is a steak after all, with a target, and the other one sees it at once", async () => {
  await phone.press(key("what"), { nth: 0 });
  await phone.press(key("is", "steak"));
  await until(() => told.cook(KEY1).food === "steak", 5, "the steak");
  assert.equal(told.cook(KEY1).marks.length, 1, "the note stays");
  await wait(1); await phone.press(key("target"));
  const plate = Number((await phone.see("Ring for")).match(/Ring for (\d+)° after resting/)[1]);
  await picture(phone, "page-target");
  for (const other = { selector: '[data-do="who"][aria-pressed="false"]' }; await phone.find(other); await wait(0.3)) await phone.press(other);   // the own one is chosen already
  await phone.press(key("set"));
  await until(() => told.cook(KEY1)?.plate === plate, 5, "the target");
  assert.ok(told.cook(KEY1).alert < plate, "it rings before that, because the steak goes on rising");
  assert.deepEqual(told.cook(KEY1).phones.length, 2, "both ring");
  await computer.see("Steak"); await computer.see(`${plate}° after resting`);
  await computer.press({ text: "Undo" }, { seconds: 2 }).then(() => assert.fail("only who pressed can take it back"), () => {});
});

test("somebody says how it is cooked, and the other one sees it", async () => {
  await computer.see("How are you cooking it?");
  await phone.press(key("method")); await wait(1);
  await phone.press({ selector: '[data-do="way"][data-id="oven"]' });
  await phone.press({ selector: '[data-do="warmer"][data-id="5"]' });
  await picture(phone, "page-method");
  await phone.press(key("say"));
  await until(() => told.cook(KEY1)?.method === "oven", 5, "how it is cooked");
  assert.equal(told.cook(KEY1).heat, 355);
  await computer.see("Oven, 355°");
  await phone.press(key("method")); await wait(1); await phone.press({ selector: '[data-do="way"][data-id="pan"]' }); await phone.press(key("say"));
  await until(() => told.cook(KEY1)?.method === "pan" && told.cook(KEY1).heat === null, 5, "the pan");
});

test("the target is reached, it is taken out, rests, and is finished", async () => {
  let into = 240;   // as long as the quick cook was in the heat above
  for (; into < 3840 && told.cook(KEY1).stage !== "reached"; into += 120) await simulate("pass", { seconds: 120 });
  await phone.see("It reached"); await computer.see("It reached");
  await picture(phone, "page-reached"); await picture(computer, "page-reached-computer");
  await computer.press("It is out");
  await phone.see("since it came out");
  await simulate("set", { name: "Probe 1", radius: 2, oven: 400, into, out: into });
  await simulate("pass", { seconds: 420 });
  await phone.see("Expected top").catch(() => phone.see("highest")); await picture(phone, "page-resting");
  await phone.press("Finish");
  await until(() => told.past?.past.length === 1, 5, "it to be kept");
  await phone.see("how was it?"); await wait(0.7);   // a new panel takes no presses at first, so that a double tap on Finish is no verdict
  await phone.press("Just right");
  await until(() => told.past.past[0].verdict === "right", 5, "the verdict");
  await picture(phone, "page-finished");
});

test("a thermometer is renamed and removed on the page", async () => {
  await home();
  await phone.press({ text: "Thermometers" });
  await phone.press("Probe 2");
  await phone.see("Remove this thermometer");
  await picture(phone, "page-thermometer");
  await phone.press("Remove this thermometer");
  await phone.see("Remove Probe 2?");
  await phone.press("Remove");
  await until(() => told.now.probes.length === 1, 5, "it to go");
});

test("a base station is paired on the page", async () => {
  await home();
  await phone.press({ text: "Thermometers" });
  await phone.press("Pair a base station");
  await phone.press("Pair");
  await phone.see("Press the power button of the base station twice"); await picture(phone, "page-station");
  await simulate("station", { press: true });
  await phone.see("is paired", 30);
  await until(() => told.now.stations[0]?.connected, 40, "the connection");
});

test("the strongest is the source, and a base station that is off is missed", async () => {
  await until(() => told.now.probes[0].reach.length > 1, 30, "several that hear it");
  await home(); await phone.press({ text: "Reach" });
  await phone.see("the strongest one is chosen as its source"); await phone.see("Source"); await picture(phone, "page-reach");
  await simulate("station", { on: false });
  await until(() => !told.now.stations[0].connected, 20, "it to be off");
  await home(); await phone.see("Press the power button on it once"); await picture(phone, "page-wanted");
  await simulate("station", { on: true });
  await until(() => told.now.stations[0].connected, 90, "it to be back");
  await until(async () => !(await phone.text()).includes("Press the power button on it once"), 10, "the reminder to go");
});

test("Home Assistant starts again while the page is open", async () => {
  await home(); await phone.see("Cooked before");
  await here.house.stop();
  await phone.see("No connection", 20);
  await here.house.start();
  await until(async () => { const text = await phone.text(); return !text.includes("No connection") && text.includes("Cooked before"); }, 60, "the page to come back by itself");
  await picture(phone, "page-back");
});

test("in German, with °C and the clock of 24 hours", async () => {
  const { cook } = here.house;
  told = await watch(cook);   // the old line ended with the restart
  await cook.do("config/core/update", { unit_system: "metric" });
  await cook.do("frontend/set_user_data", { key: "language", value: { language: "de", number_format: "language", time_format: "language", date_format: "language", time_zone: "local", first_weekday: "language" } });
  await phone.go("/cook");
  const text = await phone.see("Schon gegart", 20);
  assert.ok(!/Thermometers|Cooked|Phones/.test(text), text);
  await until(() => told.menu?.units === "C", 10, "°C");
  const out = Math.round((told.past.past[0].pulled - 32) / 1.8);
  await phone.see(`Heraus mit ${out}°`);
  await picture(phone, "page-german");
});

test("the card on a dashboard", async () => {
  const { cook } = here.house;
  await cook.do("lovelace/dashboards/create", { url_path: "kitchen-wall", title: "Kitchen wall", mode: "storage", show_in_sidebar: true, require_admin: false });
  await cook.do("lovelace/config/save", { url_path: "kitchen-wall", config: { views: [{ title: "Home", cards: [{ type: "custom:chefiq-card" }, { type: "custom:chefiq-card", title: "Kitchen", probes: [1] }] }] } });
  await cook.do("chefiq_local/start", { probe: KEY1, food: "ham", alert: 140 });
  await computer.go("/kitchen-wall/0");
  await computer.see("Kitchen", 30); await computer.see("Ham");
  await picture(computer, "card");
  await computer.press("Ham");
  await until(async () => (await computer.run("location.pathname")) === "/cook", 10, "a tap to open the page");
});

test("nothing went wrong in the browsers, and they asked nobody outside", async () => {
  const usual = /api\/brands|WebSocket connection to|Failed to load resource/;   // Home Assistant's own, and its restart
  for (const page of [phone, computer]) {
    assert.deepEqual(page.errors.filter((e) => !usual.test(e)), []);
    assert.deepEqual(page.outside, []);
  }
  await wait(0);
});
