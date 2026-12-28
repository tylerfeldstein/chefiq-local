// A cook from its first press to its last: what the pages of two people, two phones, the entities, an automation and the history get of it.
// The simulated food is thin and the clock runs ahead (chefiq_simulator.pass), so an hour takes seconds.
import { test } from "node:test";
import { KEY1, KEY2, assert, here, houseFor, until, wait, watch } from "./common.mjs";

houseFor({}, { taken: true });
here.expected.push("Error handling message: Unauthorized (unauthorized) Guest", "This cook is already over", "There is no such thermometer", "The target has to be between");   // Home Assistant writes down what it refuses
const OUT = `CHEFIQ_OUT_${KEY1}`;
let cook, guest, mine, theirs;
const simulate = (action, data, answer) => cook.action(`chefiq_simulator.${action}`, data, answer);
const say = (command, fields) => cook.do(`chefiq_local/${command}`, fields);
const state = async (id) => cook.rest("GET", `/api/states/${id}`);
const value = async (id) => (await state(id)).state;
const loud = (phone) => here.house.messages(phone).filter((m) => m.data?.push?.sound?.critical === 1);
const alerts = (phone) => here.house.messages(phone).filter((m) => m.title && !m.data.live_update);
const cards = (phone) => here.house.messages(phone).filter((m) => m.data?.live_update);
// Until the pages say so
const seen = (true_, what) => until(() => true_(mine) && true_(theirs), 12, what);
// Lets time go by until something is so
async function pass(true_, minutes, what) {
  for (let i = 0; i < minutes; i += 2) { await simulate("pass", { seconds: 120 }); if (await true_()) return; }
  throw new Error(`${what} did not happen in ${minutes} minutes`);
}

test("two people have the page open, one of them does not manage it", async () => {
  ({ cook, guest } = here.house);
  mine = await watch(cook); theirs = await watch(guest);
  await seen((p) => p.menu && p.now?.probes.length === 2 && p.trails, "the pages to know everything");
  assert.deepEqual([mine.menu.manage, theirs.menu.manage, mine.menu.units, mine.menu.page], [true, false, "F", "cook"]);
  assert.equal(mine.menu.phones.find((p) => p.key === mine.menu.mine).name, "iPhone");
  assert.equal(theirs.menu.phones.find((p) => p.key === theirs.menu.mine).name, "Pixel");
  assert.ok(mine.probe(KEY1).address && !theirs.probe(KEY1).address, "only who manages sees addresses");
  for (const [command, fields] of [["seek", {}], ["phones", {}], ["phones/test", { key: "x", kind: "alarm" }], ["probe/remove", { probe: KEY1 }], ["settings", { title: "x" }]]) {
    assert.equal(await guest.refusal(`chefiq_local/${command}`, fields), "unauthorized", command);
  }
  await until(() => mine.probe(KEY1).reach.length === 2 && mine.probe(KEY1).via === "Kitchen", 10, "both receivers");
});

test("the phones are tried", async () => {
  await say("phones/test", { key: here.phones.iPhone, kind: "alarm" });
  await say("phones/test", { key: here.phones.Pixel, kind: "card" });
  const [[alarm], [card]] = await until(() => { const both = [loud("iPhone"), cards("Pixel")]; return both.every((b) => b.length) && both; }, 5, "the tests to arrive");
  assert.match(alarm.title + alarm.message, /^Test: .*Nothing is cooking/);
  assert.deepEqual([alarm.data.push["interruption-level"], alarm.data.actions], ["critical", []]);
  assert.match(card.message, /Nothing is cooking/);
  assert.equal(await cook.refusal("chefiq_local/phones/test", { key: "gone", kind: "alarm" }), "not_sent");
});

test("an automation waits for the alarm", async () => {
  await cook.rest("POST", "/api/config/automation/config/ready", { alias: "Ready", mode: "queued", triggers: [{ trigger: "state", entity_id: "event.probe_1_cook", not_from: ["unavailable"] }],
    actions: [{ action: "notify.mobile_app_pixel", data: { message: "Automation: {{ trigger.to_state.attributes.event_type }} {{ trigger.to_state.attributes.food }}" } }] });
  await until(async () => (await value("automation.ready")) === "on", 10, "the automation");
});

