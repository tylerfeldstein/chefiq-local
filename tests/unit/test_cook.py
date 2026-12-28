"""Tests of the cooks, the forecasts and the texts for the phones on simulated food. Home Assistant is not needed:

    uv run --no-project --python 3.14 --with numpy python tests/unit/test_cook.py
"""

import json
import re
import unittest
from unittest import mock

from alone import alerts, foods, forecast, kitchen, oven

T0 = 1_800_000_000
PAGE = "/cook"


def new_kitchen():
    k = kitchen.Kitchen()
    k.put("two", 2, "Probe 2", "#f2c230", "AA:00:00:00:00:02")
    k.put("one", 1, "Probe 1", "#2b2b2b", "AA:00:00:00:00:01")
    k.phones = {"phone": "A phone"}
    return k


def follow(k, rows, food="beef-roast", alert=125, enter=0, until=None):
    """Runs rows through the kitchen as Home Assistant would. The answer: every alert as (second, kind, title, message)."""
    said, cook, asked = [], None, 0
    for t, a, b, c, d, air in rows:
        if until and t > until:
            break
        now = T0 + t
        k.probes["one"].hear(now, air, [a, b, c, d])
        if cook is None and t >= enter:
            cook = k.start("one", food, alert, ["phone"], "Somebody", now)
        if cook and k.cooks.get("one") is cook:
            if t - asked > 60:
                asked = t
                q = k.question(cook)
                k.answer(cook, forecast.forecast(**q) if q else None, now, q["rows"][-1][0] if q else 0)
            said += [(t, kind, title, message) for _, kind, title, message in k.tick(now)]
    return cook, said


def roast(**more):
    return oven.cook(6, 325, geometry=1.4, **more)


def done(rows, alert=125):
    return rows[(rows[:, 1:5].min(1) >= alert).argmax(), 0]


class Forecasts(unittest.TestCase):
    CASES = {   # radius in cm, oven, takes it out at, and how the food is shaped
        "roast": (6.0, 325, 125, dict(geometry=1.4)), "roast, probe off centre": (6.0, 325, 125, dict(geometry=1.4, off=0.08)),
        "slow rib roast": (7, 250, 125, dict(geometry=1.2, h=18)), "turkey": (7.5, 325, 165, dict(geometry=1.6)),
        "chicken": (4.3, 425, 165, dict(geometry=1.6, h=28)), "pork loin": (4.5, 350, 140, dict(geometry=1.1, off=0.1)),
        "the oven was opened twice": (6, 325, 125, dict(geometry=1.4, door=((4000, 4240), (6500, 6700))))}

    def test_it_is_close_and_honest(self):
        inside = asked = 0
        for name, (radius, oven_f, target, more) in self.CASES.items():
            rows = oven.cook(radius, oven_f, hours=5, **more)[:, [0, 5, 1, 2, 3, 4]]
            core = rows[:, 2:].min(1)
            end = rows[(core >= target).argmax(), 0]
            for part, allowed in ((0.4, 0.2), (0.6, 0.1), (0.8, 0.05), (0.95, 0.02)):
                n = int((rows[:, 0] < end * part).sum())
                (early, likely, late), curve, _ = forecast.forecast(rows[:n], target)
                left = end - rows[n - 1, 0]
                with self.subTest(name, part=part):
                    self.assertLess(abs(likely - left) / end, allowed)
                    self.assertTrue(early <= likely <= late)
                    self.assertAlmostEqual(curve[-1][1], target, delta=2)
                asked, inside = asked + 1, inside + (early - 60 <= left <= late + 60)
        self.assertGreaterEqual(inside / asked, 0.8, f"{inside} of {asked} ranges held the truth")

    def test_no_answer_from_too_little(self):
        self.assertIsNone(forecast.forecast([[t, 300, 40, 40, 41, 42] for t in (0, 15, 30)], 125))
        self.assertIsNone(forecast.forecast([[t, 300, None, None, None, None] for t in range(0, 900, 20)], 125))

    def test_no_answer_when_the_air_is_not_hot_enough(self):
        rows = oven.cook(3, 170, hours=3)[:, [0, 5, 1, 2, 3, 4]]
        self.assertIsNone(forecast.forecast(rows[rows[:, 0] < 7200], 190))

    def test_gaps_and_dead_sensors(self):
        """The radio is weak: most readings are lost, minutes at a time, and one sensor says nothing at all."""
        rows = oven.cook(6, 325, geometry=1.4, hours=3)[:, [0, 5, 1, 2, 3, 4]]
        end = rows[(rows[:, 2:].min(1) >= 125).argmax(), 0]
        some = [[t, None if i % 7 == 3 else air, *tips[:2], None, tips[3]] for i, (t, air, *tips) in enumerate(rows.tolist()) if t < end * 0.7 and i % 3 == 0 and not 2000 < t < 2900]
        (_, likely, _), *_ = forecast.forecast(some, 125)
        self.assertLess(abs(likely - (end - some[-1][0])) / end, 0.1)


