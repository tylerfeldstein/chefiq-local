// Every number that is derived from the readings. Nothing in here knows the page, so node can test it (tests/unit/numbers.test.mjs).
// A row is [Unix seconds, air, tip 1, tip 2, tip 3, tip 4] in °F, null where nothing was measured. Tip 1 is the point of the needle. spot is the
// sensor in the middle of the food (0 to 3), or null while it cooks: then the coldest one counts, as on the server.
const HOT = 95, ROOM = 72, HOLE = 420;
const known = (v) => v != null && Number.isFinite(v);
const median = (list) => { const s = [...list].sort((a, b) => a - b), m = s.length >> 1; return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : null; };
const part = (list, share) => { const s = [...list].sort((a, b) => a - b), at = (s.length - 1) * share, i = Math.floor(at); return s[i] + ((s[i + 1] ?? s[i]) - s[i]) * (at - i); };

// ---- rows ----
// Cooks from before the four sensors were kept have [second, middle, air]
export const whole = (rows) => (rows ?? []).filter((r) => r && known(r[0])).map((r) => (r.length < 4 ? [r[0], r[2] ?? null, r[1] ?? null, null, null, null] : r)).filter((r) => r.slice(1, 6).some(known));
// How many sensors there are, 1 to 4, for cooks that did not keep it: up to the last one that ever said something
export const sensors = (rows) => Math.max(1, ...[2, 3, 4, 5].filter((i) => rows.some((r) => known(r[i]))).map((i) => i - 1));
export const core = (row, spot = null) => { if (!row) return null; if (spot != null) return row[2 + spot] ?? null; const tips = row.slice(2, 6).filter(known); return tips.length ? Math.min(...tips) : null; };
// The sensor in the middle: given, or the one that was coldest over the last readings. Among equals the first, so it does not change with every tenth
export const middle = (rows, spot = null) => {
  if (spot != null) return spot;
  const sums = [0, 1, 2, 3].map((i) => { const v = rows.slice(-12).map((r) => r[2 + i]).filter(known); return v.length ? v.reduce((a, b) => a + b) / v.length : Infinity; });
  const least = Math.min(...sums); return Math.max(0, sums.findIndex((v) => v <= least + 0.3));
};
// Stretches without a reading. A thinned curve has fewer points, which is no silence, so its usual distance counts too
const usual = (rows) => median(rows.slice(1).map((r, i) => r[0] - rows[i][0])) ?? 0;
export const gaps = (rows) => { const least = Math.max(HOLE, 4 * usual(rows)); return rows.slice(1).flatMap((r, i) => (r[0] - rows[i][0] > least ? [[rows[i][0], r[0]]] : [])); };
const until = (rows, at) => (at == null ? rows : rows.filter((r) => r[0] <= at));
// The rows since `from`, but only those after the last silence: across one nobody knows how it went
const steady = (rows, from) => { const some = rows.filter((r) => r[0] >= from), hole = gaps(rows).at(-1); return hole && hole[1] > from ? some.filter((r) => r[0] >= hole[1]) : some; };

// When the food went into the heat: from there on the air stayed hot. null while it is cold
export const began = (rows) => {
  let found = null, cool = null;
  for (const r of rows.toReversed()) if ((r[1] ?? 0) >= HOT) { if (found != null && cool != null && cool - r[0] > 360) break; found = r[0]; cool = null; } else cool ??= r[0];
  return found;
};

// ---- how fast ----
const slope = (points) => {   // °F in 10 minutes: a straight line through all of them, which is calmer than the first against the last
  if (points.length < 4 || points.at(-1)[0] - points[0][0] < 240) return null;
  const n = points.length, t = points.reduce((s, p) => s + p[0], 0) / n, v = points.reduce((s, p) => s + p[1], 0) / n;
  const wide = points.reduce((s, p) => s + (p[0] - t) ** 2, 0);
  return wide ? (points.reduce((s, p) => s + (p[0] - t) * (p[1] - v), 0) / wide) * 600 : null;
};
// One sensor for the whole stretch. The coldest of each row would jump to another one whenever a single value is missing
const line = (rows, sensor, from, to) => steady(rows, from).filter((r) => r[0] <= to && known(r[2 + sensor])).map((r) => [r[0], r[2 + sensor]]);
// How many degrees the middle rises in 10 minutes, now or at another moment. null while that cannot be said
export const rate = (rows, spot = null, at = null) => { const some = until(rows, at), end = some.at(-1)?.[0]; return end == null || (at != null && at - end > HOLE) ? null : slope(line(some, middle(some, spot), end - 660, end)); };
// The last 10 minutes against the 10 before them: "faster", "slowing" or "steady". null while that cannot be said
export const trend = (rows, spot = null, at = null) => {
  const some = until(rows, at), end = some.at(-1)?.[0];
  if (end == null) return null;
  const sensor = middle(some, spot), now = slope(line(some, sensor, end - 600, end)), before = slope(line(some, sensor, end - 1200, end - 600));
  if (now == null || before == null) return null;
  const change = now - before;
  return Math.abs(change) < Math.max(0.6, 0.15 * Math.max(Math.abs(now), Math.abs(before))) ? "steady" : change > 0 ? "faster" : "slowing";
};

