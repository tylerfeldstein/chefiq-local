// Takes the still pictures of the guides from the preview (dev/preview.py), so with simulated food, and makes the icon of the integration from the
// photograph of the probe:
//
//     node dev/pictures.mjs                 all of them
//     node dev/pictures.mjs station card    those whose names begin like this
//
// Needs Node 24, uv, Google Chrome (CHROME=/path/to/chrome for another place), and cwebp (brew install webp, apt install webp).
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { ROOT, chrome, preview, webp } from "./chrome.mjs";

const OUT = join(ROOT, "docs/images"), PHONE = { width: 390, height: 844, scale: 2 }, WIDE = { width: 1180, height: 760, scale: 1.5 }, TALL = (height) => ({ ...PHONE, height });
const ROAST = "oven=225&alert=125&past=1", SEEKING = "await wait(8200);";
const DESK = `[find("css:.desk")]`, SHEET = `[find("css:.sheet")]`, CARDS = `[...find("css:.desk").querySelectorAll(":scope > .card")]`;

// name, address, window, what is pressed before, and what is shown: nothing for the whole window, or code that gives the elements
const PICTURES = [
  ["cook/heating", `/cook?at=100&${ROAST}`, PHONE],
  ["cook/wide", `/cook?at=100&${ROAST}`, WIDE],
  ["cook/reached", `/cook?at=127&${ROAST}`, PHONE],
  ["cook/resting", `/cook?at=125&${ROAST}&out=30`, PHONE],
  ["cook/wide-curves", `/cook?at=100&${ROAST}&marks=1`, WIDE, `await press("Larger curves"); await wait(500);`],
  ["cook/two", `/cook?at=100&${ROAST}&probes=2`, WIDE],
  ["cook/two-phone", `/cook?at=100&${ROAST}&probes=2`, PHONE],
  ["cook/curves", `/cook?at=100&${ROAST}&marks=1`, TALL(1300), "", `[find("css:.card.curve")]`],
  ["cook/inside", `/cook?at=100&${ROAST}`, TALL(1300), `await press("Inside"); await wait(500);`, `[find("css:.card.curve")]`],
  ["cook/quick", `/cook?at=60&oven=225&food=other`, PHONE],
  ["cook/what", `/cook?at=40&oven=225&cook=0&past=1`, TALL(960)],
  ["cook/target", `/cook?at=60&oven=225&past=1`, TALL(1160), `await press("css:.dock [data-do=target]");`, SHEET],
  ["cook/auto", `/cook?at=20&oven=300&cook=0&auto=on`, PHONE],
  ["cook/thick", `/cook?at=8&oven=400&food=steak`, TALL(1460), `await press("css:.dock [data-do=target]"); await wait(400); await press("css:[data-do=thick][data-id='1']");`, SHEET],
  ["cook/note", `/cook?at=100&${ROAST}&marks=1`, PHONE, `await press("Note");`],
  ["cook/undo", `/cook?at=127&${ROAST}`, PHONE, `await press("It is out"); await wait(500);`],
  ["cook/finished", `/cook?at=125&${ROAST}&out=40`, TALL(900), `await press("Finish"); await until("Just right"); await wait(5200);`],
  ["cook/past", `/cook?idle=1&past=1`, TALL(1560), `await press("Beef roast");`, SHEET],
  ["cook/far", `/cook?at=100&${ROAST}&probes=2`, { width: 844, height: 390, scale: 2 }, `await press("Large numbers");`],
  ["cook/idle", `/cook?idle=1&past=1`, PHONE],
  ["cook/quiet", `/cook?at=100&${ROAST}&quiet=6`, PHONE],
  ["cook/put-away", `/cook?idle=1&probes=2&docked=all&station=lost`, PHONE],
  ["cook/docked", `/cook?at=100&${ROAST}&docked=1&station=on`, PHONE],
  ["cook/german", `/cook?at=100&${ROAST}&units=C&lang=de&clock=24`, PHONE],
  ["start/receiver", `/cook?nobody=1`, TALL(530)],
  ["start/no-receiver", `/cook?nobody=1&radio=none`, TALL(760)],
  ["start/thermometer", `/cook?nobody=1`, TALL(844), `await press("Next"); await wait(6500);`],
  ["start/station", `/cook?nobody=1`, TALL(800), `await press("Next"); await wait(6000); await press("Add Probe 1"); await wait(700); await press("Next"); await wait(4800);`],
  ["start/phones", `/cook?nobody=1&phones=none`, TALL(620), `await press("Next"); await wait(6000); await press("Add Probe 1"); await wait(700); await press("Next"); await wait(500); await press("Go on without one"); await wait(4800);`],
  ["start/done", `/cook?nobody=1`, TALL(720), `await press("Next"); await wait(6000); await press("Add Probe 1"); await wait(700); await press("Next"); await wait(500); await press("Go on without one"); await wait(500); await press("Go on without a phone"); await wait(4800);`],
  ["thermometers/list", `/cook/thermometers?idle=1&at=60&probes=2`, TALL(660)],
  ["thermometers/add", `/cook/add?nobody=1&hand=1`, TALL(560), `sessionStorage.setItem("chefiq-later", "1"); await wait(17000);`],
  ["thermometers/nothing", `/cook/add?idle=1&seek=none`, TALL(620), SEEKING],
  ["thermometers/change", `/cook/thermometers?at=30&oven=225&alert=125&probes=2`, TALL(1080), `await press("css:[data-do=probe]");`, SHEET],
  ["thermometers/remove", `/cook/thermometers?idle=1`, TALL(560), `await press("css:[data-do=probe]"); await press("Remove this thermometer");`, SHEET],
  ["station/found", `/cook/station?idle=1`, TALL(560)],
  ["station/paired", `/cook/station?idle=1&press=1`, TALL(420), `await press("Pair iQ Sense 100"); await until("Done"); await wait(300);`],
  ["station/no-window", `/cook/station?idle=1&press=1&pair=no_window`, TALL(420), `await press("Pair iQ Sense 100"); await until("Try again"); await wait(300);`],
  ["station/list", `/cook/thermometers?at=30&oven=225&alert=125&probes=2&station=on`, TALL(844), "", `[...find("css:.desk").querySelectorAll("h2, h2 ~ *")]`],
  ["station/change", `/cook/thermometers?at=30&oven=225&alert=125&probes=2&station=on`, TALL(844), `await press("Oven");`, SHEET],
  ["station/lost", `/cook/thermometers?at=30&oven=225&alert=125&station=lost`, TALL(844), `await press("Oven");`, SHEET],
  ["station/wanted", `/cook?at=30&oven=225&cook=0&station=lost`, TALL(1900), "await wait(500);", `[find("css:[data-k^=wanted]")]`],
  ["station/unpair", `/cook/thermometers?idle=1&station=on`, TALL(560), `await press("Oven"); await press("Unpair this base station");`, SHEET],
  ["phones/choose", `/cook/phones?idle=1`, TALL(570)],
  ["phones/did-it-ring", `/cook/phones?idle=1`, TALL(620), `await press("Test the alarm"); await wait(5000);`, `[find("css:.phone")]`],
  ["phones/allow-iphone", `/cook/phones?idle=1`, TALL(900), `await press("Test the alarm"); await press("No"); await wait(4500);`, `[find("css:.phone")]`],
  ["phones/allow-android", `/cook/phones?idle=1`, TALL(1100), `const all = [...find("css:.desk").querySelectorAll(".phone")]; all[1].querySelector("[data-on=alarm]").click(); await wait(300); await press("No"); await wait(4500);`, `[[...find("css:.desk").querySelectorAll(".phone")][1]]`],
  ["phones/gone", `/cook/phones?idle=1&phones=gone`, TALL(800), "", `[[...find("css:.desk").querySelectorAll(".phone")].at(-1)]`],
  ["reach/list", `/cook/reach?at=30&oven=225&alert=125&probes=2`, TALL(1180), "await wait(500);"],
  ["reach/station", `/cook/reach?at=30&oven=225&alert=125&probes=2&station=on`, TALL(1180), "await wait(500);", `${CARDS}.slice(0, 3)`],
  ["settings", `/cook/settings?idle=1&auto=on`, TALL(1120)],
  ["card/light", `/card?at=100&${ROAST}&probes=2&theme=light`, { width: 430, height: 420, scale: 2, dark: false }, "", `[find("css:chefiq-card")]`],
  ["card/dark", `/card?at=100&${ROAST}&probes=2&theme=dark`, { width: 430, height: 420, scale: 2 }, "", `[find("css:chefiq-card")]`],
  ["card/reached-light", `/card?at=127&${ROAST}&probes=2&theme=light`, { width: 430, height: 420, scale: 2, dark: false }, "", `[find("css:chefiq-card")]`],
  ["card/reached-dark", `/card?at=127&${ROAST}&probes=2&theme=dark`, { width: 430, height: 420, scale: 2 }, "", `[find("css:chefiq-card")]`],
];