class Cooks(unittest.TestCase):
    def kitchen(self):
        return new_kitchen()

    def test_a_whole_roast(self):
        end = done(roast(hours=3))
        k = self.kitchen()
        cook, said = follow(k, roast(hours=3, out=end + 60))
        self.assertEqual([kind for _, kind, *_ in said], ["soon", "reached", "rested"])
        soon, reached, _ = (s[0] for s in said)
        self.assertRegex(said[-1][3], r"^It has stopped rising, [\w ]+ after it came out\.$")
        self.assertTrue(180 < reached - soon < 1300, reached - soon)
        self.assertAlmostEqual(reached, end, delta=60)
        self.assertEqual((cook["stage"], cook["by_itself"]), ("out", True))   # nobody pressed anything: the air told
        self.assertGreaterEqual(cook["peak"], 129)
        past = k.end("one", T0 + 3 * 3600)
        self.assertLess(len(past["curve"]), 200)
        self.assertEqual(k.cooks, {})

    def test_without_an_alert_it_is_data_only(self):
        k = self.kitchen()
        cook, said = follow(k, roast(hours=2.2), alert=None)
        self.assertEqual((said, cook["forecast"], cook["stage"]), ([], None, "cooking"))
        self.assertGreater(k.view(T0 + 7900)["probes"][0]["rate"], 5)

    def test_a_cook_that_is_named_late_has_its_whole_curve(self):
        k = self.kitchen()
        cold = [(t, 40, 40, 40, 40, 68) for t in range(0, 1200, 20)]
        hot = [(t + 1200, *rest) for t, *rest in roast(hours=1)]
        cook, _ = follow(k, cold + hot, enter=1200 + 2400)
        self.assertAlmostEqual(cook["began"] - T0, 1300, delta=200)
        self.assertGreater(len(k.trail("one")), 100)

    def test_a_look_into_the_oven_is_not_taken_for_the_end(self):
        cook, said = follow(self.kitchen(), roast(hours=1.2, door=((3000, 3120),)))
        self.assertEqual((cook["out"], said), (None, []))

    def test_the_oven_went_off(self):
        _, said = follow(self.kitchen(), roast(hours=1.4, out=2600), alert=None)
        self.assertEqual([s[1] for s in said], ["cold"])

    def test_a_silent_probe(self):
        k = self.kitchen()
        follow(k, roast(hours=0.7))
        last = k.probes["one"].heard
        self.assertEqual([d[1] for d in k.tick(last + 300)], [])
        self.assertEqual([d[1] for d in k.tick(last + 700)], ["lost"])
        self.assertEqual(k.tick(last + 900), [])
        self.assertTrue(k.view(last + 700)["probes"][0]["quiet"])

    def test_it_can_be_changed_and_put_back(self):
        k = self.kitchen()
        cook, said = follow(k, roast(hours=3), alert=100, until=done(roast(hours=3), 100) + 60)
        self.assertEqual((cook["stage"], said[-1][1]), ("reached", "reached"))
        self.assertEqual(k.change("one", alert=140)["stage"], "cooking")   # and it tells again at the new one
        self.assertEqual(k.change("one", food="lamb")["alert"], 140)
        self.assertIsNone(k.change("one", alert=None)["alert"])
        k.out("one", T0 + 9000)
        self.assertEqual(k.back("one")["stage"], "cooking")
        with self.assertRaises(ValueError):
            k.start("one", "steak", 130, [], "Somebody", T0 + 9000)
        with self.assertRaises(ValueError):
            k.change("one", food="stone")

    def test_thermometers_come_and_go(self):
        k = self.kitchen()
        self.assertEqual([p["number"] for p in k.view(T0)["probes"]], [1, 2])
        follow(k, roast(hours=1))
        k.put("one", 3, "Smoker", "#2f7fd6", "AA:00:00:00:00:01")   # renamed while it cooks
        self.assertEqual([(p["number"], p["name"]) for p in k.view(T0 + 3600)["probes"]], [(2, "Probe 2"), (3, "Smoker")])
        self.assertIn("one", k.cooks)
        k.take("one", T0 + 3600)
        self.assertEqual((list(k.probes), k.cooks, k.past[0]["name"], k.past[0]["number"], k.past[0]["color"]), (["two"], {}, "Smoker", 3, "#2f7fd6"))
        with self.assertRaises(kitchen.Refused) as refused:
            k.start("one", "steak", None, [], "Somebody", T0 + 3700)
        self.assertEqual(refused.exception.code, "no_probe")

    def test_a_restart_changes_nothing(self):
        k = self.kitchen()
        follow(k, roast(hours=1))
        after = self.kitchen()
        after.load(json.loads(json.dumps(k.dump())), T0 + 3600)
        self.assertEqual(after.view(T0 + 3600), k.view(T0 + 3600))


