// What a cook has to survive, and what is left when the integration goes: restarts, a power cut, a reload, damaged files, stored data of
// before, Home Assistant's own Chef iQ integration beside it, and its removal.
import { test } from "node:test";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { KEY1, KEY2, assert, here, houseFor, until, wait, watch } from "./common.mjs";

houseFor({}, { taken: true });
const entry = async (domain = "chefiq_local") => (await here.house.cook.do("config_entries/get", { domain }))[0];
const issues = async (domain = "chefiq_local") => (await here.house.cook.do("repairs/list_issues")).issues.filter((i) => i.domain === domain);
const value = async (id) => (await here.house.cook.rest("GET", `/api/states/${id}`).catch(() => ({ state: null }))).state;
const store = () => join(here.house.config, ".storage/chefiq_local");
const ready = (page) => until(() => page.trails?.[KEY1] && page.now && !page.now.probes[0]?.quiet && page.now, 20, "the page to know everything");
let page;

test("a restart in the middle of a cook", async () => {
  await here.house.cooking();
  page = await watch(here.house.cook); await ready(page);
  const before = { cooks: Object.fromEntries(Object.entries(page.now.cooks).map(([k, c]) => [k, [c.id, c.stage, c.alert, Math.round(c.began)]])), rows: page.trails[KEY1].length, past: page.past.past.map((p) => p.id) };
  assert.deepEqual([Object.keys(before.cooks).length, page.now.cooks[KEY2].stage, before.past.length], [2, "out", 3]);
  await here.house.restart();
  page = await watch(here.house.cook); await ready(page);
  assert.deepEqual(Object.fromEntries(Object.entries(page.now.cooks).map(([k, c]) => [k, [c.id, c.stage, c.alert, Math.round(c.began)]])), before.cooks);
  assert.deepEqual(page.past.past.map((p) => p.id), before.past);
  assert.ok(page.trails[KEY1].length >= before.rows && page.trails[KEY1].at(-1)[0] - page.trails[KEY1].at(-20)[0] < 600, "no hole in the curve");
  await until(() => page.now.cooks[KEY1].forecast, 40, "a forecast again");
  assert.equal(await value("sensor.probe_1_stage"), "cooking");
});

test("a power cut a moment after somebody pressed", async () => {
  await here.house.cook.do("chefiq_local/mark", { probe: KEY1, kind: "basted", text: "Butter" });
  await here.house.cook.do("chefiq_local/end", { probe: KEY2 });
  await wait(2.5);
  await here.house.stop(true); await here.house.start();
  page = await watch(here.house.cook); await ready(page);
  assert.deepEqual([page.now.cooks[KEY1].marks.map((m) => m.text), page.now.cooks[KEY2], page.past.past.length], [["Butter"], undefined, 4]);
  here.expected.push("The system could not validate that the sqlite3 database", "Ended unfinished session");   // the recorder's own
});

test("a reload, with the page open", async () => {
  page.all.length = 0;
  const { entry_id } = await entry(), rows = page.trails[KEY1].length;
  await here.house.cook.rest("POST", `/api/config/config_entries/entry/${entry_id}/reload`);
  await until(() => page.all.some((m) => m.type === "away") && page.all.at(-1).type === "now", 10, "the page to go on by itself");
  assert.ok(page.now.cooks[KEY1] && page.trails[KEY1].length >= rows);
  page.all.length = 0;
  await wait(11);
  const seen = page.all.filter((m) => m.type === "now").length;
  assert.ok(seen >= 2 && seen <= 4, `${seen} times in 11 s, so something runs twice or not at all`);   // every 5 s, and after a forecast
});

test("switched off and on again", async () => {
  const { entry_id } = await entry(), cook = here.house.cook;
  await cook.do("config_entries/disable", { entry_id, disabled_by: "user" });
  assert.equal(page.all.at(-1).type, "away");
  assert.equal(await cook.refusal("chefiq_local/end", { probe: KEY1 }), "not_loaded");
  assert.ok(!Object.keys(await cook.do("get_panels")).includes("cook"));
  const refused = await cook.ask("call_service", { domain: "chefiq_local", service: "finish", service_data: { probe: 1 } });
  assert.match(refused.error.message, /is not running/); here.expected.push("The integration is not running");
  assert.equal(await value("sensor.probe_1_middle"), null);
  await cook.do("config_entries/disable", { entry_id, disabled_by: null });
  await until(() => page.now?.cooks[KEY1] && page.all.at(-1).type !== "away", 15, "it to go on");
});

test("files that are damaged", async () => {
  const good = readFileSync(store(), "utf8"), kept = (name) => readdirSync(join(here.house.config, ".storage")).filter((f) => f.startsWith("chefiq_local.") && f.includes(name));
  // Half of a file, as after a full disk. Home Assistant itself puts it aside and says so
  await here.house.stop(); writeFileSync(store(), good.slice(0, good.length / 2)); await here.house.start();
  here.expected.push("Unrecoverable error decoding storage chefiq_local", "Could not parse JSON content: /config/.storage/chefiq_local");
  page = await watch(here.house.cook); await until(() => page.now, 10, "the page");
  assert.deepEqual([page.now.probes.length, Object.keys(page.now.cooks).length, kept("corrupt").length], [2, 0, 1]);
  assert.equal((await issues("homeassistant")).length, 1);
  // A file that is one, with something wrong in it
  const odd = JSON.parse(good); odd.data.probes[KEY1].trail[3] = "x";
  await here.house.stop(); writeFileSync(store(), JSON.stringify(odd)); await here.house.start();
  here.expected.push("The stored cooks cannot be read (ValueError");
  assert.equal(kept("broken").length, 1);
  assert.deepEqual((await issues()).map((i) => [i.issue_id, i.is_fixable, i.translation_placeholders.file.includes("/config/.storage/chefiq_local.broken.")]), [["store_broken", true, true]]);
  const flow = await here.house.cook.rest("POST", "/api/repairs/issues/fix", { handler: "chefiq_local", issue_id: "store_broken" });
  await here.house.cook.rest("POST", `/api/repairs/issues/fix/${flow.flow_id}`, {});
  assert.deepEqual(await issues(), []);
  // A newer version
  await here.house.stop(); writeFileSync(store(), JSON.stringify({ ...JSON.parse(good), version: 9 })); await here.house.start();
  here.expected.push("The stored cooks cannot be read (UnsupportedStorageVersionError");
  assert.equal((await issues()).length, 1);
  // And the good one again
  await here.house.stop(); writeFileSync(store(), good); await here.house.start();
  page = await watch(here.house.cook); await ready(page);
  assert.ok(page.now.cooks[KEY1] && page.past.past.length === 4);
  assert.deepEqual(await issues(), [], "what was wrong before is no longer said");
});

