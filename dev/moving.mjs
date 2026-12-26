// Records the two moving pictures from the preview (dev/preview.py), each with a still one for people who switched motion off:
//
//     node dev/moving.mjs            both
//     node dev/moving.mjs cook       docs/images/cook-moving.webp: a roast heats up, reaches its target, comes out and rises while it rests
//     node dev/moving.mjs pair       docs/images/pair-moving.webp: a base station is paired
//
// Needs Node 24, uv, Google Chrome (CHROME=/path/to/chrome for another place), cwebp and img2webp (brew install webp, apt install webp).
// The clock of the preview goes on by a minute or so for each picture. So the recording is smooth on a slow computer too.
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { ROOT, chrome, preview, webp } from "./chrome.mjs";

const OUT = join(ROOT, "docs/images"), QUALITY = 45;
const slow = setTimeout(() => { console.error("gave up after five minutes"); process.exit(1); }, 300_000);
const at = await preview(), browser = await chrome(), folder = mkdtempSync(join(tmpdir(), "chefiq-moving-"));

try {
  if (process.argv[2] !== "pair") await cook();
  if (process.argv[2] !== "cook") await pair();
} finally { clearTimeout(slow); await browser.close(); at.close(); rmSync(folder, { recursive: true, force: true }); }

async function cook() {
  const page = await browser.open(`${at.url}/cook?at=22&oven=225&alert=125&still=1&clean=1`, { width: 1180, height: 760, scale: 1 });
  // How long ago a reading came is noise here, because an hour passes in seconds, and so is the bar with Undo
  await page.run(`const style = document.createElement("style"); style.textContent = ".age, .bar { visibility: hidden; }"; find("css:.age").getRootNode().append(style);`);
  const film = [], shot = async (ms) => film.push([await page.see(), ms]);
  const on = (seconds) => page.run(`await hass.callWS({ type: "chefiq_local/on", seconds: ${seconds} }); await wait(90);`);
  const says = (words) => page.run(`return !!find("css:.head")?.textContent.includes(${JSON.stringify(words)});`);
  await shot(900);
  for (let i = 0; i < 140 && !(await says("Take it out")); i++) { await on(100); await shot(110); }
  film.at(-1)[1] = 2200;
  await page.run(`await press("It is out"); await wait(300);`);
  await shot(900);
  for (let i = 0; i < 30; i++) { await on(100); await shot(110); }
  film.at(-1)[1] = 3500;
  await page.close();
  save("cook-moving", film, film[Math.round(film.length * 0.62)][0]);
}

async function pair() {
  const page = await browser.open(`${at.url}/cook/station?idle=1&press=4&still=1&clean=1`, { width: 390, height: 470, scale: 1.5 });
  const film = []; let was = Date.now();
  const shot = async () => { const png = await page.see(), now = Date.now(); if (film.length) film.at(-1)[1] = now - was; was = now; film.push([png, 1500]); };
  await shot(); film[0][1] = 1500;
  await page.tell("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "no-preference" }, { name: "prefers-color-scheme", value: "dark" }] });
  await page.run(`await press("Pair iQ Sense 100");`);
  const first = film.length; was = Date.now();
  for (const end = Date.now() + 20000; Date.now() < end;) { await page.run("await wait(60);"); await shot(); if (await page.run(`return !!find("Done");`)) break; }
  film[0][1] = 1500; film.at(-1)[1] = 3000;
  await page.close();
  save("pair-moving", film, film[first + 6][0]);
}

function save(name, film, still) {
  const words = film.flatMap(([png, ms], i) => { const file = join(folder, `${name}-${String(i).padStart(3, "0")}.png`); writeFileSync(file, png); return ["-lossy", "-q", `${QUALITY}`, "-m", "4", "-d", `${Math.round(ms)}`, file]; });
  execFileSync("img2webp", ["-min_size", "-loop", "0", ...words, "-o", join(OUT, `${name}.webp`)], { stdio: "ignore" });
  if (process.env.KEEP) film.forEach(([png], i) => { if (i % 12 === 0 || i === film.length - 1) writeFileSync(join(process.env.KEEP, `${name}-${String(i).padStart(3, "0")}.png`), png); });
  console.log(`${name}.webp  ${film.length} pictures, ${Math.round(film.reduce((sum, [, ms]) => sum + ms, 0) / 1000)} s, ${Math.round(statSync(join(OUT, `${name}.webp`)).size / 1024)} KB`);
  console.log(`${name.replace("-moving", "-still")}.webp  ${webp(still, join(OUT, `${name.replace("-moving", "-still")}.webp`))} KB`);
}