class Rest(unittest.TestCase):
    """Out of the oven is not the end: the middle still rises, and that belongs to the cook."""

    def rested(self, minutes, silent=()):
        """A roast taken out at 6000 s, with nothing heard between the two moments of silent (minutes of the rest)."""
        k, rows, told = new_kitchen(), roast(hours=3.5, out=6000), []
        for t, a, b, c, d, air in rows:
            rest = (t - 6000) / 60
            if rest > minutes:
                break
            now = T0 + t
            if not (silent and silent[0] < rest < silent[1]):
                k.probes["one"].hear(now, air, [a, b, c, d])
            if "one" not in k.cooks:
                k.start("one", "beef-roast", None, ["phone"], "Somebody", now)
            if rest >= 0 and not k.cooks["one"]["out"]:
                k.out("one", now)
            told += [(round(rest), kind) for _, kind, *_ in k.tick(now)]
        return k, k.cooks["one"], told

    def test_the_carryover_is_recorded(self):
        k, cook, told = self.rested(60)
        self.assertEqual((told, cook["bare"]), ([], None))
        self.assertGreater(cook["peak"] - cook["pulled"], 8)
        self.assertGreater(k.trail("one")[-1][0], cook["out"] + 3500)
        card = next(iter(alerts.cards(k, "phone", T0 + 6000 + 3600, PAGE).values()))[1]
        self.assertRegex(card["message"], r"^Resting [\w ]+, (still rising|at its top)$")
        past = k.end("one", T0 + 9700)
        self.assertEqual(len(past["curve"][0]), 6)   # every sensor is kept
        self.assertGreater(past["curve"][-1][0], 9000)

    def test_the_curve_ends_when_the_probe_is_pulled_out(self):
        k, cook, _ = self.rested(40)
        peak, last, core = cook["peak"], k.probes["one"].trail[-1][0], k.core(cook)
        for i, cooler in enumerate((10, 22, 30, 36, 45, 50, 52)):
            k.probes["one"].hear(last + 16 * (i + 1), 80, [core - cooler] * 4)
            k.tick(last + 16 * (i + 1))
        self.assertAlmostEqual(cook["bare"], last, delta=180)
        self.assertEqual(cook["peak"], peak)
        self.assertEqual(k.tick(last + 1800), [])   # a probe that lies on the table may go silent
        k.tick(last + 4200)
        self.assertEqual(k.cooks, {})   # over by itself, and kept
        self.assertLess(k.past[0]["curve"][-1][0] + k.past[0]["began"], last + 20)

    def test_a_slow_cooling_middle_is_still_a_rest(self):
        k, cook, _ = self.rested(110)
        self.assertLess(k.core(cook), cook["peak"] - 1)
        self.assertIsNone(cook["bare"])

    def test_a_rest_that_is_not_heard_is_told_once_and_goes_on(self):
        k, cook, told = self.rested(60, silent=(1, 45))
        self.assertEqual([kind for _, kind in told], ["rest"])
        self.assertAlmostEqual(told[0][0], 11, delta=2)
        self.assertGreater(cook["peak"] - cook["pulled"], 8)

    def test_a_long_rest_is_not_ended(self):
        k, cook, _ = self.rested(5)
        for hour in range(1, 12):
            k.probes["one"].hear(cook["out"] + hour * 3600, 140, [150, 151, 152, 150])
            k.tick(cook["out"] + hour * 3600)
        self.assertIn("one", k.cooks)