test("what was stored in the first format", async () => {
  await here.house.stop();
  const good = readFileSync(store(), "utf8"), { data } = JSON.parse(good), names = { [KEY1]: "left", [KEY2]: "right" };
  const old = { version: 1, minor_version: 1, key: "chefiq_local", data: {
    probes: Object.fromEntries(Object.entries(data.probes).map(([key, { facts, since, ...p }]) => [names[key], { ...p, address: `AA:BB:CC:00:00:0${key.at(-1)}` }])),
    cooks: Object.fromEntries(Object.entries(data.cooks).map(([key, c]) => [names[key], { ...c, probe: names[key] }])),
    past: data.past.map(({ number, name, color, cut, seen, ...c }) => ({ ...c, probe: names[c.probe] })) } };
  writeFileSync(store(), JSON.stringify(old));
  await here.house.start();
  page = await watch(here.house.cook); await ready(page);
  assert.deepEqual([page.now.cooks[KEY1].id, page.now.cooks[KEY1].probe, page.past.past.length, new Set(page.past.past.map((p) => p.probe)).size], [data.cooks[KEY1].id, KEY1, 4, 2]);
  assert.deepEqual(await issues(), []);
});

test("Home Assistant's own Chef iQ integration listens to the same thermometer", async () => {
  const cook = here.house.cook, flow = await until(async () => (await cook.do("config_entries/flow/progress")).find((f) => f.handler === "chef_iq" && f.context.unique_id === "AA:BB:CC:00:00:01"), 20, "it to find it");
  assert.equal((await cook.rest("POST", `/api/config/config_entries/flow/${flow.flow_id}`, {})).type, "create_entry");
  const theirs = await until(async () => { const id = (await cook.do("config/entity_registry/list")).find((e) => e.platform === "chef_iq" && e.entity_id.includes("battery"))?.entity_id; return (await value(id)) === "90" && id; }, 20, "its battery");
  assert.ok(theirs);
  const devices = (await cook.do("config/device_registry/list")).filter((d) => d.manufacturer?.startsWith("Chef iQ") || d.name?.startsWith("CQ60"));
  assert.equal(devices.filter((d) => d.config_entries.length > 1).length, 0, "they are not mixed into one device");
  assert.ok(Number(await value("sensor.probe_1_middle")) > 60);
  await cook.rest("DELETE", `/api/config/config_entries/entry/${(await entry("chef_iq")).entry_id}`);
  await wait(6);
  assert.ok(!page.now.probes[0].quiet && Number(await value("sensor.probe_1_middle")) > 60, "ours goes on");
});

test("removed, and nothing is left", async () => {
  const cook = here.house.cook, { entry_id } = await entry();
  await cook.do("chefiq_local/change", { probe: KEY1, phones: Object.values(here.phones) });
  await until(() => here.house.messages("Pixel").at(-1)?.data.live_update, 10, "a card on the phone");
  await cook.rest("DELETE", `/api/config/config_entries/entry/${entry_id}`);
  await until(() => ["iPhone", "Pixel"].every((phone) => here.house.messages(phone).at(-1).message === "clear_notification"), 5, "the cards to go");
  assert.deepEqual([await entry(), await issues(), page.all.at(-1).type], [undefined, [], "away"]);
  assert.ok(!Object.keys(await cook.do("get_panels")).includes("cook"));
  assert.ok(!(await cook.do("config/device_registry/list")).some((d) => JSON.stringify(d.identifiers).includes("chefiq_local")));
  assert.ok(!(await cook.do("config/entity_registry/list")).some((e) => e.platform === "chefiq_local"));
  assert.ok(!(await cook.rest("GET", "/api/states")).some((s) => /probe_1|probe_2/.test(s.entity_id)));
  assert.ok(!(await (await fetch(here.house.notes.url)).text()).includes("chefiq_local"), "no script on the pages of Home Assistant");
  await until(async () => (await cook.do("config_entries/flow/progress")).filter((f) => f.handler === "chefiq_local").length === 2, 20, "the thermometers to be found again");
  await here.house.stop();
  // What Home Assistant remembers of every device and entity that was there, for some time, is not ours
  const files = readdirSync(join(here.house.config, ".storage")).filter((f) => !/^(core\.(device_registry|entity_registry|restore_state)|homeassistant\.exposed|repairs|marketplace|chefiq_local\.(corrupt|broken))/.test(f));
  const left = files.filter((f) => f === "chefiq_local" || /chefiq_local|probe_1/.test(readFileSync(join(here.house.config, ".storage", f), "utf8")));
  assert.deepEqual(left, []);
  await here.house.start();
  await until(async () => (await here.house.cook.do("config_entries/flow/progress")).filter((f) => f.handler === "chefiq_local").length === 2, 30, "them to be found after a restart too");
});
