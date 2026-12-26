// The card for dashboards, <chefiq-card>. Home Assistant loads this file on every one of its pages, so it only has what the list of cards needs. What
// draws (glance.js) and the words come when a card is really shown.
//
//   type: custom:chefiq-card
//   probes: [1, 2]      the numbers of the thermometers. Without it: every one that is in use
//   title: Kitchen      not needed
const ABOUT = { en: "What is cooking, how warm it is and when it is ready.", de: "Was gerade gart, wie warm es ist und wann es fertig ist." };   // read by the list of cards at once, before any other file is there
const home = () => document.querySelector("home-assistant")?.hass;

// All cards share one subscription for each connection to Home Assistant, and it ends a moment after the last one is gone
const stores = new WeakMap();
function storeOf(connection) {
  let s = stores.get(connection); if (s) return s;
  const told = () => s.cards.forEach((card) => card.draw());
  const hear = (m) => {
    if (m.type === "away") s.off = true;
    else if (m.type === "menu") s.menu = m;
    else if (m.type === "trail") { const first = m.rows[0]?.slice(2, 6).filter((v) => v != null) ?? []; s.starts[m.probe] = first.length ? Math.min(...first) : null; return; }   // where the food began, for the line to its target
    else if (m.type === "now") { s.now = { ...m, heard: Date.now() / 1000 }; s.off = s.lost = false; }
    else return;
    told();
  };
  const begin = () => { const mine = s.stop = connection.subscribeMessage((m) => s.stop === mine && hear(m), { type: "chefiq_local/subscribe" }, { resubscribe: false }).then((stop) => () => stop().catch(() => {}), () => { if (s.stop === mine) { s.stop = null; if (s.cards.size) setTimeout(() => s.cards.size && !s.stop && begin(), 8000); } }); };
  stores.set(connection, s = {
    cards: new Set(), starts: {}, menu: null, now: null, off: false, lost: false, stop: null,
    add(card) { clearTimeout(s.ending); s.cards.add(card); if (!s.stop) begin(); },
    drop(card) { s.cards.delete(card); if (!s.cards.size) s.ending = setTimeout(() => { s.stop?.then((stop) => stop?.()); s.stop = null; s.now = null; }, 5000); },
  });
  connection.addEventListener("ready", () => { s.stop = null; if (s.cards.size) begin(); });
  connection.addEventListener("disconnected", () => { s.lost = true; told(); });
  return s;
}

class ChefiqCard extends HTMLElement {
  setConfig(config) {
    if (config.probes != null && ![config.probes].flat().every((n) => Number.isInteger(Number(n)))) throw new Error("probes: the numbers of the thermometers, like [1, 2]");
    this.config = { ...config, probes: [config.probes ?? []].flat().map(Number) }; this.draw();
  }
  set hass(hass) { const other = hass.locale !== this.home?.locale; this.home = hass; if (this.isConnected) this.follow(); if (other) this.draw(); }   // it comes with every state that changes anywhere
  connectedCallback() { if (this.home) this.follow(); this.draw(); }
  disconnectedCallback() { this.store?.drop(this); this.store = null; }
  follow() { const store = storeOf(this.home.connection); if (store === this.store) return; this.store?.drop(this); this.store = store; store.add(this); }
  async draw() {
    if (!this.config || !this.store) return;
    const { glance } = await import("./glance.js"); if (this.store) await glance(this);
  }
  getCardSize() { return 1 + Math.max(1, this.config?.probes.length || Object.keys(this.store?.now?.cooks ?? {}).length); }
  getGridOptions() { return { columns: 12, min_columns: 6, rows: "auto" }; }
  static getStubConfig() { return {}; }
  // The editor. It can be opened before any card is there, so it asks for the thermometers itself
  static async getConfigForm() {
    const hass = home(), { form } = await import("./glance.js"), store = hass && storeOf(hass.connection), guest = { draw() {} };
    if (store) { store.add(guest); for (let i = 0; i < 30 && !(store.now && store.menu); i++) await new Promise((go) => setTimeout(go, 100)); store.drop(guest); }
    return form(hass, store);
  }
}
if (!customElements.get("chefiq-card")) {
  customElements.define("chefiq-card", ChefiqCard);
  (window.customCards ??= []).push({ type: "chefiq-card", name: "Chef iQ (local)", preview: true, documentationURL: "https://github.com/tylerfeldstein/chefiq-local/blob/main/docs/card.md", get description() { return ABOUT[(home()?.locale?.language ?? "en").split("-")[0]] ?? ABOUT.en; } });
}