class Pressed(unittest.TestCase):
    """What somebody presses, and what a second thought does to it."""

    def setUp(self):
        self.k = new_kitchen()
        self.now = T0
        self.told = []
        self.hear(100, 40)
        self.cook = self.k.start("one", "beef-roast", 125, ["phone"], "Somebody", self.now)

    def hear(self, middle, times=2, air=300):
        for _ in range(times):
            self.now += 20
            self.k.probes["one"].hear(self.now, air, [middle, middle + 4, middle + 12, middle + 30])
            self.told += [kind for _, kind, *_ in self.k.tick(self.now)]

    def press(self, what, *more, **words):
        """The number of the press."""
        return self.k.press("one", self.now, lambda: getattr(self.k, what)("one", *more, **words))[0]

    def test_the_target_sounds_again_after_it_went_back_in(self):
        self.hear(126)
        self.press("out", self.now)
        self.hear(118)
        self.press("back")
        self.hear(119)
        self.hear(126)
        self.assertEqual(self.told.count("reached"), 2)

    def test_an_alarm_that_nobody_answers_rings_three_times_more(self):
        """A message can get lost, and nobody says so."""
        self.hear(126)
        self.k.news.clear()
        self.hear(127, times=5)
        self.assertEqual(self.told.count("reached"), 1)
        self.hear(128, times=2)
        self.assertEqual(self.told.count("reached"), 2)
        [again] = [said for said in (self.k.tick(self.now + second) for second in range(0, 200, 5)) if said]
        self.assertEqual(again[0][1:], ("reached", "Beef roast 128°", "It reached 125° 5 min ago."))   # also when the probe is silent now
        self.hear(130, times=60)
        self.assertEqual((self.told.count("reached"), self.k.news), (3, []))   # the last one after ten minutes

    def test_an_alarm_does_not_ring_again_when_somebody_did_something(self):
        for what in (lambda: self.press("out", self.now), lambda: self.press("change", alert=140), lambda: self.hear(126, air=75), lambda: self.press("end", self.now)):
            with self.subTest():
                self.setUp()
                self.hear(126)
                what()
                self.told.clear()
                if "one" in self.k.cooks:
                    self.hear(127, times=8, air=75 if self.k.cooks["one"]["cool"] else 300)
                self.assertNotIn("reached", self.told)

    def test_after_a_long_time_without_home_assistant_it_rings_once(self):
        self.hear(126)
        self.assertEqual([len(self.k.tick(self.now + 400 + second)) for second in (0, 5, 10)], [1, 0, 0])

    def test_back_in_when_it_is_warm_enough_already(self):
        """What it was to reach lies behind it. Whoever puts it back wants more, and says how much."""
        self.hear(126)
        self.press("out", self.now)
        self.press("back")
        self.hear(127)
        self.assertEqual((self.told.count("reached"), self.cook["stage"], self.cook["alert"]), (1, "cooking", None))
        self.press("change", alert=135)
        self.hear(136)
        self.assertEqual(self.told.count("reached"), 2)

    def test_what_is_wanted_on_the_plate(self):
        self.press("change", plate=132)
        self.assertEqual((self.cook["plate"], self.cook["alert"]), (132, 122))   # a roast goes on rising
        self.k.answer(self.cook, ((3000, 3600, 4200), [[0, 120, 300]], (3, 6, 9, 900)), self.now, self.now)
        self.assertEqual(self.cook["alert"], 126)   # the forecast knows this one better
        self.k.answer(self.cook, ((300, 400, 500), [[0, 120, 300]], (3, 1, 9, 900)), self.now, self.now)
        self.assertEqual(self.cook["alert"], 126)   # and shortly before, it stays where it is
        self.press("change", food="brisket")
        self.assertEqual((self.cook["plate"], self.cook["alert"]), (None, None))
        self.press("change", alert=203)
        self.assertEqual((self.cook["plate"], self.cook["alert"]), (None, 203))

    def test_the_last_time_says_how_far_it_rises(self):
        self.k.past.append({"food": "beef-roast", "out": T0 - 9000, "ended": T0 - 6000, "pulled": 111, "peak": 125})
        self.press("change", plate=130)
        self.assertEqual(self.cook["alert"], 116)

    def test_the_result_and_the_next_time(self):
        self.hear(110, 60)
        self.press("end", self.now)
        self.k.review(self.cook["id"], "over", "", aim=122, food="lamb")
        self.assertEqual((self.k.past[0]["aim"], self.k.past[0]["food"]), (122, "lamb"))

    def test_undo(self):
        self.press("change", food="chicken", alert=None)
        self.k.undo("one", self.now + 5)
        self.assertEqual((self.k.cooks["one"]["food"], self.k.cooks["one"]["alert"]), ("beef-roast", 125))
        self.hear(126, 30)
        self.press("end", self.now)
        self.assertEqual((len(self.k.past), self.k.cooks), (1, {}))
        self.k.undo("one", self.now + 30)
        self.assertEqual((self.k.past, self.k.cooks["one"]["id"]), ([], self.cook["id"]))
        with self.assertRaises(ValueError):
            self.k.undo("one", self.now + 31)   # once
        self.press("out", self.now)
        with self.assertRaises(ValueError):
            self.k.undo("one", self.now + 90)   # and not forever

    def test_two_people_press_at_once(self):
        """The second press changes nothing, and must not take the way back from the first."""
        self.hear(126, 30)
        self.press("out", self.now)
        self.now += 1
        self.press("out", self.now)
        self.k.undo("one", self.now)
        self.assertIsNone(self.k.cooks["one"]["out"])
        self.press("end", self.now)
        with self.assertRaises(kitchen.Refused) as refused:
            self.press("end", self.now)
        self.assertEqual((refused.exception.code, len(self.k.past)), ("over", 1))

    def test_what_happened_is_said_once(self):
        self.hear(122)
        self.hear(126)
        self.press("out", self.now)
        self.hear(140, air=75)
        self.hear(138, 5, air=75)
        self.assertEqual([kind for _, kind, *_ in self.k.news], ["soon", "reached", "out", "rested"])

    def test_undo_takes_back_only_what_was_pressed_last(self):
        first = self.press("change", alert=140)
        self.hear(100)
        second = self.press("out", self.now)
        self.assertIsNone(self.press("change", alert=140))   # nothing changed, so there is nothing to take back
        with self.assertRaises(ValueError):
            self.k.undo("one", self.now + 1, first)
        self.k.mark("one", "basted", self.now)
        self.k.undo("one", self.now + 1, second)
        cook = self.k.cooks["one"]
        self.assertEqual((cook["alert"], cook["out"], [m["kind"] for m in cook["marks"]]), (140, None, ["basted"]))

    def test_a_press_that_fails_does_not_cost_the_undo(self):
        self.press("end", self.now)
        with self.assertRaises(kitchen.Refused):
            self.press("change", alert=130)
        self.k.undo("one", self.now + 1)
        self.assertEqual((self.k.cooks["one"]["id"], self.k.past), (self.cook["id"], []))

    def test_a_probe_pulled_out_at_the_target_without_a_key(self):
        self.hear(131, 8)
        for middle in (118, 104, 92, 84, 78, 74, 72, 72):
            self.hear(middle, 1, 72)
        cook = self.k.cooks["one"]
        self.assertEqual((cook["stage"], cook["by_itself"], cook["pulled"], cook["peak"], bool(cook["bare"])), ("out", True, 131, 131, True))

    def test_cold_meat_on_a_warm_needle_is_not_the_end(self):
        k = new_kitchen()
        for i, tip in enumerate((88, 88, 86, 70, 55, 48, 45, 44, 44, 45)):
            k.probes["one"].hear(T0 + 15 * i, 72 if i < 5 else 200 + 20 * i, [tip] * 4)
            if i == 1:
                k.start("one", "beef-roast", 125, [], "Somebody", T0 + 15)
            k.tick(T0 + 15 * i)
        self.assertIsNone(k.cooks["one"]["out"])

    def test_the_next_piece_begins_anew(self):
        self.hear(130, 40)
        self.press("end", self.now)
        ended = self.now
        self.hear(90, 3, 90)
        self.hear(50, 30, 400)
        cook = self.k.start("one", "steak", 130, [], "Somebody", self.now)
        self.assertGreater(cook["began"], ended)

    def test_a_sensor_that_sticks_out_never_becomes_the_middle(self):
        k = new_kitchen()
        probe, now = k.probes["one"], T0
        for i in range(50):
            now = T0 + 15 * i
            probe.hear(now, 400, [60 + 1.4 * i, 64 + 1.4 * i, 80 + 1.4 * i, 397])
            if i == 20:
                k.start("one", "steak", 135, [], "Somebody", now)
            k.tick(now)
        air = 400
        for i in range(1, 25):   # on the board: the needle's end cools at once, the steak goes on rising
            now, air = now + 15, 72 + (air - 72) * 0.75
            probe.hear(now, air, [128.6 + 0.1 * i, 131, 134, air - 2])
            k.tick(now)
        cook = k.cooks["one"]
        self.assertEqual((cook["outside"], cook["spot"], cook["by_itself"], cook["bare"]), ([3], 0, True, None))   # it noticed the cool air by itself
        self.assertAlmostEqual(k.core(cook), 131, 1)
        self.assertGreater(cook["pulled"], 128)

    def test_a_missing_middle_does_not_ring(self):
        self.hear(110, 14)
        for _ in range(3):
            self.now += 20
            self.k.probes["one"].hear(self.now, 300, [None, 127, 135, 150])
            self.told += [kind for _, kind, *_ in self.k.tick(self.now)]
            self.assertEqual(self.k.core(self.cook), 110)
        self.assertNotIn("reached", self.told)
        for _ in range(3):   # and a reading with the air alone stops nothing
            self.now += 200
            self.k.probes["one"].hear(self.now, 300, [None] * 4)
            self.k.question(self.cook)
            self.k.tick(self.now)

    def test_a_cook_that_fell_silent_ends_with_its_last_reading(self):
        self.hear(110, 30)
        last = self.now
        past = self.k.end("one", last + 8 * 3600)
        self.assertEqual((past["ended"], past["cut"]), (last, True))

    def test_a_target_that_does_not_fit_goes_with_the_food(self):
        self.press("change", food="lamb")
        self.assertEqual(self.k.cooks["one"]["alert"], 125)
        number = self.press("change", food="chicken")
        self.assertIsNone(self.k.cooks["one"]["alert"])
        self.k.undo("one", self.now, number)   # both in one press
        self.assertEqual((self.k.cooks["one"]["food"], self.k.cooks["one"]["alert"]), ("lamb", 125))
        self.press("change", food="chicken", alert=165)
        self.assertEqual(self.k.cooks["one"]["alert"], 165)

    def test_silence_is_told_each_time(self):
        for _ in range(2):
            self.now += 900
            self.told += [kind for _, kind, *_ in self.k.tick(self.now)]
            self.hear(110)
        self.assertEqual(self.told.count("lost"), 2)

    def test_marks_and_the_verdict_stay_with_the_cook(self):
        self.k.mark("one", "basted", self.now)
        self.k.mark("one", "turned", self.now + 60)
        self.k.unmark("one", round(self.now))
        self.hear(110, 30)
        past = self.k.end("one", self.now)
        self.k.review(past["id"], "right", "Two hours of rest")
        self.assertEqual(([m["kind"] for m in self.k.past[0]["marks"]], self.k.past[0]["verdict"]), (["turned"], "right"))

    def test_a_thinned_curve_keeps_the_door_and_the_highest_point(self):
        rows = [[i * 15, 150 if i == 1111 else 300, 140 if i == 2222 else 100, 120, 130, 135] for i in range(4000)]
        few = kitchen.thin(rows, 240)
        self.assertLess(len(few), 330)
        self.assertEqual((few[0], few[-1]), (rows[0], rows[-1]))
        self.assertIn(rows[1111], few)
        self.assertEqual([r[0] for r in few], sorted({r[0] for r in few}))
        self.assertGreater(max(min(r[2:]) for r in few), 119)


