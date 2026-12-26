// What should not happen, and does: packets that nobody understands, a clock that jumps, no receiver, a phone that is gone, or a push service that
// does not answer.
import { randomBytes } from "node:crypto";
import { test } from "node:test";
import { KEY1, KEY2, ONE, assert, here, houseFor, until, wait, watch } from "./common.mjs";

houseFor({}, { taken: true });
const simulate = (action, data, answer) => here.house.cook.action(`chefiq_simulator.${action}`, data, answer);
const say = (command, fields) => here.house.cook.do(`chefiq_local/${command}`, fields);
const issues = async () => (await here.house.cook.do("repairs/list_issues")).issues.filter((i) => i.domain === "chefiq_local");
const flows = async () => (await here.house.cook.do("config_entries/flow/progress")).filter((f) => f.handler === "chefiq_local");
let page, began;

test("packets that nobody understands", async () => {
  began = Date.now();
  page = await watch(here.house.cook);
  await until(() => page.now && !page.now.probes[0].quiet, 10, "the first reading");
  await simulate("set", { name: "Probe 1", heard: false });
  const tips = page.probe(KEY1).tips;
  for (let n = 0; n < 300; n++) {   // from a thermometer that was added, and from strangers
    const message = randomBytes(n % 40); if (message.length > 1) message[1] = 0x60 | (message[1] & 15);   // no version that there is
    await simulate("say", { address: ONE, message: message.toString("hex") });
    await simulate("say", { address: `AA:BB:CC:00:03:${(n % 256).toString(16).padStart(2, "0")}`, message: message.toString("hex"), name: ["CQ60", "", "iQ Sense 7"][n % 3] });
  }
  await wait(6);
  assert.deepEqual(page.probe(KEY1).tips, tips, "none of them is taken for a temperature");
  assert.deepEqual(await flows(), []);
});

test("cut and mixed packets of the known version", async () => {
  for (let n = 0; n < 300; n++) {
    const message = randomBytes(2 + (n % 24)); message[0] = [0, 1, 3, 2, 15][n % 5]; message[1] = [0x50, 0x40, 0x30, 0x20][n % 4];
    await simulate("say", { address: "AA:BB:CC:00:00:02", message: message.toString("hex") });
  }
  page.all.length = 0;
  await until(() => page.all.some((m) => m.type === "now"), 6, "the page to be told");
  await simulate("set", { name: "Probe 2", heard: true });
});

test("only unknown packets for five minutes: a repair issue, which goes by itself", async () => {
  await simulate("say", { address: ONE, message: "0160aabbcc" });
  await simulate("clock", { later: 310 });
  await simulate("say", { address: ONE, message: "0160aabbcc" });
  const [issue] = await until(async () => { const found = await issues(); return found.length && found; }, 10, "the issue");
  assert.deepEqual([issue.translation_key, issue.translation_placeholders.name], ["unknown_packets", "Probe 1"]);
  const [{ entry_id }] = await here.house.cook.do("config_entries/get", { domain: "chefiq_local" });
  const text = JSON.stringify(await here.house.cook.rest("GET", `/api/diagnostics/config_entry/${entry_id}`));
  assert.ok(text.includes("0160aabbcc") && text.includes("not_understood"), "the packets are in the diagnostics");
  for (const secret of [ONE, KEY1, "iPhone", "Pixel", "Probe 1", ...Object.values(here.phones), ...Object.values(here.house.notes.phones)]) assert.ok(!JSON.stringify(JSON.parse(text).data).toLowerCase().includes(secret.toLowerCase()), `${secret} is in the diagnostics`);
  await simulate("set", { name: "Probe 1", heard: true });
  await until(async () => (await issues()).length === 0, 15, "it to go by itself");
});