// ---- the air ----
// The last quarter of an hour. swing is how far it goes up and down, without the odd reading at both ends
// Not from the first ten minutes: then the air sensor itself is still getting warm
export const air15 = (rows, at = null, from = -Infinity) => {
  const some = until(rows, at), end = some.at(-1)?.[0], points = end == null ? [] : steady(some, Math.max(end - 900, from + 600)).filter((r) => known(r[1]));
  if (points.length < 4 || points.at(-1)[0] - points[0][0] < 240) return null;
  const air = points.map((r) => r[1]), low = part(air, 0.1), high = part(air, 0.9);
  return { average: air.reduce((a, b) => a + b) / air.length, low, high, swing: high - low };
};
// The air fell fast and came back: a door, a lid, or cold liquid, nobody can tell which. An oven that is turned down, or food that comes out, does
// not come back and is none. The oven's own ups and downs stay below the limit. {at: its lowest moment, from, to, low, depth}
export const dips = (rows, { from = began(rows), out = null } = {}) => {
  const some = rows.filter((r) => known(r[1]) && from != null && r[0] >= from && (out == null || r[0] < out)), found = [], quick = Math.max(300, 4 * usual(some));
  for (let i = 3, first = 0; i < some.length; i++) {
    while (some[first][0] < some[i][0] - 900) first++;
    if (i - first < 3) continue;
    let top = 0; for (let j = first; j < i; j++) top = Math.max(top, some[j][1]);
    if (some[i][1] > top - 25) continue;   // most readings end here, so a long cook costs no more than a short one
    const before = some.slice(first, i), base = median(before.map((r) => r[1])), fall = Math.max(25, 0.2 * (base - ROOM));
    if (base < HOT || some[i][1] > base - fall) continue;
    const high = before.findLast((r) => r[1] > base - fall / 2);
    const back = some.findIndex((r, j) => j > i && r[1] >= base - fall / 2);
    if (!high || some[i][0] - high[0] > quick) continue;
    if (back < 0 || some[back][0] - some[i][0] > 1800) { if (back < 0) break; continue; }
    const low = some.slice(i, back).reduce((a, b) => (b[1] < a[1] ? b : a));
    found.push({ at: low[0], from: high[0], to: some[back][0], low: low[1], depth: base - low[1] });
    i = back;
  }
  return found;
};

// ---- the needle ----
// Sensors that stick out of the food: they read like the air while it is much hotter than the middle. The point of the needle is always inside
export const outside = (rows, out = null) => {
  const hot = (out == null ? rows : rows.filter((r) => r[0] <= out)).filter((r) => known(r[1]) && known(core(r)) && r[1] > core(r) + 25).slice(-12), away = new Set();
  for (const i of [1, 2, 3]) { const v = hot.filter((r) => known(r[2 + i])); if (v.length && v.filter((r) => r[2 + i] > r[1] - 6).length > v.length / 2) away.add(i); }
  return away;
};
// The outermost sensor in the food against the middle: {sensor, value, more}. null if they are the same one
export const edge = (rows, spot = null, { at = null, out = null } = {}) => {
  const some = until(rows, at), row = some.at(-1), away = outside(rows, out), heart = core(row, middle(some, spot));
  const sensor = row ? [3, 2, 1, 0].find((i) => !away.has(i) && known(row[2 + i])) : null;
  if (sensor == null || !known(heart) || sensor === middle(some, spot)) return null;
  return { sensor, value: row[2 + sensor], more: row[2 + sensor] - heart };
};