class Carryover(unittest.TestCase):
    def test_the_rise_after_it_comes_out(self):
        """Against the simulated oven, which is another model. The truth has to be in the range that is shown."""
        for radius, heat, target in ((4.5, 225, 125), (4.5, 300, 130), (6, 250, 130)):
            with self.subTest(radius=radius, heat=heat):
                whole = oven.cook(radius, heat, hours=8)
                out = float(whole[whole[:, 1:5].min(1) >= target][0][0])
                rows = [[r[0], r[5], *r[1:5]] for r in oven.cook(radius, heat, hours=out / 3600 + 1.5, out=out).tolist()]
                before = [r for r in rows if r[0] <= out]
                true = max(r[2] for r in rows) - before[-1][2]
                low, likely, high, after = forecast.carryover(before)
                self.assertTrue(low <= true <= high, (low, true, high))
                self.assertAlmostEqual(likely, true, delta=4)
                self.assertAlmostEqual(after / 60, (max(rows, key=lambda r: r[2])[0] - out) / 60, delta=15)


class Limit(unittest.TestCase):
    def test_the_rise_stays_below_boiling(self):
        carry = kitchen.Kitchen._carry((40, 50, 60, 900), 165)
        self.assertEqual((carry["low"], carry["high"]), (205, 205))
        self.assertEqual(kitchen.Kitchen._carry((1, 2, 3, 900), 208)["high"], 208)


