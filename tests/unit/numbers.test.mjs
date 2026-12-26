// The derived numbers of the page:   node --test tests/unit/numbers.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";
import * as n from "../../custom_components/chefiq_local/frontend/numbers.js";

const T = 1.8e9, near = (a, b, by = 0.05) => assert.ok(Math.abs(a - b) <= by, `${a} is not about ${b}`);
// A row every 30 seconds for so many minutes: heart and air are functions of the minute
const cook = (minutes, heart, air = () => 325, more = [0, 4, 12, 25]) => Array.from({ length: minutes * 2 + 1 }, (_, i) => [T + i * 30, air(i / 2), ...more.map((m) => heart(i / 2) + m)]);
const without = (rows, from, to) => rows.filter((r) => r[0] <= T + from * 60 || r[0] >= T + to * 60);

test("rows of old cooks, nulls and the middle", () => {
  assert.deepEqual(n.whole([[0, 54, 170], [30, null, null], null]), [[0, 170, 54, null, null, null]]);
  assert.deepEqual(n.whole(undefined), []);
  assert.equal(n.core([0, 300, 90, null, 80, 120]), 80); assert.equal(n.core([0, 300, 90, null, 80, 120], 1), null); assert.equal(n.core([0, 300, null, null, null, null]), null); assert.equal(n.core(undefined), null);
  assert.equal(n.middle(cook(10, () => 80, undefined, [5, 0, 7, 20])), 1); assert.equal(n.middle(cook(1, () => 80), 2), 2); assert.equal(n.middle([]), 0); assert.equal(n.middle(cook(10, () => 40, undefined, [0.2, 0, 0.1, 0])), 0, "among equals the tip");
});

test("silences", () => {
  const rows = cook(60, (m) => 60 + m);
  assert.deepEqual(n.gaps(rows), []); assert.deepEqual(n.gaps([]), []); assert.deepEqual(n.gaps(rows.slice(0, 1)), []);
  assert.deepEqual(n.gaps(without(rows, 20, 40)), [[T + 1200, T + 2400]]);
  assert.deepEqual(n.gaps(rows.map((r) => [T + (r[0] - T) * 16, ...r.slice(1)])), [], "a thinned cook of 16 hours has no silence");
});

test("when it went in", () => {
  assert.equal(n.began(cook(60, () => 60, (m) => (m < 5 ? 72 : 325))), T + 300);
  assert.equal(n.began(cook(60, () => 60, (m) => (m < 5 ? 72 : m > 30 && m < 34 ? 80 : 325))), T + 300, "a look into the oven is no beginning");
  assert.equal(n.began(cook(60, () => 60, (m) => (m < 20 ? 325 : m < 35 ? 75 : 325))), T + 2100, "an earlier cook does not count");
  assert.equal(n.began(cook(10, () => 60, () => 72)), null); assert.equal(n.began([]), null);
  assert.equal(n.began(cook(60, () => 110, (m) => (m < 5 ? 72 : m < 40 ? 325 : 80))), T + 300, "also when it is out by now");
});

test("rate", () => {
  near(n.rate(cook(30, (m) => 60 + m * 0.5)), 5);
  near(n.rate(cook(30, (m) => 60 + m * 0.5 + (Math.round(m * 2) % 2 ? 0.4 : -0.4))), 5, 0.3);
  near(n.rate(cook(30, (m) => 60 + m * (m < 15 ? 1 : 0) + (m >= 15 ? 15 : 0)), null, T + 600), 10);
  assert.equal(n.rate(cook(3, (m) => 60 + m)), null, "too short"); assert.equal(n.rate([]), null);
  assert.equal(n.rate(without(cook(40, (m) => 60 + m), 10, 38)), null, "not across a silence");
  near(n.rate(without(cook(60, (m) => 60 + m), 10, 38)), 10);
  assert.equal(n.rate(without(cook(60, (m) => 60 + m), 10, 38), null, T + 1800), null, "not in the middle of one");
  near(n.rate(cook(30, (m) => 60 + m * 0.5).map((r, i) => (i % 3 ? r : [r[0], r[1], null, null, null, null]))), 5, 0.2);
  near(n.rate(cook(30, (m) => 130 - m * 0.1), 0), -1);
});

test("a sensor that misses single values does not make the middle jump", () => {
  const rows = cook(40, (m) => 60 + m * 0.6, undefined, [0, 4, 12, 25]).map((r, i) => [r[0], r[1], null, i % 7 ? r[3] : null, r[4], r[5]]);
  near(n.rate(rows), 6); assert.equal(n.trend(rows), "steady");
  const late = cook(40, (m) => 60 + m * 0.6).map((r, i) => (i === 80 ? [r[0], r[1], null, ...r.slice(3)] : r)); near(n.rate(late), 6);
  assert.equal(n.edge(late), null, "no comparison with a middle that was not measured");
});