// ---- the rest ----
// When the probe was pulled out of the food, for cooks from before the server kept that moment ("bare"). Its rule: 8° within three minutes, so fast
// no middle cools. The curve of an old cook may be thinned, so the speed counts as well. Afterwards the probe lay on the counter
export const pull = (rows, out, spot = null) => {
  const sensor = middle(until(rows, out), spot), some = rows.filter((r) => r[0] >= out && known(r[2 + sensor])), holes = gaps(rows), v = (r) => r[2 + sensor];
  for (let i = 0; i < some.length - 1; i++) for (let j = i + 1; j < some.length && (j === i + 1 || some[j][0] - some[i][0] <= 180); j++) {
    const fall = v(some[i]) - v(some[j]), time = some[j][0] - some[i][0];
    if (fall < 8 || (fall / time) * 180 < 8 || holes.some((g) => g[0] >= some[i][0] && g[1] <= some[j][0])) continue;
    while (i < j - 1 && v(some[i + 1]) > v(some[i]) - 1) i++;
    return some[i][0];
  }
  return null;
};
// What the middle did since it came out. state: "rising", "top" (no new high for 5 minutes), "past" (at least half a degree below its highest for 5 minutes), or
// null when it was heard too shortly to say. heardAll is false if a silence may hide a higher value, also one that lasts until now: then it is the "highest heard"
export const restState = (rows, cook, now = null) => {
  if (!cook?.out) return null;
  const { out } = cook, spot = middle(until(rows, out), cook.spot), bare = cook.bare ?? (cook.ended ? pull(rows, out, spot) : null), at = rows.findLast((r) => r[0] <= out && known(core(r, spot))), pulled = cook.pulled ?? core(at, spot);
  const some = rows.filter((r) => r[0] >= out && (bare == null || r[0] <= bare) && known(core(r, spot))).map((r) => [r[0], core(r, spot)]);
  const start = at && out - at[0] < HOLE ? [at[0], pulled ?? core(at, spot)] : null, all = start ? [start, ...some] : some, end = all.at(-1);
  if (!end) return { state: null, pulled, highest: pulled, at: out, rise: 0, now: pulled, heardAll: false };
  const top = all.reduce((a, b) => (b[1] > a[1] ? b : a)), hole = gaps(rows).findLast((g) => g[1] > out && g[0] < end[0]), since = hole ? hole[1] : all[0][0], old = all.filter((p) => p[0] <= end[0] - 300 && p[0] >= since);
  const mute = now != null && bare == null && now - end[0] > HOLE, late = all.filter((p) => p[0] > end[0] - 300), before = old.length ? Math.max(...old.map((p) => p[1])) : null;
  const state = mute ? null : !old.length ? (hole || end[0] - out > HOLE ? null : "rising") : late.every((p) => p[1] <= top[1] - 0.5) ? "past" : Math.max(...late.map((p) => p[1])) - before > 0.2 ? "rising" : "top";
  return { state, pulled, highest: top[1], at: Math.max(out, top[0]), rise: known(pulled) ? top[1] - pulled : null, now: end[1], heardAll: !hole && !!start && !mute };
};
// The expected top while it is of use: from what is reached already, and no longer once the top is there. rest: what the server expected, state: from restState()
export const hope = (rest, state) => (rest?.low == null || /top|past/.test(state?.state) || state?.highest > rest.high - 0.5 ? null : { ...rest, low: Math.max(rest.low, state?.highest ?? rest.low) });

// ---- the estimate ----
// How the expected time moved: what it was about half an hour ago (at least 12 minutes) against now. {was, then, now, moved in seconds (later is more), word}
export const agree = (cook) => {
  const f = cook?.forecast, said = cook?.said ?? [];
  if (!f) return null;
  const old = said.filter((s) => s[0] <= f.at - 720), was = old.length ? old.reduce((a, b) => (Math.abs(b[0] - f.at + 1800) < Math.abs(a[0] - f.at + 1800) ? b : a)) : null;
  if (!was) return null;
  const moved = f.likely - was[1], calm = Math.min((f.late - f.early) / 4, Math.max(900, (f.likely - f.at) / 10));   // a wide range is no reason to keep quiet about an hour
  return { was: was[1], then: was[0], now: f.likely, moved, word: Math.abs(moved) < Math.max(240, calm) ? "steady" : moved > 0 ? "later" : "earlier" };
};

// ---- one cook against another ----
// How much sooner than the last time the middle is as warm as it is now, in seconds. Later is less than 0, and null while that cannot be said
export const versus = (rows, before, cook, last) => {
  const now = core(rows.at(-1), cook.spot ?? middle(rows)), spot = last.spot ?? middle(before), then = before.find((r) => r[0] >= last.began && (last.out == null || r[0] <= last.out) && core(r, spot) >= now), first = core(rows[0], cook.spot ?? middle(rows));
  return now == null || first == null || now < first + 15 || !then || cook.seen === false || last.seen === false ? null : then[0] - last.began - (rows.at(-1)[0] - cook.began);
};
// How hot the oven was: the middle value of its air, once it had warmed up. null when that was not measured for long enough
export const oven = (rows, cook) => {
  const some = rows.filter((r) => r[0] >= cook.began + 900 && r[0] <= (cook.out ?? cook.ended) && known(r[1])).map((r) => r[1]).sort((a, b) => a - b);
  return some.length < 8 ? null : some[some.length >> 1];
};