class Beginning(unittest.TestCase):
    def test_the_time_in_is_known_only_if_it_was_seen(self):
        for air, seen in (((70, 70, 260, 270, 275), True), ((260, 265, 270, 272, 275), False)):
            k = new_kitchen()
            for i, a in enumerate(air):
                k.probes["one"].hear(1000 + i * 60, a, [45, 46, 50, 60], 90, -90, "x")
            self.assertEqual(k.view(1240)["probes"][0]["seen"], seen)
            self.assertEqual(k.start("one", "beef-roast", None, [], "Somebody", 1240)["seen"], seen)


class Long(unittest.TestCase):
    def test_a_look_after_a_day_is_quick(self):
        """It is taken every 5 seconds and for every page. The beginning is looked for once for each reading, not for each look."""
        k = new_kitchen()
        for i in range(24 * 240):
            k.probes["one"].hear(T0 + i * 15, 225 + i % 7, [60 + i / 50, 62 + i / 50, 65 + i / 50, 70 + i / 50], 90, -60, "x")
        now = T0 + 24 * 3600
        k.start("one", "brisket", 203, [], "Somebody", now)
        k.view(now)
        with mock.patch.object(kitchen.Probe, "_since_when", autospec=True, side_effect=kitchen.Probe._since_when) as looked:
            for _ in range(10):
                self.assertEqual(k.view(now)["probes"][0]["began"], T0)
            self.assertEqual(looked.call_count, 0)
            k.probes["one"].hear(now + 15, 72, [100, 100, 100, 100])
            self.assertIsNone(k.view(now + 15)["probes"][0]["began"])


class Stored(unittest.TestCase):
    def cooked(self):
        k = new_kitchen()
        follow(k, roast(hours=1))
        return k

    def test_a_broken_file_changes_nothing(self):
        good = self.cooked().dump()
        for broken in ([], {}, {**good, "probes": {"one": {}}}, {**good, "cooks": {"one": {"food": "lamb"}}}, {**good, "past": [{"food": "lamb"}]},
                       {**good, "probes": {"one": {"trail": [["x", 1, 1, 1, 1, 1]], "heard": 1, "battery": 1}}}):
            k = new_kitchen()
            with self.assertRaises((LookupError, TypeError, ValueError, AttributeError)):
                k.load(broken, T0)
            self.assertEqual((k.cooks, k.past, k.probes["one"].trail), ({}, [], []))

    def test_a_clock_that_is_behind(self):
        k, data = new_kitchen(), json.loads(json.dumps(self.cooked().dump()))
        k.load(data, T0 - 50000)
        self.assertLessEqual(k.probes["one"].heard, T0 - 50000)
        self.assertAlmostEqual(k.cooks["one"]["began"], T0 - 50000 - 3600, delta=200)
        k.probes["one"].hear(T0 - 49980, 300, [90, 91, 92, 93])
        self.assertEqual(k.tick(T0 - 49980), [])
        self.assertEqual([r[0] for r in k.trail("one")], sorted(r[0] for r in k.trail("one")))

    def test_the_first_version_had_names_for_probes(self):
        old = self.cooked()
        old.end("one", T0 + 3700)
        data = old.dump()
        data = {"probes": {"left": data["probes"]["one"] | {"address": "AA:00:00:00:00:01"}, "right": {"trail": [], "heard": 0, "battery": None, "address": None}}, "cooks": {},
                "past": [{k: v for k, v in data["past"][0].items() if k not in ("number", "name", "color")} | {"probe": "left"}]}
        new = kitchen.by_address(data)
        self.assertEqual((list(new["probes"]), new["past"][0]["probe"]), (["aa0000000001"], "aa0000000001"))


