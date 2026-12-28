// The photograph of the food, cut open where the probe sits. Blender took it once (render/): the light on the cut, what shines on it, where the
// fat is and how deep every spot lies. Here each pixel of the cut gets its colour from the temperature at its depth, which the four sensors give.
// One WebGL context draws all pictures of the page; they are copied into plain canvases, because Safari allows only a few contexts.
import { FOODS, NEEDLE, EXPOSURE, DRIFT } from "./img/foods.js";

const W = 1200, H = 640, FINE = 1600, EASE = 1200, NODES = 33, KEEP = 4;
const PANELS = ["cooked", "raw", "lightRaw", "lightCooked", "glossRaw", "glossCooked", "fat", "face", "extra", "shadow", "depth", "drift", "done", "solid", "brown", "set"], P = PANELS.length;
export const ASPECT = W / H;
export { NEEDLE };
// Whether the line can be seen that shows how far the heat had come: not in what was cooked through to the middle by then
export const lined = (look, tips) => { const f = FOODS[look], known = tips?.filter((t) => t != null) ?? []; return !!f?.line && known.length > 0 && Math.min(...known) < f.line; };

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const still = matchMedia("(prefers-reduced-motion: reduce)");
const file = (name) => new URL(`./img/${name}.webp`, import.meta.url).href;
// Two probes were photographed. Another color is laid over the yellow one, whose shadows and highlights it takes; anything nearly black is the black one
const needle = (color) => (Math.max(...[1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16))) < 70 ? "black" : "yellow");
// Nobody said what is cooking. Then no food is made up: the picture is the probe alone, in the glow of what its sensors feel
const EMBER = [[35, "#3c4c5e"], [70, "#6a4a44"], [100, "#a03a24"], [140, "#d2491f"], [180, "#ee7427"], [212, "#f79a3c"]];
const ALONE = { ...FOODS.roast, alone: true, still: 120, top: 0, lean: EMBER, swatch: EMBER.map(([t, hex]) => [t, ...[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))]) };
const foodOf = (look) => FOODS[look] ?? ALONE;