const wants = process.argv.slice(2), chosen = PICTURES.filter(([name]) => !wants.length || wants.some((w) => name.startsWith(w)));
{
  const slow = setTimeout(() => { console.error("gave up after five minutes"); process.exit(1); }, 300_000), at = await preview(), browser = await chrome();
  try {
    const waiting = [...chosen], failed = [];
    if (!wants.length || wants.includes("icon")) await icon(browser, at.url);
    const work = async () => { for (let one; (one = waiting.shift());) await take(browser, at.url, ...one).catch((error) => failed.push(`${one[0]}: ${error.message}`)); };
    await Promise.all(Array.from({ length: 5 }, work));
    if (failed.length) { console.error(failed.join("\n")); process.exitCode = 1; }
  } finally { clearTimeout(slow); await browser.close(); at.close(); }
}

async function take(browser, url, name, path, size, before = "", what = "") {
  const page = await browser.open(`${url}${path}&still=1&clean=1`, size);
  try {
    if (before) await page.run(before);
    // The focus of the keyboard is a white ring that nobody sees who uses a finger
    const clip = await page.run(`const root = document.querySelector("chefiq-page")?.shadowRoot; root?.activeElement?.blur(); await wait(250);
      ${what ? `const all = ${what}.map((e) => e.getBoundingClientRect()), x = Math.min(...all.map((r) => r.left)), y = Math.min(...all.map((r) => r.top)); return { x, y, width: Math.max(...all.map((r) => r.right)) - x, height: Math.min(innerHeight, Math.max(...all.map((r) => r.bottom))) - y };` : "return null;"}`);
    const file = join(OUT, `${name}.webp`);
    mkdirSync(dirname(file), { recursive: true });
    console.log(`${name}.webp  ${webp(await page.see(clip ?? undefined), file, size === WIDE ? 80 : 84)} KB`);
  } finally { await page.close(); }
}