class Sensors(unittest.TestCase):
    def test_one_without_a_reading_is_missing(self):
        k = new_kitchen()
        k.probes["one"].hear(T0, 300, [50, 51, 52, 53])
        k.probes["one"].facts["missing"] = [1]
        probe = k.view(T0 + 5)["probes"][0]
        self.assertEqual((probe["tips"], probe["core"], probe["missing"]), ([None, 51, 52, 53], 50, [1]))   # the middle holds its last value for some minutes
        for i in range(1, 30):
            k.probes["one"].hear(T0 + 15 * i, 300, [None, 51, 52, 53])
        self.assertEqual(k.view(T0 + 450)["probes"][0]["core"], 51)

    def test_a_probe_with_one_sensor(self):
        """Protocol 2 and 3 say one temperature of the food. Everything works with it."""
        k = new_kitchen()
        cook, said = follow(k, [(t, a, None, None, None, air) for t, a, _, _, _, air in roast(hours=3)])
        self.assertEqual([kind for _, kind, *_ in said], ["soon", *["reached"] * 4])   # and nobody took it out
        self.assertAlmostEqual(said[1][0], done(roast(hours=3)), delta=200)


class Phones(unittest.TestCase):
    def test_celsius(self):
        k = new_kitchen()
        k.celsius = True
        _, said = follow(k, roast(hours=3), alert=129.2)
        self.assertRegex(" ".join(next(one for one in said if one[1] == "reached")[2:]), r"^Beef roast 54° It reached 54°\.$")
        k.change("one", alert=130.1)
        self.assertEqual(k.goal(k.cooks["one"]["alert"]), "54.5°")

    def test_only_the_target_is_a_critical_alert(self):
        reached, soon, lost = (alerts.alert("one", kind, "Beef roast 125°", "It reached 125°.", PAGE)["data"] for kind in ("reached", "soon", "lost"))
        self.assertEqual(reached["push"]["sound"], {"name": "default", "critical": 1, "volume": 1.0})
        self.assertEqual(reached["actions"][0]["action"], "CHEFIQ_OUT_one")
        for other in (soon, lost):
            self.assertNotIn("sound", other["push"])

    def test_a_card_for_every_probe(self):
        k = new_kitchen()
        sent, last = {}, {}
        chicken = oven.cook(4.3, 425, geometry=1.6, h=28, hours=1.5)
        for i, (t, *tips, air) in enumerate(roast(hours=1.5)[:260]):
            now = T0 + t
            k.probes["one"].hear(now, air, tips)
            if i == 0:
                k.start("one", "beef-roast", None, ["phone"], "Somebody", now)
            if i >= 60:
                k.probes["two"].hear(now, chicken[i][5], chicken[i][1:5])
            if i == 60:
                k.start("two", "chicken", 160, ["phone"], "Somebody", now)
            if i % 10 == 0 and (q := i > 60 and k.question(k.cooks["two"])):
                k.answer(k.cooks["two"], forecast.forecast(**q), now, q["rows"][-1][0])
            k.tick(now)
            for tag, (news, card) in alerts.cards(k, "phone", now, PAGE).items():
                if alerts.worth_sending(last.get(tag), news, now):
                    last[tag] = (now, news)
                    sent.setdefault(card["title"], []).append((t, card))
        self.assertEqual(set(sent), {"Beef roast", "Chicken"})
        for name, cards in sent.items():
            self.assertGreaterEqual(min(b[0] - a[0] for a, b in zip(cards, cards[1:])), alerts.SLOWEST)
            for _, c in cards:
                self.assertRegex(c["data"]["critical_text"], r"^\d+°$")
                self.assertFalse({"progress", "chronometer", "when"} & set(c["data"]))   # they would take the place of what it says
                self.assertNotIn("160", c["message"])
        beef, bird = sent["Beef roast"][-1][1], sent["Chicken"][-1][1]
        self.assertRegex(beef["message"], r"^Air \d+°$")   # no target, so no time
        self.assertGreater(sum(bool(re.match(r"[\w ]+ left · Air \d+°$", c["message"])) for _, c in sent["Chicken"]), 5)
        self.assertRegex(bird["message"], r"^Ready for [\w ]+ · Air \d+°$")
        self.assertEqual([c["data"]["notification_icon"] for c in (beef, bird)], ["mdi:numeric-1-circle", "mdi:numeric-2-circle"])
        self.assertEqual(sent["Chicken"][0][1]["data"]["notification_icon_color"], "#f2c230")
        k.probes["two"].heard -= 700
        self.assertIn("ago", list(alerts.cards(k, "phone", now, PAGE).values())[1][1]["message"])
        self.assertEqual(alerts.cards(k, "another", now, PAGE), {})

    def test_a_card_says_what_happens(self):
        k = new_kitchen()
        rows = roast(hours=3, out=done(roast(hours=3)) + 60)
        k.probes["one"].hear(T0, 325, [40, 40, 40, 40])
        cook, seen = k.start("one", "beef-roast", 125, ["phone"], "Somebody", T0), []
        for t, *tips, air in rows:
            k.probes["one"].hear(T0 + t, air, tips)
            k.tick(T0 + t)
            text = next(iter(alerts.cards(k, "phone", T0 + t, PAGE).values()))[1]["message"]
            if not seen or re.sub(r"\d+", "", text) != re.sub(r"\d+", "", seen[-1]):
                seen.append(text)
        self.assertTrue(any(re.match(r"Resting \d+ min, still rising$", one) for one in seen), seen[-6:])
        self.assertRegex(seen[-1], r"^Resting [\w ]+, highest \d+°$")
        now, peak = T0 + rows[-1][0], cook["peak"]
        for i in range(1, 20):   # the probe was pulled out and lies on the counter
            k.probes["one"].hear(now + 20 * i, 72, [73, 73, 73, 73])
            k.tick(now + 20 * i)
        [(corner, card)] = alerts.cards(k, "phone", now + 400, PAGE).values()
        self.assertEqual((corner[0], card["message"]), (f"{round(peak)}°", "The highest it was. The probe is out"))

    def test_a_card_that_got_old_is_followed_by_another(self):
        cook = {"id": 7, "food": "brisket", "entered": T0}
        self.assertEqual([alerts.tag(cook, T0 + hours * 3600) for hours in (0, 7, 8, 16)], ["7-brisket", "7-brisket", "7-brisket-1", "7-brisket-2"])

    def test_two_of_the_same_food_have_their_probe_in_the_name(self):
        k = new_kitchen()
        for key, food in (("one", "salmon"), ("two", "salmon")):
            k.probes[key].hear(T0, 300, [50, 51, 52, 53])
            k.start(key, food, None, ["phone"], "Somebody", T0)
        self.assertEqual([k.called(c) for c in k.cooks.values()], ["Salmon, Probe 1", "Salmon, Probe 2"])
        k.change("two", food="other")
        self.assertEqual([k.called(c) for c in k.cooks.values()], ["Salmon", "Probe 2"])

    def test_every_food_is_complete(self):
        for food in foods.menu():
            low, high = food["span"]
            self.assertTrue(all(low <= at <= high for _, at in food["marks"]), food["id"])
            self.assertLess(food.get("usual", 0), max(1, len(food["marks"])), food["id"])


