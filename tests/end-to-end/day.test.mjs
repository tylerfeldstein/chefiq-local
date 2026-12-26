// Nine thermometers, each with a cook on it, for a whole day: how long a look at everything takes, how much memory and how big a file.
import { test } from "node:test";
import { KEY1, NAME, assert, docker, here, houseFor, until, watch } from "./common.mjs";

houseFor({}, { taken: true });
const simulate = (action, data, answer) => here.house.cook.action(`chefiq_simulator.${action}`, data, answer);
const say = (command, fields) => here.house.cook.do(`chefiq_local/${command}`, fields);
const memory = async () => Number(await docker("exec", NAME, "sh", "-c", "awk '/^VmRSS/ {print $2}' /proc/[0-9]*/status | sort -n | tail -1")) / 1024;

test("nine thermometers for a whole day", async () => {
  for (let n = 1; n <= 9; n++) await simulate("set", { name: `Probe ${n}`, address: `AA:BB:CC:00:00:0${n}`, radius: 5 + n / 2, oven: 225 });
  let page = await watch(here.house.cook);
  for (let n = 3; n <= 9; n++) await say("probe/add", { address: `AA:BB:CC:00:00:0${n}`, number: n });
  await simulate("pass", { seconds: 60 });
  for (const { key } of (await until(() => page.now.probes.length === 9 && page.now, 10, "all nine")).probes) await say("start", { probe: key, food: "brisket", alert: 203, phones: [here.phones.iPhone] });
  const before = await memory(), first = await simulate("pass", { seconds: 1800 }, true);
  let last;
  for (let hour = 0; hour < 24; hour += 2) last = await simulate("pass", { seconds: 7200 }, true);
  const after = await memory(), size = JSON.stringify(here.house.storage("chefiq_local") ?? "").length;
  console.log(`A look at nine cooks takes ${first.median} ms at the beginning and ${last.median} ms (longest ${last.longest}) after 24 h. Memory ${before.toFixed(0)} MB, then ${after.toFixed(0)} MB. The file has ${(size / 1e6).toFixed(1)} MB`);
  assert.ok(last.median < 60, `${last.median} ms every 5 s`);
  assert.ok(after - before < 150, `${after - before} MB more`);
  page = await watch(here.house.cook);
  await until(() => Object.keys(page.trails ?? {}).length === 9 && page.now, 20, "a page that opens now");
  assert.ok(Object.values(page.trails).every((rows) => rows.length <= 1300));
});