// ---- colours ----
const linear = (hex) => [1, 3, 5].map((i) => { const c = parseInt(hex.slice(i, i + 2), 16) / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
// The cut of a food at this temperature as a colour for the page, measured in the picture where the light falls on it
export function albedo(look, t) {
  const { swatch } = foodOf(look), i = swatch.findIndex(([at]) => at > t), n = clamp(i < 0 ? swatch.length - 1 : i, 1, swatch.length - 1), [a, b] = [swatch[n - 1], swatch[n]], k = clamp((t - a[0]) / (b[0] - a[0]));
  return `rgb(${[1, 2, 3].map((j) => Math.round(mix(a[j], b[j], k))).join()})`;
}
// How much of the picture above the food is empty, as a fraction of its height: a page may cut that away for flat food
export const headroom = (look) => foodOf(look).top ?? 0;

// ---- temperature ----
// From the surface (0) to the middle (1): never colder outside than inside. What a sensor says beyond that (the needle went through the middle, or lies
// aslant) colours only the surroundings of that sensor: `more`.
const usual = (core) => { const m = clamp((215 - core) / 90, 0.12); return [core, core + m, core + 7 * m, core + 18 * m]; };
function heat(food, tips, air) {
  const all = food.deep.map((d, i) => ({ d, t: tips[i], i })).filter((s) => s.t != null), known = all.filter((s) => s.t < 214).sort((a, b) => a.d - b.d);
  if (!known.length) { const t = all.length ? 212 : 70; return { curve: new Float32Array(NODES).fill(t), more: [0, 0, 0, 0] }; }
  const steps = [];
  for (const s of known) { steps.push({ t: s.t, n: 1, d: [s.d] }); for (let l; (l = steps.length) > 1 && steps[l - 1].t > steps[l - 2].t;) { const b = steps.pop(), a = steps[l - 2]; a.t = (a.t * a.n + b.t * b.n) / (a.n + b.n); a.n += b.n; a.d.push(...b.d); } }
  const fit = steps.flatMap((s) => s.d.map((d) => [d, s.t])), [outer, warm] = fit[0], core = fit.at(-1)[1];
  const skin = Math.min(208, Math.max(warm, warm + Math.max(0, (air ?? warm) - warm) * 0.55, warm + (warm - core) * outer * 0.9)), points = [[0, skin], ...fit, [1.01, core]];
  let curve = new Float32Array(NODES);
  for (let i = 0, n = 0; i < NODES; i++) {
    const d = i / (NODES - 1); while (n < points.length - 2 && points[n + 1][0] < d) n++;
    const [a, b] = [points[n], points[n + 1]], k = b[0] > a[0] ? clamp((d - a[0]) / (b[0] - a[0])) : 1;
    curve[i] = mix(a[1], b[1], n ? k : 1 - (1 - k) ** 1.8);
  }
  for (let pass = 0; pass < 2; pass++) { const c = curve; curve = c.map((v, i) => (i && i < NODES - 1 ? (c[i - 1] + 2 * v + c[i + 1]) / 4 : v)); }
  const at = (d) => { const x = d * (NODES - 1), i = Math.min(NODES - 2, Math.floor(x)); return mix(curve[i], curve[i + 1], x - i); }, more = [0, 0, 0, 0];
  for (const s of known) more[s.i] = clamp(s.t - at(s.d), -40, 40);
  return { curve, more, at };
}
// Cooked meat never turns red again: every depth keeps the colour of the hottest it has been. `most` is that moment, `now` may be hotter in places
function hottest(food, now, most) {
  if (!most) return now;
  const curve = now.curve.map((v, i) => Math.max(v, most.curve[i])), top = (d) => { const x = d * (NODES - 1), i = Math.min(NODES - 2, Math.floor(x)); return mix(curve[i], curve[i + 1], x - i); };
  return { curve, more: food.deep.map((d, i) => (now.at && most.at ? Math.max(now.at(d) + now.more[i], most.at(d) + most.more[i]) - top(d) : 0)) };
}

// ---- the shader ----
const VERTEX = `#version 300 es
layout(location = 0) in vec2 corner; out vec2 at; void main() { at = vec2(corner.x * .5 + .5, .5 - corner.y * .5); gl_Position = vec4(corner, 0., 1.); }`;
const FRAGMENT = `#version 300 es
precision highp float; precision highp int;
in vec2 at; out vec4 color;
uniform sampler2D sheet, needle;
uniform vec2 size, sensors[4], places[4];
uniform vec4 from[${P}], place[${P}], needleAt;       // of every part: x, y in the sheet, x, y in the picture; width, height, scale, there or not
uniform float curve[${NODES}], old[${NODES}], more[4], oldMore[4], lightTop, glossTop, closed, crust, through, withNeedle, ghost, grey, line, pixel, dyed;
uniform vec2 turns, tones; uniform vec3 warm, dye;
uniform vec4 felt; uniform float alone;
uniform int stops; uniform vec4 lean[12], fatty[6], other[6];
const vec2 PICTURE = vec2(${W}., ${H}.);
vec3 part(int i, vec2 p, vec3 none) {
  vec2 q = (p - from[i].zw) * place[i].z; if (place[i].w < .5 || any(lessThan(q, vec2(0.))) || any(greaterThan(q, place[i].xy))) return none;
  return texture(sheet, (from[i].xy + clamp(q, vec2(.6), place[i].xy - .6)) / size).rgb;
}
float well(int i, vec2 p) { vec2 q = min(p - from[i].zw, place[i].xy - p + from[i].zw); return smoothstep(2., 9., min(q.x, q.y)); }   // 0 at the border of a part, where WebP mixes in its neighbour
float grown(float v) { return v * v; }
float nodes(float d, bool then) { float x = clamp(d, 0., 1.) * ${NODES - 1}.; int i = min(${NODES - 2}, int(x)); return then ? mix(old[i], old[i + 1], x - float(i)) : mix(curve[i], curve[i + 1], x - float(i)); }
float around(vec2 p, bool then) { float sum = 0.; for (int i = 0; i < 4; i++) { vec2 d = (p - places[i]) / vec2(118., 135.); sum += exp(-dot(d, d)) * (then ? oldMore[i] : more[i]); } return sum; }
vec3 ramp(vec4 s[12], int n, float t) { vec3 c = s[0].rgb; for (int i = 1; i < n; i++) c = mix(c, s[i].rgb, clamp((t - s[i - 1].w) / (s[i].w - s[i - 1].w), 0., 1.)); return c; }
vec3 ramp(vec4 s[6], float t) { vec3 c = s[0].rgb; for (int i = 1; i < 6; i++) if (s[i].w > 0.) c = mix(c, s[i].rgb, clamp((t - s[i - 1].w) / (s[i].w - s[i - 1].w), 0., 1.)); return c; }
float chance(vec2 p) { p = fract(p * vec2(.1031, .1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x * 7.13 + p.y); }
float cloud(vec2 p) { vec2 i = floor(p), f = p - i; f = f * f * (3. - 2. * f); return mix(mix(chance(i), chance(i + vec2(1., 0.)), f.x), mix(chance(i + vec2(0., 1.)), chance(i + 1.), f.x), f.y); }
vec3 film(vec3 c) { vec3 x = max(c, 0.) * ${EXPOSURE.toFixed(3)}, y = clamp(x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14), 0., 1.); return mix(1.055 * pow(y, vec3(1. / 2.4)) - .055, 12.92 * y, lessThan(y, vec3(.0031308))); }
vec3 embers(vec2 p) {   // the glow around the needle: at every sensor what it feels, and in between what lies between them
  vec2 a = sensors[0], way = sensors[3] - a; float u = dot(p - a, way) / dot(way, way), t = felt.x; for (int i = 1; i < 4; i++) t = mix(t, felt[i], clamp((p.x - sensors[i - 1].x) / (sensors[i].x - sensors[i - 1].x), 0., 1.));
  float far = length(p - a - clamp(u, -.15, 1.35) * way) / (34. + 16. * cloud(p / vec2(150., 50.)) + .10 * t); return ramp(lean, stops, t) * (.20 * exp(-far * far) + .075 * exp(-far * .9));
}
void main() {
  vec2 p = at * PICTURE; float face = part(7, p, vec3(0.)).r, shade = mix(1., part(9, p, vec3(.5)).r * 2., withNeedle * well(9, p));
  // the outside has four pictures: raw, closed by the heat and wet, browned, and with a deep crust. It browns as in the oven: dark and high places first, in patches that grow together. The board changes evenly
  vec3 cooked = part(0, p, vec3(0.)), c = part(1, p, cooked), under = vec3(.02); float body = part(13, p, vec3(0.)).r, some = .6 * cloud(p / vec2(52., 26.)) + .4 * cloud(p / vec2(15., 9.) + 3.);
  float dark = clamp((dot(cooked, vec3(.333)) - tones.x) / (tones.y - tones.x), 0., 1.), late = mix(.5, .5 * dark + .5 * some, body), soft = mix(.9, .32, body);
  c = mix(c, part(15, p, c), smoothstep(some * body * .5, .5 + some * body * .5, closed));
  c = mix(cooked, c, (1. - smoothstep(late - soft, late + soft, crust * (1. + 2. * soft) - soft)) * well(1, p));
  c = mix(c, part(12, p, c), crust * smoothstep(some * body * .4, .6 + some * body * .4, through) * well(12, p));            // cooked through: a deep crust, no red juice on the board, and brown meat shines on it
  c = pow(pow(c, vec3(2.2)) * shade, vec3(1. / 2.2));
  if (face > .004) {
    float d = part(10, p, vec3(0.)).r, lr = part(2, p, vec3(.7)).r, lc = part(3, p, vec3(.7)).r;
    float t = nodes(d, false) + around(p, false) + (part(11, p, vec3(.5)).r - .5) * 2.8 * ${DRIFT.toFixed(1)} * smoothstep(75., 110., nodes(d, false));    // muscles, bundles and seams do not all turn at the same moment
    float k = smoothstep(turns.x, turns.y, t), fat = part(6, p, vec3(0.)).r, light = mix(grown(lr), grown(lc), k) * lightTop * (1. + .12 * smoothstep(145., 172., t)), gloss = mix(grown(part(4, p, vec3(0.)).r), grown(part(5, p, vec3(0.)).r), k) * glossTop;
    float shut = part(14, p, vec3(0.)).r * smoothstep(120., 160., t);
    fat *= 1. - .4 * smoothstep(128., 170., t) * (1. - smoothstep(.86, .95, fat));     // fine marbling melts into the meat, a layer of fat stays
    vec3 flesh = mix(ramp(lean, stops, t), ramp(fatty, t), fat); if (place[8].w > .5) flesh = mix(flesh, ramp(other, t), part(8, p, vec3(0.)).r);
    flesh *= mix(vec3(1.), vec3(.60, .40, .26), shut);                                               // below the crust the meat is browned
    under = flesh * light * warm; gloss *= mix((1. + .9 * smoothstep(98., 128., t)) * (1. - .50 * clamp((t - 140.) / 22., 0., 1.) - .20 * clamp((t - 162.) / 25., 0., 1.)), 1. + .5 * smoothstep(100., 135., t), .7 * fat) * (1. - .5 * shut); gloss = min(gloss, .035) + min(max(gloss - .035, 0.), .12) * .55 + max(gloss - .155, 0.);   // the juice comes to the surface with the heat; well done meat is drier, but never dry; broad shine must not turn to milk, a bead of juice stays bright
    flesh = pow(flesh, vec3(1. + .12 * clamp(1. - light, -.3, .8)));                                // light that comes out of a dark spot has gone through more meat
    vec3 cut = film((flesh * light * warm + gloss * vec3(1.05, 1., .93)) * shade);
    if (ghost > 0.) { float g = nodes(d, true) + around(p, true) - line, w = abs(g) / max(fwidth(g), .0001); vec2 m = p - vec2(480., 300.); float dash = smoothstep(.35, .5, abs(fract(atan(m.y * 1.9, m.x) * 11.) - .5) * 2.); cut = mix(cut, mix(vec3(.96, .96, .94), vec3(.16, .11, .08), smoothstep(.45, .6, dot(cut, vec3(.3, .55, .15)))), ghost * .7 * (1. - smoothstep(.3, .7, fat)) * dash * smoothstep(1.5 * pixel + .6, .5 * pixel, w * pixel)); }
    c = mix(c, cut, face);
  }
  // the light of the photograph falls off by itself; only towards the borders of the picture the board goes over into the ground of the page, unevenly. The food and the probe do not fade
  vec2 e = at + .055 * (vec2(cloud(p / vec2(190., 60.)), cloud(p / vec2(150., 45.) + 7.)) - .5) + .02 * (cloud(p / vec2(40., 12.)) - .5); float solid = part(13, p, vec3(0.)).r, seen = smoothstep(.01, .14, e.x) * smoothstep(.99, .86, e.x) * smoothstep(.965, .74, e.y) * smoothstep(.0, .12, at.y); seen = max(seen, solid);
  c *= seen; if (alone > .5) { c = film(embers(p)) * smoothstep(0., .10, at.x) * smoothstep(0., .10, at.y) * smoothstep(1., .90, at.y); under = embers(p); seen = 1.; }
  if (withNeedle > 0.) {
    vec2 q = (p - needleAt.xy) / needleAt.zw;
    if (all(greaterThan(q, vec2(0.))) && all(lessThan(q, vec2(1.)))) {      // above the probe, below it how much of the cut it mirrors
      float rim = .75 / (2. * needleAt.w); vec4 n = texture(needle, vec2(q.x, min(q.y * .5, .5 - rim))); n.rgb = mix(n.rgb, clamp((n.r - n.b) * 1.22 * dye + n.b - (n.r - n.b) * .17, 0., 1.), dyed * smoothstep(.735, .745, q.x));   // yellow is what red has and blue has not, the rest is shine
      float m = grown(texture(needle, vec2(q.x, max(q.y * .5 + .5, .5 + rim))).r) * mix(1.4, 2.2, smoothstep(.45, .75, q.y));
      c = mix(c, 1. - (1. - n.rgb) * (1. - film(under * m)), n.a * withNeedle); seen = max(seen, n.a * withNeedle);
    }
  }
  c = mix(c, vec3(dot(c, vec3(.3, .55, .15))) * .62, grey);
  c += (chance(floor(p * 1.25)) - .5) * .034 * (1. - .7 * dot(c, vec3(.33))) * seen;     // grain of the film
  color = vec4(vec3(${7 / 255}) + max(c, 0.) * ${248 / 255}, 1.);
}`;

// ---- one WebGL for all ----
let G = null, broken = false;
function studio() {
  if (G || broken) return G;
  const canvas = document.createElement("canvas"), gl = canvas.getContext("webgl2", { alpha: true, antialias: false, depth: false, powerPreference: "low-power" });
  if (!gl) { broken = true; return null; }
  const program = gl.createProgram();
  for (const [kind, code] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) { const s = gl.createShader(kind); gl.shaderSource(s, code); gl.compileShader(s); gl.attachShader(program, s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) console.error(gl.getShaderInfoLog(s)); }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) { broken = !gl.isContextLost(); return null; }
  gl.useProgram(program); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const u = {}; for (let i = 0; i < gl.getProgramParameter(program, gl.ACTIVE_UNIFORMS); i++) { const { name } = gl.getActiveUniform(program, i); u[name.replace("[0]", "")] = gl.getUniformLocation(program, name); }
  gl.uniform1i(u.sheet, 0); gl.uniform1i(u.needle, 1);
  G = { canvas, gl, u, textures: new Map() };
  // iOS takes it away in the background. What is drawn stays, because it was copied; a new context takes over
  canvas.addEventListener("webglcontextlost", () => { G = null; setTimeout(() => { for (const s of hosts) paint(s); }, 400); });
  return G;
}

const pictures = new Map();
function fetched(url) {   // the decoded file, kept for a while after its last use
  let entry = pictures.get(url);
  if (!entry) { const img = new Image(); entry = { img, ready: false }; img.src = url; entry.wait = img.decode().then(() => { entry.ready = true; }, () => { pictures.delete(url); }); pictures.set(url, entry); }
  return entry;
}
function texture(url, unit) {
  const { gl, textures } = G; let t = textures.get(url); gl.activeTexture(gl.TEXTURE0 + unit);
  if (t) { textures.delete(url); textures.set(url, t); gl.bindTexture(gl.TEXTURE_2D, t); return; }
  t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, fetched(url).img);
  for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  textures.set(url, t);
  if (textures.size > KEEP + 2) { const [first, gone] = [...textures].find(([, x]) => x !== t); gl.deleteTexture(gone); textures.delete(first); pictures.delete(first); }
}

