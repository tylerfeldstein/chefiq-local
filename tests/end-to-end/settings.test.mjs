// A stranger in Settings: thermometers are found, added, sought, changed and removed with the mouse, in a browser.
import { test } from "node:test";
import { KEY1, KEY2, assert, here, houseFor, picture, until, wait } from "./common.mjs";

houseFor({}, { browser: true });
const THREE = { name: "Probe 3", address: "AA:BB:CC:00:00:03" };
const entries = async () => (await here.house.cook.do("config_entries/get", { domain: "chefiq_local" }));
const flows = async (name) => (await here.house.cook.do("config_entries/flow/progress")).filter((f) => f.handler === "chefiq_local" && (!name || f.context.title_placeholders?.name === name));
const taken = async () => { const [entry] = await entries(); return entry ? here.house.cook.do("config_entries/subentries/list", { entry_id: entry.entry_id }) : []; };
const simulate = (action, data) => here.house.cook.action(`chefiq_simulator.${action}`, data);
const now = async () => { let said; const { id } = await here.house.cook.ask("chefiq_local/subscribe", {}, (e) => { if (e.type === "now") said ??= e; }); await until(() => said, 10, "the state"); await here.house.cook.do("unsubscribe_events", { subscription: id }); return said; };
let page;

test("a thermometer is found, and one press adds it", async () => {
  await until(async () => (await flows()).length === 2, 30, "both to be found");   // what is found while the list is being opened does not always come into it
  page = await here.chrome.open(here.house.cook, "/config/integrations/dashboard");
  await page.see("Probe 2\nChef iQ (local)", 30);
  await picture(page, "found");
  await page.press({ text: "Add", near: "Probe 1" });
  await page.see("Probe 1 is heard");
  await picture(page, "found-add");
  await page.press("Submit");
  await page.press("Skip and finish");
  assert.deepEqual((await now()).probes.map((p) => [p.key, p.number, p.name, p.color]), [[KEY1, 1, "Probe 1", "#2b2b2b"]]);
});

test("the second one goes into the same entry", async () => {
  await page.go("/config/integrations/dashboard");
  await page.press({ text: "Add", near: "Probe 2" });
  await page.press("Submit");
  await page.see("Probe 2 was added to Cook");
  await picture(page, "found-second");
  assert.equal((await entries()).length, 1);
  assert.deepEqual((await now()).probes.map((p) => p.number), [1, 2]);
  await until(async () => (await here.house.cook.rest("GET", "/api/states/sensor.probe_2_middle")).state.startsWith("72"), 10, "its temperature");
});

test("one with the same number is refused in words, and can have another", async () => {
  await simulate("set", { ...THREE, name: "Probe 1" });
  await until(async () => (await flows("Probe 1")).length, 20, "the third one to be found");
  await page.go("/config/integrations/dashboard");
  await page.press({ text: "Add", near: "Probe 1" });
  await page.see("A number from 1 to 9");
  await page.press({ selector: "input[type=number]" });
  await page.type("1");
  await page.press("Submit");
  await page.see("Another thermometer has this number already.");
  await picture(page, "same-number");
  await page.press({ selector: "input[type=number]" });
  await page.type("3");
  await page.press("Submit");
  await page.see("Probe 3 was added to Cook");
  assert.deepEqual((await now()).probes.map((p) => p.number), [1, 2, 3]);
});

test("one is changed, from its line in Settings", async () => {
  await page.go("/config/integrations/integration/chefiq_local");
  await page.see("Probe 3");
  await picture(page, "entry");
  await page.press({ text: "Change thermometer", near: "Probe 3" });
  await page.see("Leave it empty to use the number as the name.");
  await picture(page, "change");
  await page.press({ selector: "input[type=number]" });
  await page.type("2");
  await page.press("Submit");
  await page.see("Another thermometer has this number already.");
  await page.press({ selector: "input[type=number]" });
  await page.type("7");
  await page.press({ selector: "input[type=text]" });
  await page.type("Smoker");
  await page.press("Submit");
  await page.see("Reconfiguration was successful");
  await until(async () => { const three = (await now()).probes.at(-1); return three.number === 7 && three.name === "Smoker"; }, 5, "the change");
  assert.deepEqual((await taken()).map((s) => s.title), ["Probe 1", "Probe 2", "Smoker"]);
  await page.press("Close");
  await until(async () => !(await page.text()).includes("Reconfiguration was successful"), 5, "the dialog to be gone");   // until then it takes the next press
  await page.press({ text: "Change thermometer", near: "Smoker" });
  await page.see("Leave it empty");
  await page.press({ selector: "input[type=text]" });
  await page.type("");
  await page.press("Submit");
  await page.see("Reconfiguration was successful");
  await until(async () => (await now()).probes.at(-1).name === "Probe 7", 5, "the name that says the number");
});

test("the last one is sought for by hand, while it still is in its dock", async () => {
  await simulate("set", { name: "Probe 4", address: "AA:BB:CC:00:00:04", heard: false, tips: [88, 89, 90, 91] });
  await page.go("/config/integrations/integration/chefiq_local");
  await page.press("Add thermometer");
  await page.see("Take the thermometer out of its dock");
  await picture(page, "seek");
  await wait(3);
  await simulate("set", { name: "Probe 4", heard: true });
  // Home Assistant finds it at the same time. Whoever is first wins, and the other one goes away
  await page.see("Which one?", 30);
  await picture(page, "seek-found");
  assert.match(await page.text(), /Probe 4, 88 °F, -\d+ dBm/);
  await page.press("Submit");
  await page.see("Success", 10).catch(() => page.press("Skip and finish"));
  await until(async () => (await now()).probes.some((p) => p.number === 4), 10, "the fourth one");
  assert.equal((await flows()).length, 0, "nobody is asked about it any more");
});

test("nothing is heard for a minute", async () => {
  await page.go("/config/integrations/integration/chefiq_local");
  await page.press("Add thermometer");
  await page.see("No thermometer was heard", 70);
  await picture(page, "seek-nothing");
});

test("one is removed, and can be found again", async () => {
  await page.go("/config/integrations/integration/chefiq_local");
  await page.press({ text: "Menu", near: "Probe 7", which: 0 });
  await page.press({ text: "Delete", part: true });
  await wait(1);
  await picture(page, "remove");
  await page.press("Delete");   // the question
  await until(async () => !(await now()).probes.some((p) => p.number === 7), 10, "it to go");
  await until(async () => (await flows()).length, 10, "it to be found again");
  const devices = await here.house.cook.do("config/device_registry/list");
  assert.ok(!devices.some((d) => d.identifiers.some(([domain, key]) => domain === "chefiq_local" && key === "aabbcc000003")), "its device is gone");
});

test("the page is called otherwise", async () => {
  await page.go("/config/integrations/integration/chefiq_local");
  await page.press({ text: "Configure", near: "Cook", nth: 0 });
  await page.see("The name in the sidebar");
  await picture(page, "options");
  await page.press({ selector: "input[type=text]" });
  await page.type("Barbecue");
  await page.press("Submit");
  await page.see("Success", 10);
  const [entry] = await entries(), device = (await here.house.cook.do("config/device_registry/list")).find((d) => d.identifiers.some(([domain, key]) => domain === "chefiq_local" && key === entry.entry_id));
  assert.equal(device.name, "Barbecue");
});