// The probe on nothing, as Home Assistant shows it beside the name of the integration. In frontend/img its photograph is cut out already. A part of the
// needle is left out, or nobody would see in a list what it is.
async function icon(browser, url) {
  const folder = join(ROOT, "custom_components/chefiq_local/brand"), page = await browser.open(`${url}/card?idle=1&still=1&clean=1`);
  mkdirSync(folder, { recursive: true });
  try {
    for (const [file, size] of [["icon.png", 256], ["icon@2x.png", 512]]) {
      const data = await page.run(`const from = new Image(); from.src = "/files/img/yellow.webp"; await from.decode();
        const to = Object.assign(document.createElement("canvas"), { width: ${size}, height: ${size} }), g = to.getContext("2d");
        const HIGH = 83, TIP = 130, HANDLE = 585, LONG = from.width - (HANDLE - TIP), LEAN = Math.atan2(38, 830), most = LONG * Math.SQRT1_2 + 60 * Math.SQRT1_2;
        g.imageSmoothingQuality = "high"; g.translate(${size} / 2, ${size} / 2); g.scale(${size} * 0.97 / most, ${size} * 0.97 / most); g.rotate(LEAN - Math.PI / 4);
        const gone = HANDLE - TIP, middle = [LONG / 2, 71 - LONG / 2 * 38 / 830];
        g.translate(-middle[0], -middle[1]);
        g.drawImage(from, HANDLE, 0, from.width - HANDLE, HIGH, TIP, gone * 38 / 830, from.width - HANDLE, HIGH); g.drawImage(from, 0, 0, TIP + 1, HIGH, 0, 0, TIP + 1, HIGH);
        return to.toDataURL("image/png").split(",")[1];`);
      writeFileSync(join(folder, file), Buffer.from(data, "base64"));
      console.log(`brand/${file}  ${Math.round(data.length * 0.75 / 1024)} KB`);
    }
  } finally { await page.close(); }
}