const stops = (list, n) => { const out = new Float32Array(n * 4); list.forEach(([t, hex], i) => out.set([...linear(hex), t], i * 4)); return out; };
function develop(s, canvas, width) {
  const { food, shown } = s, { gl, u } = G, w = Math.max(width, 640), h = Math.round(w / ASPECT);   // smaller than this it is made larger and shrunk, which keeps it calm
  if (G.canvas.width !== w || G.canvas.height !== h) { G.canvas.width = w; G.canvas.height = h; }
  gl.viewport(0, 0, w, h);
  const color = s.probe && needle(s.probe); if (color) texture(file(color), 1);
  texture(file(food.alone ? color ?? "black" : s.name), 0);
  const from = new Float32Array(P * 4), place = new Float32Array(P * 4); PANELS.forEach((n, i) => { const p = food.at[n]; if (p && !food.alone) { from.set([p[0], p[1], p[4], p[5]], i * 4); place.set([p[2], p[3], p[6], 1], i * 4); } });
  const most = s.most, now = hottest(food, heat(food, shown.tips, shown.air), most && heat(food, most.tips, most.air)), then = s.ghost ? heat(food, s.ghost, null) : now, [first, to] = food.browns ?? [58, 112], outer = Math.max(...[...shown.tips, ...(most?.tips ?? [])].filter((t) => t != null), 0);
  gl.uniform4fv(u.from, from); gl.uniform4fv(u.place, place); gl.uniform2f(u.size, ...food.size); for (const [at, list] of [[u.sensors, NEEDLE.tips], [u.places, NEEDLE.felt]]) gl.uniform2fv(at, list.flatMap(([x, y]) => [x * W, y * H]));
  gl.uniform1fv(u.curve, now.curve); gl.uniform1fv(u.more, now.more); gl.uniform1fv(u.old, then.curve); gl.uniform1fv(u.oldMore, then.more); gl.uniform1f(u.ghost, s.ghost ? 1 : 0); gl.uniform1f(u.line, food.line);
  gl.uniform1f(u.lightTop, food.light); gl.uniform1f(u.glossTop, food.gloss); gl.uniform3fv(u.warm, food.warm); gl.uniform2fv(u.turns, food.turns); gl.uniform1f(u.closed, smooth(first, first + (to - first) * 0.65, outer)); gl.uniform1f(u.crust, clamp((outer - mix(first, to, 0.4)) / ((to - first) * 1.05))); gl.uniform2f(u.tones, ...food.tones); gl.uniform1f(u.through, smooth(...(food.through ?? [138, 160]), now.curve[NODES - 1])); gl.uniform1f(u.withNeedle, color ? 1 : 0); gl.uniform1f(u.grey, s.grey ? 1 : 0); gl.uniform1f(u.pixel, W / w);
  gl.uniform1f(u.alone, food.alone ? 1 : 0); const felt = shown.tips.map((t, i) => t ?? shown.tips.slice(0, i).findLast((x) => x != null) ?? shown.tips.find((x) => x != null) ?? 70); gl.uniform4fv(u.felt, felt);
  gl.uniform1i(u.stops, food.lean.length); gl.uniform4fv(u.lean, stops(food.lean, 12)); gl.uniform4fv(u.fatty, stops(food.fat, 6)); if (u.other) gl.uniform4fv(u.other, stops(food.extra ?? food.fat, 6));
  if (color) gl.uniform4fv(u.needleAt, FOODS.probes[color].at);
  gl.uniform1f(u.dyed, color === "yellow" && s.probe.toLowerCase() !== "#f2c230" ? 1 : 0); gl.uniform3fv(u.dye, s.probe ? [1, 3, 5].map((i) => parseInt(s.probe.slice(i, i + 2), 16) / 255) : [0, 0, 0]);
  gl.drawArrays(gl.TRIANGLES, 0, 3); if (gl.isContextLost()) return false;
  const pen = canvas.getContext("2d"); canvas.width = width; canvas.height = Math.round(width / ASPECT); pen.imageSmoothingQuality = "high"; pen.drawImage(G.canvas, 0, 0, canvas.width, canvas.height); s.drawn = true; return true;
}

