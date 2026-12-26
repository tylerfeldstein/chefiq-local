// What the tests of the house share. Each file has a house of its own.
import assert from "node:assert/strict";
import { after, before } from "node:test";
import { existsSync, mkdirSync } from "node:fs";
import { join } from "node:path";
import { chrome } from "../../dev/house/browser.mjs";
import { FOLDER, House, ROOT } from "../../dev/house/house.mjs";

export { assert };
export * from "../../dev/house/hass.mjs";
export * from "../../dev/house/house.mjs";

const PICTURES = join(FOLDER, "pictures");
export const here = { expected: existsSync(join(ROOT, "custom_components/chefiq_local/frontend/page.js")) ? [] : ["The files of the page are missing"] };   // house, chrome (if it is wanted), and what may stand in the log because the test caused it

export function houseFor(options = {}, { browser = false, taken = false } = {}) {
  before(async () => {
    mkdirSync(PICTURES, { recursive: true });
    here.house = await House.up(options);
    if (taken) { await here.house.take(); here.phones = await here.house.choose(); }
    if (browser) here.chrome = await chrome();
  });
  after(async () => {
    await here.chrome?.close();
    try {
      const wrong = await complaints();
      assert.deepEqual(wrong, [], "Something was written into the log");
      // Home Assistant itself asks these for its list of custom integrations and for their pictures
      assert.deepEqual(here.house.names().filter((name) => !["data-v2.hacs.xyz", "brands.home-assistant.io"].includes(name)), [], "Something was looked for in the internet");
    } finally {
      if (!process.env.KEEP) await House.down();
      setTimeout(() => process.exit(), 500).unref();
    }
  });
}

// Every warning and error, no matter from whom: this house has nothing in it that should complain. A traceback belongs to the line before it
export async function complaints() {
  const lines = (await here.house.log()).filter((line) => / (DEBUG|INFO|WARNING|ERROR|CRITICAL) \(/.test(line) || line.startsWith("Traceback"));
  const allowed = (line = "") => line.includes("has not been tested by Home Assistant") || here.expected.some((text) => line.includes(text));
  return lines.filter((line, i) => !/ (DEBUG|INFO) \(/.test(line) && !allowed(line) && !(line.startsWith("Traceback") && allowed(lines[i - 1])));
}

export const picture = (page, name) => page.picture(join(PICTURES, `${name}.png`));

// The page of the integration as a program: everything that it is told, the newest of each kind
export async function watch(hass) {
  const seen = { all: [] };
  await hass.do("chefiq_local/subscribe", {}, (event) => {
    seen.all.push(event);
    if (event.type === "trail") (seen.trails ??= {})[event.probe] = event.rows;
    else seen[event.type] = event;
  });
  seen.cook = (key) => seen.now?.cooks[key];
  seen.probe = (key) => seen.now?.probes.find((p) => p.key === key);
  return seen;
}
