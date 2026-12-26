// What a browser says to Home Assistant, without a browser: its websocket and its REST interface, as one user.
export class Hass {
  constructor(url, tokens) { this.url = url; this.tokens = tokens; }   // tokens: {refresh_token, client_id}

  async token() {
    if (!this.access || this.until < Date.now() + 60e3) {
      const said = await form(this.url, { grant_type: "refresh_token", ...this.tokens });
      this.access = said.access_token; this.until = Date.now() + said.expires_in * 1000;
    }
    return this.access;
  }

  async open() {
    await this.token();
    this.waiting = new Map(); this.id = 0;
    const socket = this.socket = new WebSocket(this.url.replace("http", "ws") + "/api/websocket");
    await new Promise((done, failed) => {
      socket.onclose = socket.onerror = () => failed(new Error("Home Assistant did not answer"));
      socket.onmessage = ({ data }) => {
        for (const said of [JSON.parse(data)].flat()) {
          if (said.type === "auth_required") socket.send(JSON.stringify({ type: "auth", access_token: this.access }));
          else if (said.type === "auth_ok") done();
          else if (said.type === "auth_invalid") failed(new Error("The token was refused"));
          else this.waiting.get(said.id)?.(said);
        }
      };
    });
    socket.onerror = null;
    socket.onclose = () => { for (const hear of this.waiting.values()) hear({ type: "result", success: false, error: { code: "closed", message: "The connection was closed" } }); };
    return this;
  }

  close() { this.socket.close(); }

  // {success, result, error} as Home Assistant says it. hear gets the events that follow
  ask(type, fields = {}, hear) {
    const id = ++this.id;
    return new Promise((done) => {
      this.waiting.set(id, (said) => {
        if (said.type === "event") return hear?.(said.event);
        if (!hear) this.waiting.delete(id);
        done({ ...said, id });
      });
      this.socket.send(JSON.stringify({ id, type, ...fields }));
    });
  }

  async do(type, fields, hear) {
    const said = await this.ask(type, fields, hear);
    if (!said.success) throw new Error(`${type}: ${said.error.code}: ${said.error.message}`);
    return said.result;
  }

  // The code of the refusal, null if it was not refused
  async refusal(type, fields) { return (await this.ask(type, fields)).error?.code ?? null; }

  action(name, data = {}, answer = false) {
    const [domain, service] = name.split(".");
    return this.do("call_service", { domain, service, service_data: data, return_response: answer }).then((r) => r.response);
  }

  async rest(method, path, body) {
    const reply = await fetch(this.url + path, { method, body: body && JSON.stringify(body), headers: { Authorization: `Bearer ${await this.token()}`, "Content-Type": "application/json" } });
    const text = await reply.text(); let said = text;
    try { said = JSON.parse(text); } catch { /* it is only text */ }
    if (!reply.ok) throw Object.assign(new Error(`${method} ${path}: ${reply.status} ${text.slice(0, 300)}`), { status: reply.status });
    return said;
  }
}

export async function form(url, fields) {
  const reply = await fetch(`${url}/auth/token`, { method: "POST", body: new URLSearchParams(fields) });
  if (!reply.ok) throw new Error(`No token: ${reply.status} ${await reply.text()}`);
  return reply.json();
}

export const wait = (seconds) => new Promise((done) => setTimeout(done, seconds * 1000));

// The first thing that true() finds. An error in it counts as "not yet"
export async function until(true_, seconds, what) {
  const end = Date.now() + seconds * 1000; let last;
  for (;;) {
    try { const found = await true_(); if (found) return found; last = undefined; } catch (err) { last = err; }
    if (Date.now() > end) throw new Error(`gave up waiting for ${what}${last ? `: ${last.message}` : ""}`);
    await wait(0.2);
  }
}