// ---- the pictures on the page ----
const states = new WeakMap(), hosts = new Set();
const sizes = new ResizeObserver((list) => { for (const { target } of list) { const s = states.get(target); if (s) paint(s); } });

function frame(host, kind) {
  let s = states.get(host);
  if (s && s.kind === kind && s.canvas.parentNode === host) return s;
  if (s) free(host);
  for (const old of hosts) if (old.drawn && !old.host.isConnected) free(old.host);   // the page has thrown it away
  const canvas = document.createElement("canvas"); canvas.setAttribute("aria-hidden", "true"); canvas.style.cssText = "position:absolute;inset:0;width:100%;height:100%;display:block;opacity:0;transition:opacity .35s;pointer-events:none";
  if (getComputedStyle(host).position === "static") host.style.position = "relative";
  host.style.aspectRatio = String(ASPECT); host.prepend(canvas);
  s = { host, kind, canvas, key: "", shown: null }; states.set(host, s); hosts.add(s); sizes.observe(host); return s;
}

const width = (s) => Math.min(FINE, Math.round(s.host.clientWidth * Math.min(3, devicePixelRatio || 1)));
async function paint(s) {
  if (states.get(s.host) !== s || !s.host.clientWidth) return;
  const w = width(s);
  if (s.plain || broken) {
    const url = s.kind === "idle" || s.food?.alone ? file("idle") : file(s.name + "-small"), e = fetched(url), color = !s.plain && !s.food?.alone && s.probe && needle(s.probe), n = color && fetched(file(color));
    await e.wait; await n?.wait; if (states.get(s.host) !== s || !e.ready) return;
    const pen = s.canvas.getContext("2d"); s.canvas.width = w; s.canvas.height = Math.round(w / ASPECT); pen.imageSmoothingQuality = "high"; s.canvas.style.filter = s.grey ? "grayscale(1) opacity(.62)" : ""; pen.drawImage(e.img, 0, 0, s.canvas.width, s.canvas.height);
    if (n?.ready) { const k = w / W, [x, y, a, b] = FOODS.probes[color].at; pen.drawImage(n.img, 0, 0, a, b - 1, x * k, y * k, a * k, b * k); }
    s.canvas.style.opacity = 1; s.drawn = true; return;
  }
  const need = [...(s.food.alone ? [fetched(file("black"))] : [fetched(file(s.name))]), ...(s.probe ? [fetched(file(needle(s.probe)))] : [])];
  if (need.some((e) => !e.ready)) { if (!s.waiting) { s.waiting = true; await Promise.all(need.map((e) => e.wait)); s.waiting = false; if (need.every((e) => e.ready)) paint(s); } return; }
  if (!studio()) { if (broken) paint(s); return; }
  s.canvas.style.filter = ""; if (develop(s, s.canvas, w)) s.canvas.style.opacity = 1;
}

