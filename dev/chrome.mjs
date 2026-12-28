// What the scripts that take pictures share: the preview (dev/preview.py) on a port of its own, and a Chrome without a window that looks at it.
// CHROME=/path/to/chrome for another place.
import { execFileSync, spawn } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";

export const ROOT = join(import.meta.dirname, "..");

/** The preview, on a port that is free, or on PORT if it is running there already. */
export async function preview() {
  if (process.env.PORT) return { url: `http://127.0.0.1:${process.env.PORT}`, close() {} };
  const port = await new Promise((done) => { const s = createServer().listen(0, "127.0.0.1", () => { const { port } = s.address(); s.close(() => done(port)); }); });
  const app = spawn("uv", ["run", "--no-project", "--python", "3.14", "--with", "numpy", "--with", "aiohttp", "python", "-B", join(ROOT, "dev/preview.py")],
    { env: { ...process.env, PORT: `${port}` }, stdio: ["ignore", "ignore", "pipe"], detached: true });
  let said = ""; app.stderr.on("data", (text) => { said += text; });
  const url = `http://127.0.0.1:${port}`, close = () => { try { process.kill(-app.pid); } catch { /* it has ended */ } };
  for (let i = 0; i < 300; i++) {
    if (app.exitCode != null) throw new Error(`The preview ended: ${said.slice(-600)}`);
    if (await fetch(`${url}/cook`).then((r) => r.ok, () => false)) return { url, close };
    await sleep(100);
  }
  close(); throw new Error("The preview did not start");
}

// In the page: finds what a person would press, also inside of the page's own shadow
const HELPERS = `(() => {
  const all = function* (root = document) { for (const e of root.querySelectorAll("*")) { yield e; if (e.shadowRoot) yield* all(e.shadowRoot); } };
  const said = (e) => [e.getAttribute("aria-label") ?? "", e.textContent.replace(/\\s+/g, " ").trim()];
  window.wait = (ms) => new Promise((r) => setTimeout(r, ms));
  window.find = (what) => [...all()].filter((e) => e.getClientRects().length).find((e) => (what.startsWith("css:") ? e.matches(what.slice(4)) : e.matches("button, a, label") && said(e).some((t) => t.startsWith(what))));
  window.until = async (what, ms = 20000) => { for (const end = Date.now() + ms; Date.now() < end; await wait(60)) { const e = typeof what === "function" ? what() : find(what); if (e) return e; } throw new Error("never saw " + what); };
  window.press = async (what) => { (await until(what)).click(); await wait(350); };
  window.drawn = async () => { await document.fonts.ready; await until(() => find("css:.head, .look, .empty, .desk, .none"));
    // The first pictures come while the computer is still busy: its own font has to be there, and nothing may be loading any more
    if (find("css:chefiq-page")) await until(() => [...document.fonts].some((f) => /Commissioner/.test(f.family) && f.status === "loaded"));
    for (let n = -1, now; (now = performance.getEntriesByType("resource").length) !== n; n = now) await wait(1300); };
})()`;

export async function chrome() {
  const profile = mkdtempSync(join(tmpdir(), "chefiq-pictures-"));
  const app = spawn(process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run", "--hide-scrollbars", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
  const closed = new Promise((done) => app.on("exit", done));
  const address = await new Promise((found, failed) => {
    let said = ""; app.on("error", failed); closed.then(() => failed(new Error("Chrome ended")));
    app.stderr.on("data", (text) => { const m = (said += text).match(/ws:\/\/\S+/); if (m) found(m[0]); });
  });
  const socket = new WebSocket(address), waiting = new Map(); let id = 0;
  await new Promise((open) => { socket.onopen = open; });
  socket.onmessage = ({ data }) => { const m = JSON.parse(data); waiting.get(m.id)?.(m); waiting.delete(m.id); };
  const send = (sessionId, method, params = {}) => new Promise((done, failed) => {
    waiting.set(++id, (m) => (m.error ? failed(new Error(`${method}: ${m.error.message}`)) : done(m.result)));
    socket.send(JSON.stringify({ id, method, params, sessionId }));
  });
  return {
    /** A window with storage of its own. still: nothing in it moves by itself. */
    async open(url, { width = 390, height = 844, scale = 2, dark = true, still = true } = {}) {
      const { browserContextId } = await send(undefined, "Target.createBrowserContext");
      const { targetId } = await send(undefined, "Target.createTarget", { url: "about:blank", browserContextId, newWindow: true });
      const { sessionId } = await send(undefined, "Target.attachToTarget", { targetId, flatten: true });
      const tell = (method, params) => send(sessionId, method, params);
      await tell("Page.enable");
      await tell("Emulation.setFocusEmulationEnabled", { enabled: true });   // or only the window in front would draw
      await tell("Page.addScriptToEvaluateOnNewDocument", { source: HELPERS });
      await tell("Emulation.setTimezoneOverride", { timezoneId: "America/Denver" });
      await tell("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: still ? "reduce" : "no-preference" }, { name: "prefers-color-scheme", value: dark ? "dark" : "light" }] });
      await tell("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: scale, mobile: false });
      const run = async (code) => {
        const { result, exceptionDetails } = await tell("Runtime.evaluate", { awaitPromise: true, returnByValue: true, userGesture: true, expression: `(async () => { ${code} })()` });
        if (exceptionDetails) throw new Error(`${url}: ${exceptionDetails.exception?.description ?? exceptionDetails.text}`);
        return result.value;
      };
      /** A picture as PNG: of the window, or of clip {x, y, width, height}. */
      const see = async (clip) => Buffer.from((await tell("Page.captureScreenshot", { format: "png", ...(clip && { clip: { scale: 1, ...clip }, captureBeyondViewport: true }) })).data, "base64");
      await tell("Page.navigate", { url });
      for (let i = 0; i < 100 && !(await run("return location.href !== 'about:blank' && !!window.drawn").catch(() => false)); i++) await sleep(50);
      await run("await drawn();");
      return { tell, run, see, close: () => send(undefined, "Target.disposeBrowserContext", { browserContextId }) };
    },
    close: async () => { app.kill(); await closed; rmSync(profile, { recursive: true, force: true, maxRetries: 5 }); },
  };
}

/** Writes a picture as WebP. The answer: its size in KB. */
export function webp(png, file, quality = 84) {
  const folder = mkdtempSync(join(tmpdir(), "chefiq-webp-")), from = join(folder, "a.png");
  try {
    writeFileSync(from, png);
    execFileSync("cwebp", ["-quiet", "-m", "6", "-q", `${quality}`, "-sharp_yuv", from, "-o", file]);
    return Math.round(readFileSync(file).length / 1024);
  } finally { rmSync(folder, { recursive: true, force: true }); }
}