test("a cook begins, and both see it at once", async () => {
  await simulate("set", { name: "Probe 1", radius: 2, oven: 400 });
  await simulate("pass", { seconds: 300 });
  await until(async () => Number(await value("sensor.probe_1_air")) > 150, 20, "the heat");
  await seen((p) => p.cook(KEY1)?.auto, "a cook that nobody started");
  assert.deepEqual([await value("sensor.probe_1_food"), await value("sensor.probe_1_stage"), await value("number.probe_1_target")], ["other", "cooking", "unknown"]);
  const { press } = await say("start", { probe: KEY1, food: "steak", alert: 125, phones: Object.values(here.phones) });
  assert.equal(typeof press, "number");
  await seen((p) => p.cook(KEY1)?.stage === "cooking", "the cook on both pages");
  assert.ok(mine.now.time - mine.cook(KEY1).began > 200, "it began when the food went in, not when somebody pressed");
  assert.ok(!mine.cook(KEY1).auto, "somebody has said what it is");
  assert.equal(await guest.refusal("chefiq_local/start", { probe: KEY1, food: "ham" }), "busy");
  assert.deepEqual([await value("sensor.probe_1_food"), await value("sensor.probe_1_stage"), Number(await value("number.probe_1_target"))], ["steak", "cooking", 125]);
  await until(() => cards("iPhone").length && cards("Pixel").length > 1, 5, "a card on both phones");
  const card = cards("iPhone").at(-1);
  assert.deepEqual([card.title, card.data.url, card.data.tag, card.data.push ?? null], ["Steak", "/cook", `${mine.cook(KEY1).id}-steak`, null]);
});

test("somebody changes something in between", async () => {
  const first = await say("change", { probe: KEY1, alert: 130 });
  await guest.do("chefiq_local/change", { probe: KEY1, alert: 128 });
  assert.equal(await cook.refusal("chefiq_local/undo", { probe: KEY1, press: first.press }), "changed");
  await seen((p) => p.cook(KEY1).alert === 128, "what the second one set");
  assert.deepEqual(await say("change", { probe: KEY1, alert: 128 }), { press: null });   // the same again is nothing
  const both = await Promise.all([say("change", { probe: KEY1, food: "lamb" }), guest.do("chefiq_local/change", { probe: KEY1, food: "lamb" })]);
  assert.equal(both.filter((b) => b.press).length, 1);
  await say("undo", { probe: KEY1 });
  await seen((p) => p.cook(KEY1).food === "steak" && p.cook(KEY1).alert === 128, "it as it was");
  await say("mark", { probe: KEY1, kind: "turned" });
  await until(() => cards("iPhone").at(-1).title === "Steak", 10, "the card of the steak again");
  assert.ok(here.house.messages("iPhone").some((m) => m.message === "clear_notification" && m.data.tag.endsWith("-lamb")), "the card of the lamb is wiped away");
});

test("almost ready, then the alarm on both phones, and once more after two minutes", async () => {
  await pass(() => mine.cook(KEY1).forecast, 20, "a forecast");
  await until(async () => new Date(await value("sensor.probe_1_ready_at")) > new Date(), 65, "the time in the entity");   // a new one at most once a minute
  await pass(() => mine.cook(KEY1)?.stage === "reached", 60, "the target");
  await until(() => loud("iPhone").length === 2 && loud("Pixel").length === 1, 5, "the alarms");
  const [soon, alarm] = alerts("Pixel").slice(-2);
  assert.match(soon.message, /128°/); assert.equal(soon.data.push["interruption-level"], "active");
  assert.deepEqual([alarm.message, alarm.data.push.sound.critical, alarm.data.channel, alarm.data.ttl, alarm.data.priority, alarm.data.actions.map((a) => a.action)], ["Take it out. It reached 128°.", 1, "alarm_stream", 0, "high", [OUT]]);
  await simulate("pass", { seconds: 120 });
  const again = await until(() => loud("Pixel")[1], 5, "the alarm that nobody answered");
  assert.match(again.message, /^Take it out\. It reached 128° [23] min ago\.$/);
  await until(() => cards("Pixel").at(-1).message.startsWith("Take it out"), 5, "the card to say it");
  await until(() => here.house.messages("Pixel").filter((m) => m.message.startsWith("Automation")).map((m) => m.message).join() === "Automation: soon steak,Automation: reached steak", 10, "the automation");
});

test("it is taken out with the key on the phone, rests and is finished", async () => {
  await here.house.press("iPhone", OUT);
  await seen((p) => p.cook(KEY1).stage === "out", "it to be out");
  assert.equal(await value("sensor.probe_1_stage"), "out");
  await simulate("set", { name: "Probe 1", radius: 2, oven: 400, into: 1500, out: 1500 });
  await until(() => mine.cook(KEY1).rest?.likely, 10, "what the rest will do");
  await simulate("pass", { seconds: 600 });
  await until(() => cards("iPhone").at(-1).message.startsWith("Resting"), 5, "the card to say it");
  await until(async () => Number(await value("sensor.probe_1_highest_while_resting")) > 120, 20, "the highest temperature in the entity");
  const { press } = await guest.do("chefiq_local/end", { probe: KEY1 });
  await seen((p) => !p.cook(KEY1) && p.past?.past.length === 1, "it to be over");
  assert.deepEqual([mine.past.past[0].food, mine.past.past[0].alert, mine.past.past[0].marks.length, mine.past.past[0].number], ["steak", 128, 1, 1]);
  await say("undo", { probe: KEY1, press });
  await seen((p) => p.cook(KEY1)?.stage === "out" && p.past.past.length === 0, "it to go on");
  await say("end", { probe: KEY1 });
  await say("review", { cook: (await until(() => mine.past.past[0], 5, "it")).id, verdict: "right", note: "Again" });
  await seen((p) => p.past.past[0]?.verdict === "right", "the verdict");
  for (const phone of ["iPhone", "Pixel"]) await until(() => here.house.messages(phone).findLast((m) => m.data?.tag?.endsWith("-steak"))?.message === "clear_notification", 5, `the card on ${phone} to go`);
  assert.deepEqual([loud("iPhone").length, loud("Pixel").length], [3, 2], "no alarm after it was taken out; the iPhone had one as a test");
});

