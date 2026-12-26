// The base station: found, paired in Settings with its button, a second way to hear a probe that no receiver reaches, silent and back again in
// the middle of a cook, over a restart, given back to the app, and unpaired. The pretended station is in tests/simulator.
import { test } from "node:test";
import { KEY1, KEY2, LYING, assert, here, houseFor, picture, until, wait, watch } from "./common.mjs";

houseFor({}, { browser: true, taken: true });
const STATION = "AA:BB:CC:00:00:F0", KEY = "aabbcc0000f0";
const simulate = (action, data, answer) => here.house.cook.action(`chefiq_simulator.${action}`, data, answer);
const say = (command, fields, hear) => here.house.cook.do(`chefiq_local/${command}`, fields, hear);
const value = async (id) => (await here.house.cook.rest("GET", `/api/states/${id}`).catch(() => ({ state: null }))).state;
const station = () => page.now?.stations[0];
let page;

test("it is seen, and nothing is offered in Settings by itself", async () => {
  page = await watch(here.house.cook);
  const seek = []; const { id } = await here.house.cook.ask("chefiq_local/seek", {}, (e) => seek.push(e));
  const { stations } = await until(() => seek.findLast((e) => e.type === "radio" && e.stations.length), 10, "the station");
  assert.deepEqual([stations[0].address, stations[0].key, stations[0].pairing, stations[0].name], [STATION, null, false, "iQ Sense 100"]);
  await here.house.cook.do("unsubscribe_events", { subscription: id });
  assert.equal(await here.house.guest.refusal("chefiq_local/station/pair", { address: STATION }), "unauthorized");
  here.expected.push("Error handling message: Unauthorized (unauthorized) Guest");
  assert.deepEqual(page.now.stations, []);
});

test("it is paired in Settings, with its button", async () => {
  const window = await here.chrome.open(here.house.cook, "/config/integrations/integration/chefiq_local");
  await window.press("Add base station");
  await window.see("Pair a base station"); await picture(window, "station");
  await window.press("Submit");
  await window.see("Press the power button of the base station twice"); await picture(window, "station-press");
  await simulate("station", { press: true });
  await until(() => station()?.connected, 40, "the connection");
  await window.see("Skip and finish", 10).catch(() => window.see("Success")); await picture(window, "station-paired");
  await until(() => station().probes.length === 2, 10, "its probes");
  await window.close();
});

test("a probe that no receiver reaches is heard through it", async () => {
  await simulate("set", { name: "Probe 2", far: true, radius: 3, oven: 325 });
  await until(() => page.probe(KEY2).reach.length === 1 && page.probe(KEY2).reach[0].kind === "station" && !page.probe(KEY2).quiet && page.probe(KEY2).air > 100, 60, "only the station to hear it");
  await until(() => page.probe(KEY2).via === station().name, 20, "the next reading that is kept to say so");
  assert.equal(page.probe(KEY2).docked, false);
  await say("start", { probe: KEY2, food: "ham", alert: 150 });
  const rows = page.trails[KEY2].map((r) => r[0]);
  assert.deepEqual(rows, [...new Set(rows)].sort((a, b) => a - b), "each reading once, in order");
});

test("its dock is no food", async () => {
  await say("start", { probe: KEY1, food: "steak", alert: 125 });
  await simulate("set", { name: "Probe 1", heard: false });
  await until(() => page.probe(KEY1).docked === true, 60, "it to lie in its dock");
  assert.equal(page.cook(KEY1)?.stage, "cooking", "the dock does not end a cook");
  await simulate("set", { name: "Probe 1", heard: true });
  await until(() => page.probe(KEY1).docked === false, 30, "it to be out again");
  await say("end", { probe: KEY1 });
});

test("it switches itself off in the middle of a cook, and comes back", async () => {
  await simulate("station", { on: false });
  await until(() => !station().connected, 15, "the page to say it");
  assert.ok(page.cook(KEY2), "the cook goes on");
  await wait(3);
  await simulate("station", { on: true });
  await until(() => station().connected && page.probe(KEY2).reach.length === 1, 90, "it to be back by itself");
  const lines = (await here.house.log()).filter((line) => line.includes("The base station"));
  assert.ok(lines.length <= 2, lines.join("\n"));
});

test("a restart connects to it again", async () => {
  here.house.configure({ ...LYING, station: "paired", thermometers: [LYING.thermometers[0], { ...LYING.thermometers[1], far: true, radius: 3, into: 600 }] });
  await here.house.restart();
  page = await watch(here.house.cook);
  await until(() => station()?.connected && page.probe(KEY2).reach[0]?.kind === "station", 90, "the connection");
  assert.ok(page.cook(KEY2));
  assert.equal(await value("binary_sensor.iq_sense_100_connected"), "on");
});

test("it is lent to the app, and taken back", async () => {
  await say("station/change", { station: KEY, use: false });
  await until(() => station().use === false && !station().connected, 15, "it to be let go");
  await wait(8);
  assert.equal(station().connected, false);
  await say("station/change", { station: KEY, use: true, name: "Beside the oven" });
  await until(() => station().connected && station().name === "Beside the oven", 90, "it to be used again");
});

test("it is unpaired, and can be paired from the page", async () => {
  await say("station/remove", { station: KEY });
  await until(() => page.now.stations.length === 0, 10, "it to go");
  assert.ok(!(await here.house.cook.do("config/device_registry/list")).some((d) => d.identifiers.some(([, key]) => key === KEY)), "its device is gone");
  assert.equal(await here.house.cook.refusal("chefiq_local/station/remove", { station: KEY }), "no_station");
  await simulate("station", { reset: true });
  const seen = []; await say("station/pair", { address: STATION }, (e) => seen.push(e));
  await until(() => seen[0]?.step === "waiting" && seen[0].left, 5, "it to wait for the button");
  await wait(2);
  await simulate("station", { press: true });
  await until(() => seen.at(-1).step === "done", 30, "the pairing").catch((err) => { throw new Error(`${err.message}: ${JSON.stringify(seen)}`); });
  await until(() => station()?.connected, 40, "the connection");
});

test("the diagnostics and the log keep its address for themselves", async () => {
  const [{ entry_id }] = await here.house.cook.do("config_entries/get", { domain: "chefiq_local" });
  const text = JSON.stringify((await here.house.cook.rest("GET", `/api/diagnostics/config_entry/${entry_id}`)).data).toLowerCase();
  assert.ok(!text.includes(STATION.toLowerCase()) && !text.includes(KEY), "the diagnostics");
  assert.ok(text.includes("station"));
});
