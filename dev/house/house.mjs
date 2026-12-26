// The test house: Home Assistant in Docker with this integration, the simulator of tests/simulator instead of a Bluetooth receiver, and two
// phones whose messages arrive in a container beside it (phones.py). It cannot find anything in the network that it runs in: it has a network of its own,
// only the integrations that are listed below, and a DNS server that knows no names. HOUSE is its folder, HA_IMAGE another Home Assistant.
import { execFile } from "node:child_process";
import { randomBytes } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { Hass, form, until } from "./hass.mjs";

export const ROOT = fileURLToPath(new URL("../..", import.meta.url));
export const IMAGE = process.env.HA_IMAGE || "ghcr.io/home-assistant/home-assistant:2026.12.3";
const PORT = Number(process.env.HOUSE_PORT || 8129);   // a second house beside the first needs another one
export const NAME = PORT === 8129 ? "chefiq-house" : `chefiq-house-${PORT}`;
export const FOLDER = process.env.HOUSE || join(tmpdir(), NAME);
export const URL_ = `http://127.0.0.1:${PORT}`;
const NOTES = join(FOLDER, "house.json");
// Each house has a folder with a new name. Docker on a Mac sometimes shows an empty one that cannot be written if a folder was removed and made again
let CONFIG, SAID;
const settle = (place) => { CONFIG = join(FOLDER, place, "config"); SAID = join(FOLDER, place, "said"); };
const run = promisify(execFile);

export const ONE = "AA:BB:CC:00:00:01", TWO = "AA:BB:CC:00:00:02", KEY1 = "aabbcc000001", KEY2 = "aabbcc000002";
export const LYING = { receivers: ["Kitchen", "Hallway"], station: true, thermometers: [{ name: "Probe 1", address: ONE }, { name: "Probe 2", address: TWO }] };

export const docker = async (...args) => (await run("docker", args, { maxBuffer: 1 << 26 })).stdout.trim();
const quietly = (...args) => docker(...args).catch(() => "");

function configuration(simulator, extra) {
  return `frontend:
config:
history:
logbook:
recorder:
  commit_interval: 1
automation: !include automations.yaml
script:
mobile_app:
my:
person:
bluetooth:
logger:
  default: warning
  logs:
    custom_components.chefiq_local: debug
${simulator ? `chefiq_simulator: ${JSON.stringify(simulator)}\n` : ""}${extra}`;
}

export class House {
  // simulator: the settings of chefiq_simulator, null for a house without it
  static async up({ simulator = LYING, german = false, celsius = false, installed = true, extra = "" } = {}) {
    await House.down();
    const place = `house-${Date.now()}`;
    settle(place);
    for (const folder of [join(CONFIG, "custom_components"), SAID]) mkdirSync(folder, { recursive: true, mode: 0o700 });
    writeFileSync(join(CONFIG, "automations.yaml"), "[]\n");
    mkdirSync(join(CONFIG, ".storage"));   // of the welcome only the first user is left to do. The other steps would set up integrations that need the internet
    writeFileSync(join(CONFIG, ".storage/onboarding"), JSON.stringify({ version: 4, minor_version: 1, key: "onboarding", data: { done: ["core_config", "analytics", "integration"] } }));
    const house = new House();
    house.place = place;
    if (installed) house.install();
    house.configure(simulator, extra);
    await docker("network", "create", "--label", NAME, NAME);
    await docker("run", "-d", "--name", `${NAME}-phones`, "--network", NAME, "--network-alias", "phones", "--memory", "100m", "-v", `${ROOT}/dev/house/phones.py:/phones.py:ro`, "-v", `${SAID}:/said`,
      "--entrypoint", "python3", IMAGE, "/phones.py");
    const dns = await docker("inspect", "-f", `{{(index .NetworkSettings.Networks "${NAME}").IPAddress}}`, `${NAME}-phones`);
    await docker("run", "-d", "--name", NAME, "--network", NAME, "--dns", dns, "--memory", "1500m", "-p", `127.0.0.1:${PORT}:8123`, "-v", `${CONFIG}:/config`, IMAGE);
    await house.move(german, celsius);
    return house;
  }