test("trend", () => {
  assert.equal(n.trend(cook(40, (m) => 60 + m * 0.5)), "steady"); assert.equal(n.trend(cook(40, (m) => 60 + m * m * 0.02)), "faster"); assert.equal(n.trend(cook(40, (m) => 120 - (40 - m) ** 2 * 0.02)), "slowing");
  assert.equal(n.trend(cook(12, (m) => 60 + m)), null); assert.equal(n.trend(without(cook(40, (m) => 60 + m), 22, 34)), null); assert.equal(n.trend([]), null);
});

test("the air", () => {
  const { average, swing } = n.air15(cook(60, () => 90, (m) => 325 + 10 * Math.sin(m)));
  near(average, 325, 3); near(swing, 19, 2);
  assert.equal(n.air15(cook(2, () => 90)), null); assert.equal(n.air15(cook(30, () => 90, () => null)), null); assert.equal(n.air15([]), null);
  near(n.air15(without(cook(60, () => 90, (m) => (m < 40 ? 200 : 325)), 38, 50)).average, 325, 0.1);
});

test("the air dipped", () => {
  const door = (m) => (m > 30 && m < 33 ? 240 : 325), [one, ...rest] = n.dips(cook(60, () => 90, door));
  assert.equal(rest.length, 0); near(one.at, T + 1830, 90); near(one.depth, 85); near(one.to, T + 1980, 1);
  assert.equal(n.dips(cook(60, () => 90, (m) => 325 + 14 * Math.sin(m))).length, 0, "an oven swings");
  assert.equal(n.dips(cook(60, () => 90, (m) => (m < 30 ? 450 : 325))).length, 0, "turned down");
  assert.equal(n.dips(cook(60, () => 90, (m) => (m < 50 ? 325 : 80))).length, 0, "it came out");
  assert.equal(n.dips(cook(60, () => 90, (m) => (m < 50 ? 325 : m < 55 ? 80 : 325)), { out: T + 3000 }).length, 0, "after it came out nothing counts");
  assert.equal(n.dips(cook(90, () => 90, (m) => ((m > 30 && m < 33) || (m > 60 && m < 62) ? 230 : 325))).length, 2);
  assert.deepEqual(n.dips([]), []); assert.deepEqual(n.dips(cook(60, () => 90, () => null)), []);
  assert.equal(n.dips(cook(60, () => 90, (m) => (m < 10 ? 72 : 325))).length, 0, "the beginning is none");
});

test("sensors in the air, and the outermost in the food", () => {
  const thin = cook(30, () => 90).map((r) => [...r.slice(0, 4), 322, 326]);
  assert.deepEqual([...n.outside(thin)], [2, 3]); assert.deepEqual([...n.outside(cook(30, () => 90))], []); assert.deepEqual([...n.outside([])], []);
  assert.deepEqual([...n.outside(cook(30, () => 90, () => 95, [0, 1, 2, 3]))], [], "cool air says nothing");
  assert.equal(n.edge(thin).sensor, 1); near(n.edge(thin).more, 4); near(n.edge(cook(30, () => 90)).more, 25);
  assert.equal(n.edge(cook(30, () => 90).map((r) => [...r.slice(0, 3), null, null, null])), null); assert.equal(n.edge([]), null);
  const rests = [...thin, ...thin.map((r) => [r[0] + 1830, 75, 95, 96, 74, 74])];
  assert.deepEqual([...n.outside(rests, T + 1800)], [2, 3], "it still counts after it came out");
});