function ease(s, tips, air) {
  cancelAnimationFrame(s.run);
  const a = s.shown, b = { tips, air };
  if (!a || still.matches || document.hidden || tips.every((t, i) => Math.abs((t ?? -99) - (a.tips[i] ?? -99)) < 0.05)) { s.shown = b; paint(s); return; }
  const t0 = performance.now(), step = (now) => {
    const k = smooth(0, 1, (now - t0) / EASE); s.shown = { tips: tips.map((t, i) => (t == null || a.tips[i] == null ? t : mix(a.tips[i], t, k))), air: air == null || a.air == null ? air : mix(a.air, air, k) };
    paint(s); if (k < 1) s.run = requestAnimationFrame(step);
  };
  s.run = requestAnimationFrame(step);
}

const higher = (a, b) => (a == null ? b : b == null ? a : Math.max(a, b)), any = (tips) => (tips?.some((t) => t != null) ? [0, 1, 2, 3].map((i) => tips[i] ?? null) : null);
// look: which food. tips: the four sensors in °F or null. spot is not needed for the colours. probe: its color, null without. ghost: the four sensors at
// the moment it came out, shows as a thin line how far the heat had come then. most: {tips, air}, the hottest each sensor has been in this cook up to the moment
// shown: meat keeps that colour while it cools. Without it the ghost and what was shown since stand in for it. small: a finished picture without the needle, unless tips are given.
export function picture(host, { look, tips = null, air = null, probe = null, ghost = null, most = null, small = false, grey = false, steam = false } = {}) {
  const s = frame(host, "food"), name = FOODS[look] ? look : "other", food = foodOf(name), have = any(tips), use = have ?? usual(food.still); ghost = any(ghost);
  if (small && !have) { const key = `${name} ${grey}`; if (s.key !== key || !s.plain) { Object.assign(s, { key, plain: true, name, food, grey, probe: null }); paint(s); } mist(s, false); return; }
  if (any(most?.tips)) most = { tips: any(most.tips), air: most.air ?? null };
  else if (ghost && !food.alone) { const old = s.name === name && s.ghost && s.most; most = { tips: use.map((t, i) => (t > 214 ? ghost[i] : higher(higher(t, ghost[i]), old ? old.tips[i] : null))), air: higher(old ? old.air : 280, air) }; }
  else most = null;
  const round = (v) => (v == null ? null : Math.round(v)), key = JSON.stringify([name, use, air == null ? null : Math.round(air / 4), probe, ghost, grey, most && [...most.tips.map(round), round(most.air / 4)]]); mist(s, steam && !grey);
  if (key === s.key) return;
  const other = s.name !== name || s.plain; Object.assign(s, { key, plain: false, name, food, probe, ghost: food.alone ? null : ghost, most, grey });
  if (other) s.shown = null;
  ease(s, use, air);
}