  static async down() {
    await quietly("rm", "-f", "-v", NAME, `${NAME}-phones`);
    await quietly("network", "rm", NAME);
    const places = existsSync(FOLDER) ? readdirSync(FOLDER).filter((name) => /^house-\d{13}$/.test(name)).map((name) => join(FOLDER, name)) : [];
    for (const folder of [...places, NOTES]) rmSync(folder, { recursive: true, force: true, maxRetries: 5 });
  }

  // The one that is running already
  static async there() {
    const house = new House();
    house.notes = JSON.parse(readFileSync(NOTES));
    settle(house.notes.place);
    await house.connect();
    return house;
  }

  get config() { return CONFIG; }

  // The files of the integration as they are now. Home Assistant reads them when it starts
  install() {
    for (const from of ["custom_components/chefiq_local", "tests/simulator/custom_components/chefiq_simulator"]) {
      const to = join(CONFIG, "custom_components", from.split("/").at(-1));
      rmSync(to, { recursive: true, force: true });
      cpSync(join(ROOT, from), to, { recursive: true, filter: (file) => !file.includes("__pycache__") });
    }
  }

  configure(simulator, extra = "") { writeFileSync(join(CONFIG, "configuration.yaml"), configuration(simulator, extra)); }

  // The first user, a second person without the rights of an administrator, and the two phones
  async move(german, celsius) {
    const language = german ? "de" : "en", client_id = `${URL_}/`, passwords = { cook: randomBytes(12).toString("hex"), guest: randomBytes(12).toString("hex") };
    const { auth_code } = await until(async () => {
      const reply = await fetch(`${URL_}/api/onboarding/users`, { method: "POST", body: JSON.stringify({ name: "Cook", username: "cook", password: passwords.cook, language, client_id }) });
      if (!reply.ok) throw new Error(`the first user: ${reply.status}`);
      return reply.json();
    }, 90, "Home Assistant to start");
    this.notes = { url: URL_, folder: FOLDER, place: this.place, passwords, users: { cook: { client_id, refresh_token: (await form(URL_, { grant_type: "authorization_code", code: auth_code, client_id })).refresh_token } }, phones: {} };
    const cook = await new Hass(URL_, this.notes.users.cook).open();
    await cook.do("config/core/update", { location_name: "Test house", unit_system: celsius ? "metric" : "us_customary", language, country: german ? "DE" : "US", currency: german ? "EUR" : "USD",
      time_zone: german ? "Europe/Berlin" : "America/New_York", latitude: 0, longitude: 0, elevation: 0 });
    const { user } = await cook.do("config/auth/create", { name: "Guest", group_ids: ["system-users"], local_only: false });
    await cook.do("config/auth_provider/homeassistant/create", { user_id: user.id, username: "guest", password: passwords.guest });
    await cook.do("person/create", { name: "Guest", user_id: user.id, device_trackers: [] });
    this.notes.users.guest = { client_id, refresh_token: await login("guest", passwords.guest, client_id) };
    const all = await this.save();
    for (const one of [all.cook, all.guest]) await one.do("frontend/set_user_data", { key: "language", value: { language, number_format: "language", time_format: "language", date_format: "language", time_zone: "local", first_weekday: "language" } });
    await this.phone("iPhone", "iOS", all.cook);
    await this.phone("Pixel", "Android", all.guest);
    cook.close();
  }

  async save() {
    writeFileSync(NOTES, JSON.stringify(this.notes, null, 1), { mode: 0o600 });
    await this.connect();
    return this;
  }

  async connect() {
    for (const who of ["cook", "guest"]) this[who] = await until(() => new Hass(URL_, this.notes.users[who]).open(), 90, "Home Assistant to answer");
    await until(async () => (await this.cook.rest("GET", "/api/config")).state === "RUNNING", 60, "Home Assistant to run");
  }

  // A phone that signs in with the app
  async phone(name, system, hass) {
    const { webhook_id } = await hass.rest("POST", "/api/mobile_app/registrations", { device_id: `test-${name}`, app_id: `test.${system.toLowerCase()}`, app_name: "Home Assistant", app_version: "2026.12.0",
      device_name: name, manufacturer: system === "iOS" ? "Apple" : "Google", model: name, os_name: system, os_version: "26", supports_encryption: false,
      app_data: { push_token: `token-${name}`, push_url: `http://phones/${name}` } });
    this.notes.phones[name] = webhook_id;
    writeFileSync(NOTES, JSON.stringify(this.notes, null, 1), { mode: 0o600 });
  }

