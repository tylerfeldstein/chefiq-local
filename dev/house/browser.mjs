// A Chrome without a window and with a profile of its own, for tests and pictures of the house. CHROME=/path/to/chrome for another place.
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { until, wait } from "./hass.mjs";

// In the page. Home Assistant is made of elements inside of elements, so a search goes through all of their shadows
const INSIDE = `(() => {
  const all = function* (root = document) { for (const e of root.querySelectorAll("*")) { yield e; if (e.shadowRoot) yield* all(e.shadowRoot); } };
  const shown = (e) => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.opacity !== "0"; };
  const own = (e) => [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join(" ").replace(/\\s+/g, " ").trim();
  const said = (e) => [own(e), e.getAttribute("aria-label") || "", e.getAttribute("placeholder") || "", (e.localName.startsWith("ha-") && typeof e.label === "string" && e.label) || ""];
  const there = (x) => { const r = x.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2, w: r.width, h: r.height }; };
  // the topmost dialog is the last in the document, so the last match counts
  window.houseFind = (what, nth = -1) => {
    let found = [...all()].filter((e) => shown(e) && (what.selector ? e.matches(what.selector) : said(e).some((t) => t && (what.part ? t.includes(what.text) : t === what.text))));
    if (what.near && found.length) {   // the one that is closest to that text, like the key on a card with this title
      const place = window.houseFind({ text: what.near }, what.which ?? -1); if (!place) return null;
      const far = (e) => { const p = there(e); return Math.hypot(p.x - place.x, p.y - place.y); };
      found = [found.reduce((a, b) => (far(a) <= far(b) ? a : b))];
    }
    const one = found.at(nth); if (!one) return null;
    one.scrollIntoView({ block: "center", behavior: "instant" });
    return there(one);
  };
  const words = (node) => {
    if (node.nodeType === 3) return node.textContent;
    if (node.nodeType !== 1 || /^(style|script|svg|ha-svg-icon|template)$/i.test(node.localName) || getComputedStyle(node).display === "none" || getComputedStyle(node).visibility === "hidden") return "";
    if (node.localName === "slot") { const given = node.assignedNodes(); return (given.length ? given : [...node.childNodes]).map(words).join(""); }
    const inside = [...(node.shadowRoot || node).childNodes].map(words).join(""), label = node.localName === "input" ? " " + node.value + " " : "";
    return /^(inline|contents)$/.test(getComputedStyle(node).display) ? label + inside : "\\n" + label + inside + "\\n";
  };
  window.houseText = () => words(document.body).replace(/[ \\t]+/g, " ").replace(/\\s*\\n\\s*/g, "\\n").trim();
})()`;

export async function chrome() {
  const profile = mkdtempSync(join(tmpdir(), "chefiq-chrome-"));
  const app = spawn(process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run", "--hide-scrollbars", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
  const closed = new Promise((done) => app.on("exit", done));
  const address = await new Promise((found, failed) => {
    let said = ""; app.on("error", failed); closed.then(() => failed(new Error("Chrome ended")));
    app.stderr.on("data", (text) => { const m = (said += text).match(/ws:\/\/\S+/); if (m) found(m[0]); });
  });
  const socket = new WebSocket(address), waiting = new Map(), hearing = new Map(); let id = 0;
  await new Promise((open) => { socket.onopen = open; });
  socket.onmessage = ({ data }) => { const m = JSON.parse(data); if (m.id) { waiting.get(m.id)?.(m); waiting.delete(m.id); } else hearing.get(m.sessionId)?.(m.method, m.params); };
  const send = (sessionId, method, params = {}) => new Promise((done, failed) => {
    waiting.set(++id, (m) => (m.error ? failed(new Error(`${method}: ${m.error.message}`)) : done(m.result)));
    socket.send(JSON.stringify({ id, method, params, sessionId }));
  });
  return {
    // A window in which this user (a Hass) is signed in. Each has its own storage. show: width, height, scale, mobile, dark
    async open(hass, path = "/", { width = 1280, height = 900, scale = 1, mobile = false, dark = false } = {}) {
      const { browserContextId } = await send(undefined, "Target.createBrowserContext");
      const { targetId } = await send(undefined, "Target.createTarget", { url: "about:blank", browserContextId });
      const { sessionId } = await send(undefined, "Target.attachToTarget", { targetId, flatten: true });
      const page = new Window((method, params) => send(sessionId, method, params), hass);
      hearing.set(sessionId, (method, params) => page.hear(method, params));
      page.close = () => send(undefined, "Target.disposeBrowserContext", { browserContextId });
      await Promise.all(["Page.enable", "Runtime.enable", "Log.enable", "Network.enable"].map((m) => page.send(m)));
      await page.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: scale, mobile });
      if (mobile) await page.send("Emulation.setTouchEmulationEnabled", { enabled: true });
      await page.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: dark ? "dark" : "light" }] });
      const tokens = { ...hass.tokens, clientId: hass.tokens.client_id, hassUrl: hass.url, token_type: "Bearer", access_token: await hass.token(), expires: hass.until, expires_in: 1800 };
      await page.send("Page.addScriptToEvaluateOnNewDocument", { source: `if (!localStorage.hassTokens) localStorage.hassTokens = ${JSON.stringify(JSON.stringify(tokens))};${INSIDE}` });
      await page.go(path);
      return page;
    },
    close: async () => { app.kill(); await closed; rmSync(profile, { recursive: true, force: true, maxRetries: 5 }); },
  };
}

