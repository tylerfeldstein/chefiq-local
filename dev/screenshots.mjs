// Takes the pictures inside Home Assistant for the guides, from a house of its own with pretended thermometers (dev/house):
//
//     node dev/screenshots.mjs            about five minutes, because a repair issue comes three minutes after a start at the earliest
//
// Needs what dev/house needs (Docker), Google Chrome and cwebp. It removes a house that is running already, and its own at the end.
// HOUSE is the folder of the house, as in dev/house. The addresses and the phones in the pictures are invented.
import { mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { ROOT, webp } from "./chrome.mjs";
import { chrome } from "./house/browser.mjs";
import { until, wait } from "./house/hass.mjs";
import { House } from "./house/house.mjs";

const OUT = join(ROOT, "docs/images/house"), folder = mkdtempSync(join(tmpdir(), "chefiq-screenshots-")), ENTRY = "/config/integrations/integration/chefiq_local";
mkdirSync(OUT, { recursive: true });
const shot = async (page, name, height) => {
  await wait(1);   // until nothing slides or fades any more
  if (height) { await page.size(height); await wait(0.8); }
  const file = join(folder, `${name}.png`);
  await page.picture(file);
  console.log(`house/${name}.webp  ${webp(readFileSync(file), join(OUT, `${name}.webp`), 82)} KB`);
};
const browser = await chrome();
const open = async (path, width = 1000, height = 640, dark = false) => {
  const page = await browser.open(house.cook, path, { width, height, scale: 1.5, dark });
  page.size = (to) => page.send("Emulation.setDeviceMetricsOverride", { width, height: to, deviceScaleFactor: 1.5, mobile: false });
  return page;
};
let house;
const slow = setTimeout(() => { console.error("gave up after nine minutes"); process.exit(1); }, 540_000);

try {
  // Somebody who has nothing yet
  house = await House.up();
  await until(async () => (await house.cook.do("config_entries/flow/progress")).filter((f) => f.handler === "chefiq_local").length === 2, 30, "both to be found");
  let page = await open("/config/integrations/dashboard", 1000, 780);
  await page.see("Probe 2\nChef iQ (local)", 30);
  await shot(page, "discovered");
  await page.press({ text: "Add", near: "Probe 1" });
  await page.see("Probe 1 is heard");
  await shot(page, "adding");
  await page.press("Submit");
  await page.press("Skip and finish");
  await page.go("/config/integrations/dashboard");
  await page.press({ text: "Add", near: "Probe 2" });
  await page.press("Submit");
  await page.see("Probe 2 was added to Cook");
  await page.close();
  page = await open(ENTRY, 1000, 760);
  await page.see("Probe 2");
  await shot(page, "integration");
  await page.close();

  // And with something in the oven
  await house.choose();
  await house.cooking();
  const began = Date.now();
  await until(async () => (await house.cook.rest("GET", "/api/states/sensor.probe_1_ready_at")).state.startsWith("20"), 60, "a forecast");
  page = await open("/cook", 1180, 760, true);
  await page.see("Beef roast", 30);
  await wait(3);
  await shot(page, "sidebar");
  await page.close();
  const device = (await house.cook.do("config/device_registry/list")).find((d) => d.name === "Probe 1");
  page = await open(`/config/devices/device/${device.id}`, 1000, 900);
  await page.see("Highest while resting", 30);
  await shot(page, "device");
  await page.close();
  if (process.env.LIST) console.log((await house.cook.rest("GET", "/api/states")).map((s) => `${s.entity_id}  ${s.state}  ${JSON.stringify(s.attributes)}`).join("\n"));

  await house.cook.action("chefiq_simulator.receivers", { names: [] });
  await until(async () => (await house.cook.do("repairs/list_issues")).issues.some((i) => i.translation_key === "no_receiver"), Math.max(20, 230 - (Date.now() - began) / 1000), "the repair issue");
  page = await open("/config/repairs", 1000, 620);
  await page.see("Cook cannot hear your thermometers", 30);
  await wait(2);   // a press on the list while it is still being filled goes nowhere
  await page.press("Cook cannot hear your thermometers");
  await page.see("This message goes away by itself");
  await shot(page, "repair");
} finally {
  clearTimeout(slow);
  await browser.close();
  await House.down();
  rmSync(folder, { recursive: true, force: true });
}
process.exit();