  // What the app says when somebody presses a key on a message
  press(name, action) {
    return this.cook.rest("POST", `/api/webhook/${this.notes.phones[name]}`, { type: "fire_event", data: { event_type: "mobile_app_notification_action", event_data: { action } } });
  }

  // kill: like a power cut
  async stop(kill = false) { await docker(...(kill ? ["kill"] : ["stop", "-t", "60"]), NAME); }
  async start() { await docker("start", NAME); await this.connect(); }
  async restart() { await this.stop(); await this.start(); }

  // What arrived at the phones, without the address that it was sent to
  messages(phone) { return lines("messages.jsonl").filter((m) => !phone || m.phone === phone); }
  names() { return [...new Set(lines("names.jsonl").map((n) => n.name))]; }
  // answer: a number that the push service answers with, "never", or nothing for the usual one
  push(phone, answer) { const file = join(SAID, `answer-${phone}`); if (answer) writeFileSync(file, String(answer)); else rmSync(file, { force: true }); }

  // The log of Home Assistant since the container was made
  async log() { const { stdout, stderr } = await run("docker", ["logs", NAME], { maxBuffer: 1 << 26 }); return (stdout + stderr).replace(/\x1b\[\d*m/g, "").split("\n"); }
  storage(name) { const file = join(CONFIG, ".storage", name); return existsSync(file) ? JSON.parse(readFileSync(file)) : null; }

  // Both thermometers and both phones, over the same steps that Settings takes
  async take(numbers = 2) {
    for (let n = 0; n < numbers; n++) {
      const flow = await until(async () => (await this.cook.do("config_entries/flow/progress")).find((f) => f.handler === "chefiq_local" && f.context.title_placeholders?.name === `Probe ${n + 1}`), 30, "a thermometer to be found");
      await this.cook.rest("GET", `/api/config/config_entries/flow/${flow.flow_id}`);
      await this.cook.rest("POST", `/api/config/config_entries/flow/${flow.flow_id}`, {});
      await until(async () => (await this.cook.ask("chefiq_local/phones")).success, 20, "Cook to run");
    }
  }

  async choose() {
    const { phones } = await this.cook.do("chefiq_local/phones");
    await this.cook.do("chefiq_local/phones/choose", { keys: phones.map((p) => p.key) });
    return Object.fromEntries(phones.map((p) => [p.name, p.key]));
  }

  // Writes cooks into its storage (tests/simulator/seed.py) and lets the simulated food go on where they stop
  async cooking() {
    await this.stop();
    const { stdout } = await run("docker", ["run", "--rm", "--network", "none", "-v", `${ROOT}:/repository:ro`, "-v", `${CONFIG}:/config`, "--entrypoint", "python3", IMAGE, "/repository/tests/simulator/seed.py", "/config", "--json"]);
    this.configure({ ...LYING, thermometers: JSON.parse(stdout) });
    await this.start();
  }
}

async function login(username, password, client_id) {
  const json = (path, body) => fetch(URL_ + path, { method: "POST", body: JSON.stringify(body) }).then((r) => r.json());
  const { flow_id } = await json("/auth/login_flow", { client_id, handler: ["homeassistant", null], redirect_uri: client_id });
  const { result } = await json(`/auth/login_flow/${flow_id}`, { client_id, username, password });
  return (await form(URL_, { grant_type: "authorization_code", code: result, client_id })).refresh_token;
}

function lines(file) {
  const path = join(SAID, file);
  return existsSync(path) ? readFileSync(path, "utf8").split("\n").filter(Boolean).map((line) => JSON.parse(line)) : [];
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [what, ...how] = process.argv.slice(2), wants = (word) => how.includes(`--${word}`), began = Date.now();
  if (what === "down") await House.down();
  else if (what === "up") {
    const house = await House.up({ german: wants("german"), celsius: wants("celsius") });
    if (wants("taken") || wants("cooking")) { await house.take(); await house.choose(); }
    if (wants("cooking")) await house.cooking();
    console.log(`${URL_} runs after ${Math.round((Date.now() - began) / 1000)} s. The user is "cook", the password is in ${NOTES}`);
  } else { console.error("up or down?"); process.exitCode = 1; }
  process.exit();
}