test("the rest", () => {
  const out = T + 3600, rows = (after, long = 40) => cook(60 + long, (m) => (m <= 60 ? 60 + m : after(m - 60)), (m) => (m <= 60 ? 325 : 90)), of = (r, extra) => n.restState(r, { out, spot: 0, pulled: 120, ...extra });
  assert.equal(n.restState(rows((m) => 120), { out: null }), null);
  let s = of(rows((m) => 120 + m * 0.3, 20)); assert.equal(s.state, "rising"); near(s.rise, 6); assert.equal(s.heardAll, true);
  s = of(rows((m) => 120 + 9 * Math.min(1, m / 14))); assert.equal(s.state, "top"); near(s.highest, 129); near(s.at, out + 14 * 60, 31);
  s = of(rows((m) => 129 - Math.abs(m - 14) * 0.2)); assert.equal(s.state, "past"); near(s.at, out + 840, 1);
  assert.equal(of(rows((m) => 120 + m * 0.2, 2)).state, "rising", "right after it came out");
  s = of(without(rows((m) => 120 + 9 * Math.min(1, m / 14)), 61, 99)); assert.equal(s.state, null); assert.equal(s.heardAll, false); near(s.highest, 129);
  s = of(rows((m) => 120 + m * 0.3).filter((r) => r[0] <= out - 300 || r[0] >= out + 2350)); assert.equal(s.heardAll, false, "silent from before it came out until almost now"); assert.equal(s.state, null);
  s = of(rows((m) => (m <= 30 ? 120 + m * 0.3 : 72)), { bare: out + 1800 }); assert.equal(s.state, "rising"); near(s.now, 129, 0.3);
  s = of(rows(() => 100).filter((r) => r[0] < out - 1200)); assert.equal(s.state, null); assert.equal(s.highest, 120); assert.equal(s.rise, 0);
  const cut = rows((m) => 120 + m * 0.5, 5), end = cut.at(-1)[0], late = (now, more) => n.restState(cut, { out, spot: 0, pulled: 120, ...more }, now);
  assert.equal(late(end + 60).heardAll, true); assert.equal(late(end + 2700).heardAll, false, "it may have risen since"); assert.equal(late(end + 2700).state, null); assert.equal(late(end + 2700, { bare: end }).heardAll, true, "the probe was pulled out, there is nothing to miss");
});
test("the expected top", () => {
  const rest = { low: 119.5, likely: 124.5, high: 129.3, after: 3600 };
  assert.equal(n.hope(null, null), null); assert.equal(n.hope({}, null), null); assert.equal(n.hope(rest, { state: null, highest: 111 }).low, 119.5);
  assert.equal(n.hope(rest, { state: "rising", highest: 125.1 }).low, 125.1, "what is reached is not expected"); assert.equal(n.hope(rest, { state: "rising", highest: 129 }), null);
  assert.equal(n.hope(rest, { state: "top", highest: 122 }), null); assert.equal(n.hope(rest, { state: "past", highest: 122 }), null);
});

test("a probe that was pulled out of an old cook", () => {
  const out = T + 3600, after = (m) => (m <= 30 ? 111 + m * 0.4 : Math.max(72, 123 - (m - 30) * 14)), rows = cook(120, (m) => (m <= 60 ? 51 + m : after(m - 60)), (m) => (m <= 60 ? 325 : m <= 90 ? 85 : 74), [0, 1, 2, 3]);
  near(n.pull(rows, out), out + 1800, 31);
  near(n.pull(rows.filter((r, i) => !(i % 8)), out), out + 1800, 241, "thinned to 4 minutes");
  const s = n.restState(rows, { out, spot: 0, pulled: 111, ended: out + 3600 }); near(s.highest, 123, 0.3); near(s.at, out + 1800, 31); near(s.now, 123, 1);
  assert.equal(n.pull(cook(120, (m) => (m <= 60 ? 60 + m : 120 - (m - 60) * 0.5)), out), null, "food that cools");
  assert.equal(n.pull(without(rows, 85, 115), out), null, "nobody saw it"); assert.equal(n.pull([], out), null);
});

test("the estimate and how it moved", () => {
  const at = T + 7200, forecast = { at, early: at + 2400, likely: at + 3000, late: at + 4200 };
  assert.equal(n.agree({ forecast: null }), null); assert.equal(n.agree(null), null); assert.equal(n.agree({ forecast, said: [[at - 300, at + 100]] }), null);
  const a = n.agree({ forecast, said: [[at - 3600, at], [at - 1800, at + 1800], [at - 900, at + 2900], [at - 60, at + 3000]] });
  assert.equal(a.was, at + 1800); assert.equal(a.moved, 1200); assert.equal(a.word, "later");
  assert.equal(n.agree({ forecast, said: [[at - 1800, at + 3100]] }).word, "steady"); assert.equal(n.agree({ forecast, said: [[at - 1800, at + 6100]] }).word, "earlier");
  assert.equal(n.agree({ forecast: { at, early: at + 7200, likely: at + 19400, late: at + 28800 }, said: [[at - 1800, at + 14400]] }).word, "later", "83 minutes are news, however wide the range is");
});

test("how many sensors a cook had", () => {
  assert.equal(n.sensors(cook(5, () => 60)), 4); assert.equal(n.sensors(cook(5, () => 60).map((r) => [...r.slice(0, 5), null])), 3); assert.equal(n.sensors(cook(5, () => 60).map((r) => [...r.slice(0, 3), null, null, null])), 1); assert.equal(n.sensors([]), 1);
  assert.equal(n.sensors(cook(5, () => 60).map((r) => [...r.slice(0, 3), null, ...r.slice(4)])), 4, "one that said nothing in between is there nevertheless");
});