// Steam: a few soft clouds that rise behind the numbers. Only transforms, so that it costs nothing while it runs
function mist(s, on) {
  if (!on || still.matches) { s.steam?.remove(); s.steam = null; return; }
  if (s.steam) return;
  const box = s.steam = document.createElement("div"); box.setAttribute("aria-hidden", "true"); box.style.cssText = "position:absolute;inset:0;overflow:hidden;pointer-events:none;mix-blend-mode:screen";
  [[18, 15, 0, 9], [34, 19, 3.1, 11], [49, 13, 5.6, 10], [27, 11, 7.4, 12], [58, 12, 1.7, 13]].forEach(([left, wide, late, long], i) => {
    const c = document.createElement("div"); c.style.cssText = `position:absolute;left:${left}%;top:16%;width:${wide}%;height:34%;border-radius:50%;opacity:0;background:radial-gradient(closest-side,#ffffff3c,#ffffff1a 45%,#fff0)`; box.append(c);
    const side = i % 2 ? 1 : -1; c.animate([{ transform: "translate(0,38%) scale(.55,.7)", opacity: 0 }, { transform: `translate(${side * 12}%,0) scale(.8,1) rotate(${side * 6}deg)`, opacity: 1, offset: 0.35 }, { transform: `translate(${side * -10}%,-55%) scale(1.35,1.5) rotate(${side * -9}deg)`, opacity: 0 }], { duration: long * 1000, delay: -late * 1000, iterations: Infinity, easing: "linear" });
  });
  s.canvas.after(box);
}

export function idle(host) { const s = frame(host, "idle"); if (s.key !== "idle") { Object.assign(s, { key: "idle", plain: true, food: null }); paint(s); } }

export function free(host) {
  const s = states.get(host); if (!s) return;
  cancelAnimationFrame(s.run); sizes.unobserve(host); hosts.delete(s); states.delete(host); s.steam?.remove(); s.canvas.width = s.canvas.height = 1; s.canvas.remove();   // Safari counts the memory of canvases that are gone
}