test("the actions do the same", async () => {
  const act = (name, data, answer) => cook.action(`chefiq_local.${name}`, data, answer);
  await simulate("set", { name: "Probe 2", radius: 3, oven: 325 });
  await simulate("pass", { seconds: 300 });
  const begun = await act("start", { probe: 2, food: "turkey", target: 165, phones: false }, true);
  assert.equal(begun.cook, mine.cook(KEY2)?.id ?? (await until(() => mine.cook(KEY2)?.id, 5, "it")));
  await act("set_target", { probe: 2, target: 170 });
  await cook.action("number.set_value", { entity_id: "number.probe_2_target", value: 171 });
  await act("note", { probe: 2, kind: "basted", text: "Butter" });
  await until(() => mine.cook(KEY2).alert === 171 && mine.cook(KEY2).marks[0]?.text === "Butter", 5, "both");
  await simulate("pass", { seconds: 600 });
  assert.equal(typeof (await act("out", { probe: 2 }, true)).temperature, "number");
  const done = await act("finish", { probe: 2 }, true);
  assert.deepEqual([done.remembered, done.food, done.minutes >= 14], [true, "turkey", true]);
  for (const [name, data, text] of [["finish", { probe: 2 }, "This cook is already over"], ["start", { probe: 9, food: "ham" }, "There is no such thermometer"], ["start", { probe: 2, food: "ham", target: 500 }, "between 60 and 212"]]) {
    const refused = await cook.ask("call_service", { domain: "chefiq_local", service: name, service_data: data });
    assert.ok(!refused.success && refused.error.message.includes(text), JSON.stringify(refused.error));
  }
});

test("what the entities are", async () => {
  const all = (await cook.do("config/entity_registry/list")).filter((e) => e.platform === "chefiq_local" && e.entity_id.includes("probe_1"));
  assert.equal(all.length, 17);
  assert.deepEqual(all.filter((e) => e.disabled_by).map((e) => e.entity_id).sort(), ["sensor.probe_1_electronics", "sensor.probe_1_sensor_1_tip", "sensor.probe_1_sensor_2", "sensor.probe_1_sensor_3", "sensor.probe_1_sensor_4", "sensor.probe_1_signal"]);
  assert.deepEqual([(await state("sensor.probe_1_middle")).attributes.unit_of_measurement, (await state("sensor.probe_1_battery")).state, await value("binary_sensor.probe_1_heard")], ["°F", "90", "on"]);
  const translated = (await cook.do("frontend/get_translations", { language: "en", category: "entity", integration: ["chefiq_local"] })).resources;
  for (const e of all) assert.ok(translated[`component.chefiq_local.entity.${e.entity_id.split(".")[0]}.${e.translation_key}.name`], e.translation_key);
});

test("the house changes to °C, without a restart", async () => {
  await say("start", { probe: KEY1, food: "salmon", alert: 125 });
  await cook.do("config/core/update", { unit_system: "metric" });
  await seen((p) => p.menu.units === "C", "the pages to hear of it");
  await until(async () => { const s = await state("sensor.probe_1_middle"); return s.attributes.unit_of_measurement === "°C" && Number(s.state) < 100; }, 20, "the entity in °C");
  const target = await until(async () => { const s = await state("number.probe_1_target"); return s.attributes.unit_of_measurement === "°C" && s; }, 20, "the target in °C");
  assert.deepEqual([Number(target.state), target.attributes.min, target.attributes.max], [51.7, 16, 100]);
  await cook.action("chefiq_local.set_target", { probe: 1, target: 54 });
  await until(() => mine.cook(KEY1).alert === 129.2, 5, "54 °C exactly");
  await cook.do("config/core/update", { unit_system: "us_customary" });
  await until(async () => (await state("number.probe_1_target")).attributes.unit_of_measurement === "°F", 20, "°F again");
  await say("end", { probe: KEY1 });
});

test("the recorder gets few states", async () => {
  await wait(20);
  const from = new Date(Date.now() - 18e3).toISOString();
  const [states = []] = Object.values(await cook.do("history/history_during_period", { start_time: from, entity_ids: ["sensor.probe_1_air"], minimal_response: true, no_attributes: true }));
  assert.ok(states.length <= 3, `${states.length} states in 18 s`);
});