class Window {
  errors = [];     // what the browser complained about
  outside = [];    // addresses that are not in the house

  constructor(send, hass) { this.send = send; this.url = hass.url; }

  hear(method, params) {
    if (method === "Runtime.exceptionThrown") this.errors.push(params.exceptionDetails.exception?.description || params.exceptionDetails.text);
    if (method === "Runtime.consoleAPICalled" && params.type === "error") this.errors.push(params.args.map((a) => a.value ?? a.description).join(" "));
    if (method === "Log.entryAdded" && params.entry.level === "error") this.errors.push(`${params.entry.text} ${params.entry.url || ""}`);
    if (method === "Network.requestWillBeSent" && /^(http|ws)/.test(params.request.url) && new URL(params.request.url).host !== new URL(this.url).host) this.outside.push(params.request.url);
  }

  async go(path) { await this.send("Page.navigate", { url: this.url + path }); }

  async run(code) {
    const { result, exceptionDetails } = await this.send("Runtime.evaluate", { expression: code, awaitPromise: true, returnByValue: true, userGesture: true });
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description || exceptionDetails.text);
    return result.value;
  }

  // what: a text as a person reads it, or {selector}, or {text, part: true}, each with near: another text (which: the first or the last of these). nth counts from 0, or from the end
  find(what, nth) { return this.run(`window.houseFind?.(${JSON.stringify(typeof what === "string" ? { text: what } : what)}, ${nth ?? -1})`); }

  // Waits until it is there and no longer moves, and presses it like a finger
  async press(what, { nth, seconds = 15 } = {}) {
    let before;
    const at = await until(async () => {
      const now = await this.find(what, nth), still = now && before && now.x === before.x && now.y === before.y;
      before = now;
      return still && now;
    }, seconds, `${JSON.stringify(what)} in the page`);
    for (const type of ["mouseMoved", "mousePressed", "mouseReleased"]) await this.send("Input.dispatchMouseEvent", { type, x: at.x, y: at.y, button: "left", clickCount: 1 });
  }

  async type(text, clear = true) {
    if (clear) await this.send("Input.dispatchKeyEvent", { type: "keyDown", key: "a", commands: ["selectAll"] });
    await this.send("Input.insertText", { text });
  }

  text() { return this.run("window.houseText?.() || ''"); }

  see(text, seconds = 15) {
    let last = "";
    return until(async () => (last = await this.text()).includes(text) && last, seconds, `"${text}" in the page`).catch((err) => { throw new Error(`${err.message}. It says:\n${last.slice(-1500)}`); });
  }

  async picture(file) {
    await wait(0.4);
    const { data } = await this.send("Page.captureScreenshot", { format: "png" });
    writeFileSync(file, Buffer.from(data, "base64"));
  }
}