class Fire(unittest.TestCase):
    """A slow cook, and what its heat does. The air is given, minute by minute."""

    def cook(self, airs, food="brisket", alert=203, middle=lambda minute: 158):
        k, told = new_kitchen(), []
        k.probes["one"].hear(T0, airs[0], [150, 151, 152, 153])
        cook = k.start("one", food, alert, ["phone"], "Somebody", T0)
        for minute, air in enumerate(airs):
            for second in (0, 30):
                now, core = T0 + 60 * minute + second, middle(minute)
                k.probes["one"].hear(now, air, [core, core + 1, core + 2, core + 3])
                told += [(minute, kind) for _, kind, *_ in k.tick(now)]
        return k, cook, told, now

    def test_a_fire_that_dies(self):
        k, cook, told, now = self.cook([240] * 120 + [240 - 2.4 * i for i in range(60)])
        self.assertEqual([kind for _, kind in told], ["cold"])
        self.assertLess(told[0][0], 120 + 35)
        self.assertFalse(k.stalled(cook, now))
        self.assertIn("The heat is going", next(iter(alerts.cards(k, "phone", now, PAGE).values()))[1]["message"])
        self.assertIn("sound", alerts.alert("one", "cold", "", "", PAGE, loud=True)["data"]["push"])

    def test_a_look_under_the_lid(self):
        k, cook, told, now = self.cook([240] * 120 + [130] * 7 + [200, 220] + [238] * 60)
        self.assertEqual((told, k.going(cook, now), k.stalled(cook, now)), ([], None, True))
        self.assertRegex(next(iter(alerts.cards(k, "phone", now, PAGE).values()))[1]["message"], r"^Standing still for [\w ]+ · Air 238°$")

    def test_a_smoker_that_was_turned_down(self):
        """It is lower and stays there, and it is still hot enough."""
        k, cook, told, now = self.cook([275] * 120 + [275 - 5 * i for i in range(10)] + [225] * 90)
        self.assertEqual((told, k.going(cook, now)), ([], None))

    def test_it_begins_anew_when_somebody_says_that_the_heat_is_lower(self):
        k, cook, *_ , now = self.cook([275] * 60)
        k.mark("one", "heat", now)
        self.assertIsNone(cook["usual"])


if __name__ == "__main__":
    unittest.main()