test("the clock jumps back and ahead in the middle of a cook", async () => {
  await simulate("set", { name: "Probe 1", radius: 6, oven: 325 });
  await simulate("pass", { seconds: 1800 });
  await say("start", { probe: KEY1, food: "beef-roast", alert: 135 });
  await until(() => page.cook(KEY1), 10, "the cook");
  const cooked = () => page.now.time - page.cook(KEY1).began, rows = page.trails[KEY1].length, before = cooked();
  await simulate("clock", { later: -7200 });
  await until(() => page.now.time < Date.now() / 1000 - 7000 && !page.probe(KEY1).quiet && Math.abs(cooked() - before) < 60, 15, "the cook in the new time");
  assert.ok(page.now.cooks[KEY1].began < page.now.time);
  await simulate("clock", { later: 2110 });   // the time server answers
  await until(() => page.now.time > Date.now() / 1000 + 2000, 15, "the time again");
  await until(() => !page.probe(KEY1).quiet, 15, "it to be heard");
  assert.ok(Math.abs(cooked() - before) < 90, `it cooks for ${cooked()} s after that, before it was ${before}`);
  await simulate("clock", { later: 9 * 3600 });
  await until(() => page.now.time > Date.now() / 1000 + 8 * 3600, 15, "nine hours later");
  assert.ok(page.cook(KEY1), "a clock that jumps ahead does not end a cook whose thermometer is heard");
  assert.ok(rows > 50);
});

test("a phone that is gone, and a push service that refuses or does not answer", async () => {
  const cook = here.house.cook, { iPhone, Pixel } = here.phones;
  here.house.push("iPhone", "never");
  await say("start", { probe: KEY2, food: "ham", alert: 71, phones: [iPhone, Pixel] });   // it is that warm already
  await until(() => here.house.messages("Pixel").some((m) => m.data?.push?.sound?.critical), 45, "the alarm on the other one");
  await say("end", { probe: KEY2 });
  here.house.push("iPhone"); here.house.push("Pixel", 500);
  await say("start", { probe: KEY2, food: "ham", phones: [Pixel] });
  await until(() => here.house.messages("Pixel").at(-1).answer === "500", 10, "it to be refused");
  await say("end", { probe: KEY2 }); here.house.push("Pixel");
  here.expected.push("[homeassistant.components.mobile_app.notify]", "A message to iPhone did not go out");
  const said = (await here.house.log()).filter((line) => line.includes("chefiq_local") && line.includes("did not go out"));
  assert.ok(said.length <= 1, said.join("\n"));
  await cook.rest("DELETE", `/api/config/config_entries/entry/${(await cook.do("config_entries/get", { domain: "mobile_app" })).find((e) => e.entry_id === Pixel).entry_id}`);
  assert.deepEqual((await say("phones")).phones.map((p) => [p.name, p.gone]).sort(), [["Pixel", true], ["iPhone", false]]);
});

test("no receiver, and a phone that is gone: said after three minutes, and gone by itself", async () => {
  await simulate("receivers", { names: [] });
  await until(async () => (await issues()).length === 2, Math.max(20, 215 - (Date.now() - began) / 1000), "both issues");
  const all = await issues();
  assert.deepEqual(all.map((i) => i.translation_key).sort(), ["no_receiver", "phone_gone"]);
  const seek = []; await here.house.cook.do("chefiq_local/seek", {}, (e) => seek.push(e));
  await until(() => seek.some((e) => e.type === "radio" && e.problem === "none" && !e.receivers.length), 5, "the page to hear of it");
  const [{ entry_id }] = await here.house.cook.do("config_entries/get", { domain: "chefiq_local" });
  const flow = await here.house.cook.rest("POST", "/api/config/config_entries/subentries/flow", { handler: [entry_id, "probe"] });
  assert.deepEqual([flow.type, flow.reason], ["abort", "no_receiver"]);
  await simulate("receivers", { names: ["Kitchen"] });
  await until(async () => !(await issues()).some((i) => i.translation_key === "no_receiver"), 15, "that one to go by itself");
  await until(() => seek.at(-2)?.problem === null || seek.findLast((e) => e.type === "radio").problem === null, 10, "the page to hear of it");
  const { issue_id } = (await issues())[0], fix = await here.house.cook.rest("POST", "/api/repairs/issues/fix", { handler: "chefiq_local", issue_id });
  await here.house.cook.rest("POST", `/api/repairs/issues/fix/${fix.flow_id}`, {});
  await until(async () => (await issues()).length === 0, 10, "the other one to go");
  assert.deepEqual((await say("phones")).phones.map((p) => p.name), ["iPhone"]);
});
