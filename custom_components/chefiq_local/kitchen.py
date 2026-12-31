"""The probes and what is being cooked with them. No Home Assistant in here: it is told what a probe said and what somebody pressed,
and it answers with what the page shows and which alerts are due.

A cook is a probe with the name of a product on it. It may have a temperature at which the phones are told (alert); without one it is
data only. Its stages: cooking, soon (a few minutes before the alert), reached, and out. Out is not the end: the food rests, the heat of its
outside goes on into the middle, and the cook is recorded until somebody finishes it or the probe has been pulled out of the food. A probe's readings are kept from the moment it is
heard, so a cook that somebody names late still has its whole curve. Temperatures are in °F, moments are Unix seconds; only the texts for the
phones are in the unit of the house.
"""

from bisect import bisect_left
from copy import deepcopy

from .foods import FOODS, METHODS

EVERY = 15             # seconds between two readings that are kept
KEEP = 36 * 3600       # how long they are kept
GAP = 420              # seconds without a reading that are a hole in the curve
QUIET = 180            # a probe that was not heard for this long is shown as quiet
LOST = 600             # and after this long, somebody who cooks is told
ALONE = 1800           # after this long it rings, for a slow cook with a target: at night nobody reads a quiet message
HOT = 95               # °F. Air above this means that the probe is in an oven or on a grill
SOON = 600             # seconds before the alert temperature that the phones hear of it
NEAR = 4               # or this many degrees
RINGS = (120, 300, 600)   # seconds after which the alarm rings again if nobody did anything: a message can get lost, and Home Assistant does not say so
OPEN = 180             # seconds that the air has to stay cool to count as "it is out": a look into the oven is shorter
FORGET = 8 * 3600      # a cook is over when its probe was not heard for this long
REST = 12 * 3600       # or this long after it came out: a brisket may rest over night
BARE = 3600            # or this long after the probe was pulled out of the food
WARM = 100             # °F. Below it a fall can be a probe that was warm from the hand and went into cold meat
PULLED = 8             # °F within three minutes. Food cannot cool that fast in the middle, so the probe is no longer in it
HOTTEST = 205          # °F. The water in the food keeps its middle below that while it rests
NEW = 25               # and so many mean that the probe went into another piece
HOLD = 300             # seconds that the last value stands in for a sensor that says nothing
RESTED = 1             # °F below its highest: the heat no longer moves into the middle, so the rest has done its work
PAST = 60              # cooks that are remembered
UNDO = 60              # seconds in which what somebody pressed can be taken back
QUICK = 900            # seconds. So near the end, or with something that is done so soon, a new estimate counts for more than the one before
SETTLED = 600          # seconds before it comes out in which the temperature for that no longer moves, or the last fifth of a short cook
WELL_BELOW = 35        # °F that the air is below its usual height when the heat is going
VAGUE = 4 * 3600       # seconds. When it can be ready that much earlier or later, only the earliest moment is worth saying
GOING = 600            # seconds that it has to be down there: a look under the lid is shorter
HOLDS = 200            # °F. Less air than this, and a slow cook gets nowhere
FLARE = 60             # °F that the air is above its usual height when a fire runs away
MOST = 30              # °F that it comes out below what is wanted after resting, at most
KEEPS = 145            # °F. Something big that rests for hours is still well above 140, below which it should not be kept
OVEN = 120             # °F. Air this hot, for BEGINS seconds and around something that stays cooler, starts a cook by itself
BEGINS = 90
SLIP = 120             # seconds in which another heat of the oven corrects the one before
ROOM = 72              # °F, the air outside the heat
BARELY = 20            # °F. A needle without food warms by more than that while it is waited for
PAN = 150, 12, 100     # seconds, °F and °F: in a pan the air stays cool. There the outer sensor has to rise so long, by so much, to so much
AGAIN = 170, 200       # °F. The air around something that came out has to get that hot to count as back in the heat: when it was noticed that it is out, and when somebody said so
COOKED = 110           # °F. Something this warm that has left the heat for good is resting
MARKS = ("turned", "basted", "wrapped", "off_heat", "on_heat", "heat", "other")   # what a chef can note while it cooks


class Refused(ValueError):
    """What somebody wanted cannot be done. The text is for them, the code is for a page that speaks another language."""

    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


# What a cook knows besides its product, its alert and its phones. methods: [[from when on, how it is cooked, °F or None], ...] if somebody said so, 0 for from the
# beginning. set: when that was said first
BLANK = {"plate": None, "thick": None, "methods": [], "set": 0, "rise": None, "usual": None, "low": None, "still": None, "crest": None, "seen": True, "stage": "cooking", "out": None, "pulled": None, "peak": None, "spot": None, "middle": None, "outside": [], "told": [], "forecast": None, "asked": 0, "above": 0, "cool": None, "bare": None,
       "rang": None, "rings": 0, "chill": None, "marks": [], "rest": None, "said": [], "by_itself": False, "auto": False, "waits": False}


def thin(rows, points):
    """Fewer readings for a chart. Of each stretch the first stays, and the ones with the coolest and the hottest air and the hottest middle, so no
    opened door and no highest point gets lost."""
    if len(rows) <= points:
        return rows
    size, kept = len(rows) / (points / 3), []
    for i in range(round(points / 3)):
        part = rows[int(i * size):int((i + 1) * size)]
        aired = [r for r in part if r[1] is not None]
        warm = [r for r in part if any(t is not None for t in r[2:6])]
        some = part[:1] + ([min(aired, key=lambda r: r[1]), max(aired, key=lambda r: r[1])] if aired else []) + ([max(warm, key=lambda r: min(t for t in r[2:6] if t is not None))] if warm else [])
        kept += sorted({r[0]: r for r in some}.values(), key=lambda r: r[0])
    return kept + rows[-1:] if kept[-1] is not rows[-1] else kept


def minutes(seconds):
    """A length of time as people say it, rounded to what an estimate is worth."""
    m = max(1, round(seconds / 60))
    m = m if m < 20 else 5 * round(m / 5)
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60} min" if m % 60 else f"{m // 60} h"


# What a probe says besides the temperatures that are kept: its model, the version of its packets, how many sensors in the food that version has,
# which of them (1 to 4) say that they have no reading, what the probe itself takes for the temperature of the food, and that of its electronics
FACTS = {"model": None, "protocol": None, "sensors": 4, "missing": [], "food": None, "chip": None}


class Probe:
    def __init__(self, key, number, name, color, address):
        self.key, self.number, self.name, self.color, self.address = key, number, name, color, address   # the number is printed on it
        self.facts = dict(FACTS)
        self.trail = []        # [moment, air, tip 1, 2, 3, 4], oldest first. Tip 1 is the point
        self.heard = self.since = 0   # since: what was measured before belongs to food that is finished
        self.battery = self.signal = self.via = None
        self._began = None, None   # (what it was asked about, the answer) of began()
        self.docked = None     # whether it lies in its dock, None if nobody knows
        self.in_dock = None    # when a base station last said that it does. None once it was heard since then

    def after(self, moment):
        """The readings from this moment on. This is asked every few seconds, and a long cook has thousands of them, so it does not walk through all."""
        return self.trail[bisect_left(self.trail, moment, key=lambda row: row[0]):]

    def hear(self, now, air, tips, battery=None, signal=None, via=None):
        """True when this is a new reading that is kept."""
        self.heard, self.signal, self.via, self.in_dock = now, signal, via, None
        self.battery = self.battery if battery is None else battery
        if air is None and not any(t is not None for t in tips):
            return False
        if self.trail and now - self.trail[-1][0] < EVERY:
            return False
        self.trail.append([round(now), *(None if v is None else round(v, 1) for v in (air, *tips))])
        while self.trail[0][0] < now - KEEP:
            self.trail.pop(0)
        return True

    def quiet(self, now):
        return now - self.heard > QUIET

    def last(self):
        """The newest reading, without the sensors that say in the meantime that they have none. None if there is no reading."""
        if not self.trail:
            return None
        moment, air, *tips = self.trail[-1]
        return [moment, air, *(None if i in self.facts["missing"] else tip for i, tip in enumerate(tips, 1))]

    def outside(self, since=0):
        """Which sensors stick out of a thin piece: they read like the hot air around it. None while the air is not hot enough to tell."""
        rows = [r for r in self.trail[-12:] if r[0] >= since and r[1] is not None and any(t is not None for t in r[2:6]) and r[1] > min(t for t in r[2:6] if t is not None) + 25]
        return [i for i in (1, 2, 3) if sum(r[2 + i] is not None and r[2 + i] > r[1] - 6 for r in rows) > len(rows) / 2] if len(rows) >= 4 else None

    def coldest(self, since=0, outside=()):
        """Which sensor sits in the middle of the food: the one that was coldest over the last readings."""
        rows = [r for r in self.trail[-12:] if r[0] >= since]
        sums = {}
        for i in {0, 1, 2, 3} - set(outside):
            values = [r[2 + i] for r in rows if r[2 + i] is not None]
            if values:
                sums[i] = sum(values) / len(values)
        return min(sums, key=sums.get) if sums else 0

    def began(self):
        """When the food went into the heat: from there on the air stayed hot. None while it is cold. It is asked for all the time, and with the
        readings of a day it takes long to say, so it is looked for once for each new reading."""
        state = (self.trail[-1][0] if self.trail else None, self.since)
        if self._began[0] != state:
            self._began = state, self._since_when()
        return self._began[1]

    def _since_when(self):
        found = cool = None
        warm = []              # (moment, the middle) of the readings that were looked at
        for row in reversed(self.trail):
            core = min((t for t in row[2:6] if t is not None), default=None)
            if row[0] < self.since or (core is not None and any(core - t >= NEW and at - row[0] <= 180 for at, t in warm[-14:])):
                break
            if core is not None:
                warm.append((row[0], core))
            if row[1] is not None and row[1] >= HOT:
                if cool is not None and cool - row[0] > OPEN * 2:
                    break
                found, cool = row[0], None
            elif cool is None:
                cool = row[0]
                if found is None and self.trail[-1][0] - row[0] < EVERY * 3 and (row[1] or 0) < HOT:
                    return None
        return found

    def seen(self):
        """Whether the food was seen going in. If the first reading was hot already, nobody knows how long it had been in."""
        first = next((r for r in self.trail if r[1] is not None), None)
        return first is None or first[0] < self.since or self.began() != first[0]


    def warming(self, since=0, cold=True):
        """When something began to heat the food through its bottom, as a pan does: the air says little about that, but the sensor nearest to the pan
        rises fast and steadily, and the others follow. None if nothing does. cold: only something that was cold before counts."""
        rows = [(r[0], max(tips)) for r in self.after(max(since, self.since, (self.trail[-1][0] if self.trail else 0) - 1500)) if len(tips := [t for t in r[2:6] if t is not None]) > 1]
        if not rows:
            return None
        i = j = len(rows) - 1
        while i > 0:   # back to where it still rose by less than a degree or two in a minute
            while j > 0 and rows[i][0] - rows[j][0] < 60:
                j -= 1
            if rows[i][1] - rows[j][1] < min(1.5, (rows[i][0] - rows[j][0]) / 40):
                break
            i -= 1
        lasts, by, to = PAN
        (at, most), (began, low) = rows[-1], rows[i]
        if at - began < lasts or most - low < by or most < to or (cold and low >= to):
            return None
        # In something thick the heat is on its way for minutes before a sensor feels it. The air above the pan got a little warmer at once
        before = [(r[0], r[1]) for r in self.after(max(since, self.since, began - 900)) if r[0] <= began and r[1] is not None]
        for at, air in reversed(before):
            if air < min(a for _, a in before) + 6:
                break
            began = at if at >= before[0][0] + 60 else began
        return began

    def goes_in(self):
        """When the food went into the heat, if it did just now and nobody said anything: into hot air, or into a pan."""
        rows = [r for r in self.trail[-60:] if any(t is not None for t in r[2:6])]
        if not rows or rows[-1][1] is None:
            return self.warming()
        at, air, core = rows[-1][0], rows[-1][1], min(t for t in rows[-1][2:6] if t is not None)
        began = self.began()
        if began is None or air < OVEN or at - began < BEGINS:
            return self.warming()
        # What is over does not begin again while the probe is still in the oven: it has to have been somewhere cool since then
        if self.since >= self.trail[0][0] and not any(r[1] is not None and r[1] < HOT for r in self.after(self.since) if r[0] < began):
            return None
        cores = [(r[0], min(t for t in r[2:6] if t is not None)) for r in rows if r[0] >= began]
        bare = any(b - a >= BARELY for i, (t, a) in enumerate(cores) for s, b in cores[i + 1:i + 7] if s - t <= BEGINS)
        return began if core < air - 25 and not bare else None


class Kitchen:
    def __init__(self):
        self.auto = True       # whether a cook starts by itself
        self.usual = None      # the phones that somebody chose last, which are told of one that does
        self.fresh = []        # the probes whose cook has started by itself since somebody asked
        self.probes = {}       # key -> Probe, by their numbers
        self.phones = {}       # key -> name
        self.first = 0        # when the clock ticked first: before that nobody listened, so a probe was not silent
        self.clock = None     # how the house writes a time of day
        self.celsius = False   # what the phones are written in
        self.cooks = {}        # probe key -> cook
        self.past = []         # newest first
        self.before = {}       # probe key -> (number of the last press, the cook before it, the probe's since)
        self.behind = 0        # seconds that everything was moved back, because the clock was set back
        self.news = []         # what happened since somebody asked: (probe key, kind, what is on it, its temperature)

    # ---- the probes ----

    def put(self, key, number, name, color, address):
        """A probe that is there. One that was there already keeps its readings."""
        if probe := self.probes.get(key):
            probe.number, probe.name, probe.color, probe.address = number, name, color, address
        else:
            self.probes[key] = Probe(key, number, name, color, address)
        self.probes = dict(sorted(self.probes.items(), key=lambda p: p[1].number))

    def take(self, key, now):
        """A probe that is no longer there. What was cooked with it stays, also what is on it now."""
        if key in self.cooks:
            self.end(key, now)
        self.before.pop(key, None)
        del self.probes[key]

    # ---- the words for the phones ----

    def here(self, value):
        return (value - 32) / 1.8 if self.celsius else value

    def fahrenheit(self, value):
        return value * 1.8 + 32 if self.celsius else value

    def say(self, value):
        return f"{round(self.here(value))}°"

    def goal(self, value):
        """The temperature of an alert, as it was set: 54.5° stays 54.5°."""
        return f"{round(self.here(value), 1):g}°"

    def more(self, difference):
        return round(difference / 1.8 if self.celsius else difference)

    # ---- what the probes say ----

    def middle(self, cook_or_probe):
        """The number of the sensor in the middle, 0 to 3. During the rest the outside cools first, so then it stays with the one that was it."""
        cook = cook_or_probe if isinstance(cook_or_probe, dict) else self.cooks.get(cook_or_probe.key)
        if not cook:
            return cook_or_probe.coldest(cook_or_probe.since)
        known = cook["spot"] if cook["out"] else cook["middle"]
        return self.probes[cook["probe"]].coldest(cook["began"], cook["outside"]) if known is None else known

    def core(self, cook_or_probe, row=None):
        """The temperature in the middle, now or in a row of before. When its sensor says nothing for a moment, its last value counts."""
        cook = cook_or_probe if isinstance(cook_or_probe, dict) else self.cooks.get(cook_or_probe.key)
        probe = self.probes[cook["probe"]] if cook else cook_or_probe
        if row is None:
            i = 2 + self.middle(cook_or_probe)
            return next((r[i] for r in reversed(probe.trail[-24:]) if r[i] is not None and probe.heard - r[0] <= HOLD), None)
        if cook and cook["out"] and cook["spot"] is not None and row[0] >= cook["out"]:
            return row[2 + cook["spot"]]
        return min((t for i, t in enumerate(row[2:6]) if t is not None and not (cook and i in cook["outside"])), default=None)

    def pulled(self, cook, since):
        """The last reading before the probe left the food, if it did in the last minutes: it is on its way to the temperature of the air."""
        rows, i = self.probes[cook["probe"]].trail[-14:], 2 + self.middle(cook)
        now, air = rows[-1][i], rows[-1][1]
        if now is None:
            return None
        rows = [r for r in rows if r[0] >= max(rows[-1][0] - 180, since) and r[i] is not None]
        most = max(rows, key=lambda r: (r[i], r[0]), default=None)
        return most if most and most[i] - now >= max(PULLED, 0 if air is None else 0.4 * (most[i] - air)) else None

    # ---- what somebody pressed ----

    def start(self, probe, food, alert, phones, by, now, plate=None, thick=None, method=None, heat=None):
        if probe not in self.probes:
            raise Refused("no_probe", "There is no such thermometer")
        cook = self.cooks.get(probe)
        if cook and cook["auto"]:   # it has started by itself, and now somebody says what it is
            self._set(cook, food, alert, phones, plate, thick)
            cook.update(by=by, auto=False, asked=0)
            self.set_method(cook, method, heat, now)
            self.usual = cook["phones"]
            return cook
        if cook:
            raise Refused("busy", "Something is on this thermometer already")
        began = self.probes[probe].began() or self.probes[probe].goes_in()
        cook = deepcopy(BLANK) | {"id": f"{probe}-{int(now)}", "probe": probe, "by": by, "entered": now, "began": began or now, "waits": not began, "seen": self.probes[probe].seen()}
        self._set(cook, food, alert, phones, plate, thick)
        self.set_method(cook, method, heat, now)
        self.usual = cook["phones"]
        self.cooks[probe] = cook
        return cook

    def change(self, probe, now=0, **new):
        """food, alert, plate, phones, thick, method or heat; what is not named stays. alert None takes the target away, and an alert that is named takes the place of
        a plate. So does another food that is never that warm, or always warmer: 125° are no target for a chicken."""
        cook = self.on(probe)
        thick = cook["thick"]
        food, before, plate = new.get("food", cook["food"]), cook["alert"], new.get("plate", None if "alert" in new else cook["plate"])
        aim = before if plate is None else plate
        fits = aim is None or food == cook["food"] or food not in FOODS or (FOODS[food]["span"][0] <= aim <= FOODS[food]["span"][1] and (plate is None or "rise" in FOODS[food]))
        if not fits and "plate" not in new:
            plate = None
        if food != cook["food"]:
            cook["rise"] = None
        self._set(cook, food, new.get("alert", before if fits else None), new.get("phones", cook["phones"]), plate, new.get("thick", cook["thick"]))
        cook["auto"] = False
        if "method" in new or "heat" in new:
            old = self.method(cook)
            method = new.get("method", old["method"])
            self.set_method(cook, method, new.get("heat", old["heat"] if method == old["method"] else None), now)
        if "phones" in new:
            self.usual = cook["phones"]
        if cook["thick"] != thick:
            cook["asked"] = 0
        if cook["alert"] != before:
            cook.update(asked=0, forecast=None, above=0, rang=None, told=[t for t in cook["told"] if t in ("lost", "cold")])
            if not cook["out"]:
                cook["stage"] = "cooking"
        return cook

    def set_method(self, cook, method, heat, now):
        """How it is cooked, and how hot the air is there if somebody knows. The first time it counts from the beginning, later from now on, because
        then somebody has turned it or moved the food. What is corrected within two minutes was a slip. None takes all of it away."""
        known, new = cook["methods"], [method, heat if METHODS.get(method) else None]
        if new == (known[-1][1:] if known else [None, None]):
            return
        if method is None:
            cook["methods"] = []
        elif not known or cook["waits"] or now - max(known[-1][0], cook["set"]) < SLIP:
            at = known[-1][0] if known else 0
            back = len(known) > 1 and known[-2][1:] == new   # nothing was turned after all
            cook["methods"] = [*known[:-1], *([] if back else [[at, *new]])]
            cook["marks"] = [m | {"text": self.say(heat) if new[1] else ""} if (m["kind"], m["at"]) == ("heat", at) else m for m in cook["marks"] if not back or (m["kind"], m["at"]) != ("heat", at)]
        else:
            cook["methods"] = [*known, [round(now), *new]]
            self.mark(cook["probe"], "heat", now, self.say(heat) if new[1] else "")
        cook.update(set=cook["set"] if known else now, asked=0)

    @staticmethod
    def method(cook):
        """How it is cooked now, for the page and for what is kept."""
        _, method, heat = cook["methods"][-1] if cook["methods"] else (0, None, None)
        return {"method": method, "heat": heat}

    def on(self, probe):
        if probe not in self.cooks:
            raise Refused("over", "This cook is already over")
        return self.cooks[probe]

    def press(self, probe, now, do):
        """Does what somebody pressed and remembers how it was before. The answer: the number of the press for undo(), or None if nothing changed,
        like with the second one when two people press at once; and what do() answered."""
        there = self.probes.get(probe)
        old, since = deepcopy(self.cooks.get(probe)), there and there.since
        result = do()
        if self.cooks.get(probe) == old:
            return None, result
        number = max(round(now * 1000), self.before.get(probe, (0,))[0] + 1)
        self.before[probe] = (number, old, since)
        return number, result

    def undo(self, probe, now, number=None):
        last, cook, since = self.before.get(probe, (0, None, None))
        if last and number is not None and last != number:
            raise Refused("changed", "Somebody changed it since")
        if now * 1000 - last > UNDO * 1000:
            raise Refused("too_late", "It is too late to take that back")
        del self.before[probe]
        there, self.probes[probe].since = self.cooks.pop(probe, None), since
        if cook:
            if there and there["id"] == cook["id"]:   # an alert that went out in the meantime is not sent again, and a note stays
                cook.update(told=sorted({*cook["told"], *there["told"]}), marks=[m for m in there["marks"] if m in cook["marks"] or m["kind"] not in ("wrapped", "heat") or m["at"] != round(last / 1000)])
            self.past = [c for c in self.past if c["id"] != cook["id"]]
            self.cooks[probe] = cook

    def mark(self, probe, kind, now, text=""):
        """Something the chef did: a point on the chart."""
        cook = self.on(probe)
        cook["marks"].append({"at": round(now), "kind": kind, "text": text})
        cook["chill"] = None   # somebody is there
        if kind == "heat":   # it was turned up or down on purpose, so what is usual begins anew
            cook.update(usual=None, low=None, told=[t for t in cook["told"] if t not in ("cold", "hot", "weak")])
        if kind == "wrapped" and self.wraps(cook):   # that is what it rang for
            self._aim(cook, self.onward(cook))

    def unmark(self, probe, at):
        cook = self.on(probe)
        cook["marks"] = [m for m in cook["marks"] if m["at"] != at]

    def review(self, cook_id, verdict, note, **more):
        """How it turned out, for the next time. more: aim, the temperature that somebody wants the next time, and food, what it was."""
        for cook in self.past:
            if cook["id"] == cook_id:
                cook.update(verdict=verdict, note=note, **more)

    def _set(self, cook, food, alert, phones, plate=None, thick=None):
        if food not in FOODS:
            raise Refused("no_food", "There is no such food")
        cook["food"], cook["alert"], cook["plate"] = food, None if alert is None else round(alert, 1), None if plate is None else round(plate, 1)   # as fine as the readings
        cook["thick"] = thick if FOODS[food].get("cut") else None
        if plate is not None:
            cook["alert"] = self.out_at(cook)
        cook["phones"] = [p for p in phones if p in self.phones]

    def _aim(self, cook, alert):
        cook.update(alert=alert, plate=None, asked=0, forecast=None, above=0, rang=None, rings=0, stage="cooking", told=[t for t in cook["told"] if t not in ("soon", "reached")])

    def wraps(self, cook):
        """Its target is the temperature at which a slow piece gets wrapped. It is not ready then."""
        mark = dict(FOODS[cook["food"]]["marks"]).get("Wrap")
        return bool(mark and cook["alert"] is not None and round(self.here(cook["alert"])) == round(self.here(mark)))

    def ends(self, probe, kind):
        """Whether a note is more than one: it says that what it rang for is done, and that can be taken back like every other press."""
        cook = self.cooks.get(probe)
        return kind == "wrapped" and bool(cook) and self.wraps(cook)

    def onward(self, cook):
        """The target of a slow piece after the one that it has passed: the usual one, or the next one that is named, or None."""
        food, past = FOODS[cook["food"]], max(self.core(cook) or 0, cook["alert"] or 0) + 1
        if not food.get("slow"):
            return None
        marks = [t for _, t in food["marks"]]
        found = next((t for t in (marks[food["usual"]], *marks) if t > past), None)
        return found and round(self.fahrenheit(round(self.here(found))), 1)

    def asks(self, cook):
        return "Time to wrap" if self.wraps(cook) else "Take it out"

    def loud(self, cook, kind):
        """What rings through silence, like the target does. A fire that dies at night spoils a whole brisket."""
        return kind in ("cold", "silent") and cook["alert"] is not None and bool(FOODS[cook["food"]].get("slow"))

    def corner(self, cook, core):
        """The temperature as it is shown. A target that is not reached does not stand there as if it was."""
        alert, whole = cook["alert"], round(self.here(core))
        return f"{whole - 1}°" if alert is not None and not cook["out"] and core < alert and whole >= round(self.here(alert)) else self.say(core)

    def rise(self, cook):
        """How far the middle will go on rising while it rests: what the forecast says, or what it did the last time, or what is usual."""
        if cook["rise"] is not None:
            return cook["rise"]
        last = next((c for c in self.past if c["food"] == cook["food"] and c["out"] and c["pulled"] is not None and c["peak"] and c["ended"] - c["out"] > 600), None)
        return max(0, last["peak"] - last["pulled"]) if last else FOODS[cook["food"]].get("rise", 0)

    def out_at(self, cook):
        """At what temperature it has to come out to be as it is wanted after resting, in whole degrees of the house."""
        return round(self.fahrenheit(round(self.here(cook["plate"] - min(MOST, self.rise(cook))))), 1)

    def out(self, probe, now, by_itself=False, last=None):
        """last: the last reading before the probe was pulled out of the food, if that is how it ended."""
        cook = self.on(probe)
        if cook["out"]:
            return cook
        cook["spot"] = self.middle(cook)
        cook["pulled"] = last[2 + cook["spot"]] if last else self.core(cook)
        cook["out"], cook["stage"], cook["by_itself"], cook["asked"] = now, "out", by_itself, 0
        cook["peak"], cook["forecast"], cook["bare"] = cook["pulled"], None, last and last[0]
        self.news.append((probe, "out", cook["food"], cook["pulled"]))
        return cook

    def back(self, probe, by_itself=False):
        """It was not out, or it went in again. by_itself: nobody said so, so the next time it may be out by itself too."""
        cook = self.on(probe)
        core, newest = self.core(cook), self.probes[probe].trail[-1][0] if self.probes[probe].trail else 0
        if not by_itself and cook["out"] and newest - cook["out"] > 300:   # else it was only pressed by mistake
            cook["marks"] += [{"at": round(cook["out"]), "kind": "off_heat", "text": ""}, {"at": round(newest), "kind": "on_heat", "text": ""}]
        if core is not None and cook["alert"] is not None and core >= cook["alert"]:   # what it was to reach lies behind it
            cook.update(alert=self.onward(cook), plate=None)
        # The target sounds again, unless it is that warm already and everybody knows
        known = [t for t in cook["told"] if t not in ("soon", "reached", "rested", "back", "keep") or (t in ("soon", "reached") and core is not None and cook["alert"] is not None and core >= cook["alert"])]
        cook.update(out=None, spot=None, stage="cooking", peak=None, pulled=None, crest=None, usual=None, low=None, still=None, asked=0, above=0, cool=None, bare=None, rang=None, rest=None, by_itself=False, told=known if by_itself else [*known, "stay"])
        return cook

    def end(self, probe, now):
        """The cook is over. One that was entered by mistake, or whose probe said nothing, is not remembered."""
        cook = self.on(probe)
        del self.cooks[probe]
        rows = [r for r in self.probes[probe].trail if cook["began"] <= r[0] <= (cook["bare"] or now)]
        self.probes[probe].since = cook["bare"] or now
        if len(rows) < 4 or (not cook["out"] and now - cook["entered"] < 300):
            return None
        middle = [self.core(cook, r) for r in rows]
        if cook["auto"] and max((m for m in middle if m is not None), default=0) - min((m for m in middle if m is not None), default=0) < BARELY:
            return None   # it started by itself, nobody said what it is, and nothing got warm
        gaps = [[a[0] - round(cook["began"]), b[0] - round(cook["began"])] for a, b in zip(rows, rows[1:]) if b[0] - a[0] > GAP]
        done = {k: cook[k] for k in ("id", "probe", "food", "by", "began", "out", "alert", "pulled", "plate")} | self.method(cook)
        of, cut = self.probes[probe], not cook["bare"] and now - rows[-1][0] > GAP   # cut: it fell silent. What came after the last reading, nobody knows
        done.update(number=of.number, name=of.name, color=of.color,   # they stay with the cook when the probe is renamed or gone
                    ended=rows[-1][0] if cut or cook["bare"] else now, cut=cut, seen=cook["seen"], peak=cook["peak"] or max((m for m in middle if m is not None), default=None), spot=cook["spot"], marks=cook["marks"], rest=cook["rest"], gaps=gaps,
                    curve=[[r[0] - round(cook["began"]), *r[1:]] for r in thin(rows, 240)])   # [second, air, tip 1 to 4]
        self.past = [done, *self.past][:PAST]
        return done

    def forget(self, cook_id):
        self.past = [c for c in self.past if c["id"] != cook_id]

    # ---- the forecast ----

    def question(self, cook):
        """What forecast() has to know, or None if there is nothing to ask."""
        if cook["out"] or cook["alert"] is None:
            return None
        rows = [r for r in self.probes[cook["probe"]].trail if r[0] >= cook["began"] and any(t is not None for t in r[2:6])]
        core = self.core(cook)
        if len(rows) < 6 or core is None or core >= cook["alert"]:
            return None
        return {"rows": self._inside(cook, rows), "target": cook["alert"], **self._piece(cook)}

    @staticmethod
    def _inside(cook, rows):
        for i in cook["outside"]:   # they say nothing about the food
            rows = [[*r[:2 + i], None, *r[3 + i:]] for r in rows]
        return rows

    @staticmethod
    def _piece(cook):
        """What is known about the piece itself: how thick it is, how hot the air is, and whether it is in a pan. None: the readings tell, as they do for
        a grill, where it can lie over the fire like in a pan, and when it went from the one into the other."""
        food, methods = FOODS[cook["food"]], cook["methods"]
        ways, heat = {m for _, m, _ in methods}, [[at, hot] for at, _, hot in methods if hot]
        pan = food.get("pan") if not ways or "else" in ways else True if ways == {"pan"} else None if ways & {"pan", "grill"} else False
        return {"thick": cook["thick"] or food.get("thick"), "pan": pan, "slow": bool(food.get("slow")), "heat": heat if len(heat) == len(methods) else []}

    def answer(self, cook, result, now, last):
        """last: the moment of the last reading that was asked about, from which the answer counts."""
        cook["asked"] = now
        if not result:
            cook["forecast"] = None
            return
        (early, likely, late), curve, carry = result
        before = cook["forecast"]
        if before and abs(before["likely"] - last - likely) < 0.35 * max(likely, 300):   # it moves gently, so the clock on the page does not jump
            new = 0.35 if likely > QUICK else 0.7
            early, likely, late = ((1 - new) * (before[word] - last) + new * value for word, value in (("early", early), ("likely", likely), ("late", late)))
        cook["forecast"] = {"at": last, "early": last + early, "likely": last + likely, "late": last + late,
                            "rough": bool((late > 2.3 * max(early, 60) and late - early > 1500) or late - early > max(3600, likely / 4)),   # then one time would promise too much
                            "curve": [[round(last + s), *(round(v, 1) for v in t)] for s, *t in curve[::max(1, len(curve) // 60)]],
                            "rest": self._carry(carry, cook["alert"])}
        near = 0.35 if likely > QUICK else 0.7
        cook["rise"] = carry[1] if cook["rise"] is None else (1 - near) * cook["rise"] + near * carry[1]
        # Near the end it moves only down: one that comes out too late cannot be mended, one that comes out too early goes on cooking
        settled = likely <= min(SETTLED, (last - cook["began"] + likely) / 5)
        if cook["plate"] is not None and cook["stage"] == "cooking" and (then := self.out_at(cook)) != cook["alert"] and (then < cook["alert"] or not settled):
            cook["alert"], cook["above"] = then, 0
        said = cook["said"]
        if not cook["forecast"]["rough"] and (not said or now - said[-1][0] >= 900):   # how the estimate moved
            said.append([round(now), round(last + likely)])

    @staticmethod
    def _carry(carry, base):
        low, likely, high, after = carry
        most = max(base, HOTTEST)
        return {"low": round(min(base + low, most), 1), "likely": round(min(base + likely, most), 1), "high": round(min(base + high, most), 1), "after": round(after)}

    def rest_question(self, cook):
        """What carryover() has to know after it came out: again and again, because the readings tell how the food really cools. Not once it has stopped rising."""
        if not cook["out"] or cook["pulled"] is None or (cook["rest"] is not None and (cook["bare"] or "rested" in cook["told"])):
            return None
        rows = [r for r in self.probes[cook["probe"]].trail if cook["began"] <= r[0] <= (cook["bare"] or r[0]) and any(t is not None for t in r[2:6])]
        return {"rows": self._inside(cook, rows), "out": cook["out"], **self._piece(cook)} if sum(r[0] <= cook["out"] for r in rows) >= 6 else None

    def rest_answer(self, cook, carry):
        cook["rest"] = self._carry(carry, cook["pulled"]) if carry else {}

    def left(self, cook, now):
        """How long it still takes, in words, or None. A range while nobody can say it better."""
        f = cook["forecast"]
        if not f or cook["out"] or cook["stage"] == "reached" or f["likely"] - now < 60:
            return None
        if f["late"] - f["early"] > VAGUE:
            return f"not before {self.clock(900 * (f['early'] // 900))}" if self.clock else f"at least {minutes(f['early'] - now)} left"
        return (f"{minutes(f['early'] - now)} to {minutes(f['late'] - now)}" if f["rough"] else minutes(f["likely"] - now)) + " left"

    def stalled(self, cook, now):
        """A slow cook stands still between about 145 and 180° while the surface sweats."""
        core, probe = self.core(cook), self.probes[cook["probe"]]
        if not FOODS[cook["food"]].get("slow") or cook["out"] or core is None or not 140 <= core <= 182 or self.going(cook, now):
            return False
        if cook["usual"] and any(r[1] is not None and r[1] < cook["usual"] - WELL_BELOW for r in probe.after(max(now - 2700, cook["began"]))):
            return False   # the fire was low: that is what holds it up
        before = [r for r in probe.after(max(now - 2700, cook["began"])) if r[0] <= now - 1500 and any(t is not None for t in r[2:6])]
        air = probe.trail[-1][1]
        return bool(before) and -1.5 < core - min(t for t in before[0][2:6] if t is not None) < 2.5 and (air is None or air > core + 15)   # what falls does not stand still

    def going(self, cook, now):
        """The heat is going: for some minutes the air has been well below what was usual, and it goes on falling or is no longer hot enough. An oven
        that was only turned down stays where it was put. The answer: {since, was}, or None."""
        if cook["out"] or not cook["low"] or now - cook["low"] < GOING:
            return None
        rows = [r for r in self.probes[cook["probe"]].after(now - 900) if r[1] is not None]
        if not rows:
            return None
        air, core = rows[-1][1], self.core(cook)
        needs = max(core or 0, cook["alert"] or 0) + 10
        return {"since": cook["low"], "was": cook["usual"]} if rows[0][1] - air >= 5 or air < needs else None

    def weak(self, cook, now):
        """The air cannot bring it to its target: for half an hour it has been no warmer than that."""
        if cook["out"] or cook["alert"] is None or now - cook["began"] < 1500 + 1800:
            return False
        rows = [r[1] for r in self.probes[cook["probe"]].after(now - 1800) if r[1] is not None]
        return len(rows) > 60 and max(rows) <= cook["alert"]

    def flares(self, cook, now):
        """The fire runs away: for ten minutes the air has been far above what it was all the time before. The answer: what it was, or None."""
        since = max([cook["began"] + 2400, *(m["at"] + 600 for m in cook["marks"] if m["kind"] in ("heat", "on_heat"))])
        lately = [r[1] for r in self.probes[cook["probe"]].after(now - 600) if r[1] is not None]
        before = sorted(r[1] for r in self.probes[cook["probe"]].after(since) if r[1] is not None and r[0] < now - 1800)
        was = before[len(before) // 2] if len(before) >= 40 else None
        return was if was and len(lately) >= 20 and min(lately) >= was + FLARE else None

    def called(self, cook):
        """What the phones call it, so that two of them cannot be mixed up."""
        name, probe = FOODS[cook["food"]]["name"], self.probes[cook["probe"]].name
        if cook["food"] == "other":
            return probe
        return f"{name}, {probe}" if any(c is not cook and c["food"] == cook["food"] for c in self.cooks.values()) else name

    def rests(self, cook, now):
        """What the rest does: "rising", "top" when there was nothing higher for five minutes, or "cooling"."""
        if "rested" in cook["told"]:
            return "cooling"
        return "top" if cook["crest"] and now - cook["crest"][0] > 300 else "rising"

    def rate(self, probe):
        """How many degrees the middle rose in the last 10 minutes, or None while that is not known."""
        rows = probe.after(probe.trail[-1][0] - 660) if probe.trail else []
        if len(rows) < 3 or rows[-1][0] - rows[0][0] < 240:
            return None
        first, last = self.core(probe, rows[0]), self.core(probe, rows[-1])
        return None if first is None or last is None else round((last - first) * 600 / (rows[-1][0] - rows[0][0]), 1)

    # ---- time passes ----

    def tick(self, now):
        """Moves every cook to its stage. The answer is the alerts that are due: (cook, kind, title, message)."""
        due, self.first = self.notice(now) if self.auto else [], self.first or now
        for cook in list(self.cooks.values()):
            probe, name, degrees = self.probes[cook["probe"]], self.called(cook), self.say
            core = self.core(cook)

            def tell(kind, title, message):
                if kind not in cook["told"]:
                    cook["told"].append(kind)
                    due.append((cook, kind, title, message))
                    if kind in ("soon", "reached", "lost"):
                        self.news.append((cook["probe"], kind, cook["food"], core))

            silent = now - max(probe.heard, cook["entered"])
            if not probe.quiet(now):   # heard again, so the next silence is news again
                cook["told"] = [t for t in cook["told"] if t not in ("lost", "silent", "rest")]
            if silent > LOST and not cook["out"] and not probe.docked:   # one in its dock is not lost
                tell("lost", f"{name}: no word from {probe.name}", f"Last heard {minutes(silent)} ago" + (f", at {degrees(core)}." if core else "."))
            if min(silent, now - self.first) > ALONE and self.loud(cook, "silent") and not cook["out"] and not probe.docked:
                air, foil = probe.trail[-1][1] if probe.trail else None, any(m["kind"] == "wrapped" for m in cook["marks"])
                last = ", ".join(t for t in (core is not None and f"it was at {degrees(core)}", air is not None and f"the air at {degrees(air)}") if t)
                tell("silent", f"{name}: not heard for {minutes(silent)}", (f"{last[0].upper()}{last[1:]}. " if last else "") + "Check the probe and the heat." + (" Foil over its end holds the signal back." if foil else ""))
            if cook["chill"] and not probe.quiet(now):
                since, times = cook["chill"]
                air = [r[1] for r in probe.after(since) if r[1] is not None]
                if cook["out"] or not (self.going(cook, now) or cook["cool"]) or (air and air[-1] >= min(air) + 15):
                    cook["chill"] = None
                elif (again := sum(now - since >= wait for wait in RINGS)) > times:
                    cook["chill"] = [since, again]
                    due.append((cook, "cold", f"{name}: still losing heat", f"The air around it is at {degrees(air[-1])}. Check the heat." if air else "Check the heat."))
            if core is not None and not probe.quiet(now):
                if cook["out"]:
                    self._rest(cook, probe, core, name, now, tell)
                else:
                    self._watch(cook, probe, core, probe.trail[-1][1], name, now, tell)
            if cook["rang"] and cook["stage"] == "reached" and not cook["cool"] and (again := sum(now - cook["rang"] >= wait for wait in RINGS)) > cook["rings"]:
                cook["rings"] = again   # it is not news, so the automations do not hear of it
                due.append((cook, "reached", name if core is None else f"{name} {degrees(core)}", f"{self.asks(cook)}. It reached {self.goal(cook['alert'])} {minutes(now - cook['rang'])} ago."))
            if cook["out"] and silent > LOST and not cook["bare"] and not probe.docked:
                tell("rest", f"{name}: the rest is not recorded", f"{probe.name} was last heard {minutes(silent)} ago" + (f", at {degrees(core)}." if core else ".") + " It may be out of reach.")
            if cook["auto"] and probe.docked:   # nobody has said what it is, and the probe is put away
                self.end(cook["probe"], now)
            elif (cook["out"] and now - cook["out"] > REST) or (cook["bare"] and now - cook["bare"] > BARE) or silent > FORGET:
                self.end(cook["probe"], now)
        return due

    def notice(self, now):
        """Starts a cook when a probe goes into the heat and nobody has said anything. A piece that rests on the counter with the probe in it, before it
        is cooked, starts nothing."""
        due = []
        for key, probe in self.probes.items():
            if key in self.cooks or probe.docked or probe.quiet(now) or not (began := probe.goes_in()):
                continue
            cook = self.cooks[key] = deepcopy(BLANK) | {"id": f"{key}-{int(now)}", "probe": key, "by": "", "entered": now, "began": began, "seen": probe.seen(), "auto": True}
            self._set(cook, "other", None, list(self.phones) if self.usual is None else self.usual)
            self.fresh.append(key)
            due.append((cook, "began", f"{probe.name} is in the heat", "It is being recorded. What are you cooking?"))
        return due

    def _again(self, cook, probe):
        """When something that came out went back into the heat, or None. It has to have been out: somebody may say so before they open the oven."""
        limit, rows = AGAIN[not cook["by_itself"]], [r for r in probe.after(cook["out"]) if r[1] is not None]
        hot = None
        for row in reversed(rows):
            if row[1] < limit:
                break
            hot = row[0]
        core = self.core(cook)
        if hot and rows[-1][0] - hot >= BEGINS and hot != rows[0][0] and rows[-1][1] > core + 25:
            return hot
        return probe.warming(cook["out"] + 120, cold=False)

    def _rest(self, cook, probe, core, name, now, tell):
        """The highest temperature after it came out, and whether the probe is still in the food."""
        if cook["bare"]:
            before = next((r for r in probe.trail if r[0] >= cook["bare"]), None)
            if before is None or core < self.core(cook, before) - 4:
                return
            cook["bare"] = None   # it went in again
        if at := self._again(cook, probe):
            left, before = cook["out"], cook["alert"]
            self.back(cook["probe"], by_itself=True)
            if cook["alert"] != before:   # what it was to reach lies behind it, and somebody has to know what comes now
                tell("back", f"{name} is back in the heat", f"Now it rings at {self.goal(cook['alert'])}." if cook["alert"] is not None else "It has no target now, so nothing rings. Set one on the page.")
            cook["marks"] += [{"at": round(left), "kind": "off_heat", "text": ""}, {"at": round(at), "kind": "on_heat", "text": ""}]
            return
        cook["peak"] = max(cook["peak"] or core, core)
        if cook["crest"] is None or core > cook["crest"][1] + 0.2:
            cook["crest"] = [probe.trail[-1][0], core]
        if row := self.pulled(cook, cook["out"]):
            cook["bare"] = row[0]
            return
        # It cools for a minute already. A probe that was just pulled out would have fallen further by then
        minute = [r[2 + cook["spot"]] for r in probe.trail[-14:] if r[0] >= max(probe.trail[-1][0] - 75, cook["out"])]
        if len(minute) >= 4 and all(t is not None and t <= cook["peak"] - RESTED for t in minute) and "rested" not in cook["told"]:
            tell("rested", f"{name} {self.say(cook['peak'])}", f"It has stopped rising, {minutes(now - cook['out'])} after it came out.")
            self.news.append((cook["probe"], "rested", cook["food"], cook["peak"]))
        if FOODS[cook["food"]].get("slow") and cook["peak"] > KEEPS + 5 and core <= KEEPS:
            tell("keep", f"{name} {self.say(core)}", f"Slice it soon, or keep it above {self.goal(140)}.")

    def _watch(self, cook, probe, core, air, name, now, tell):
        degrees, slow = self.say, FOODS[cook["food"]].get("slow")

        def chilled(title, message):
            if "cold" not in cook["told"] and self.loud(cook, "cold"):
                cook["chill"] = [now, 0]
            tell("cold", title, message)

        newest, alert = probe.trail[-1][0], cook["alert"]
        if cook["waits"] and (began := probe.goes_in()) and began > cook["began"] - EVERY:   # it was named while it still lay on the counter
            cook.update(began=began, waits=False, asked=0)
        if (row := self.pulled(cook, cook["began"])) and row[2 + self.middle(cook)] >= WARM and (air is None or air < row[2 + self.middle(cook)]):
            self.out(cook["probe"], row[0], by_itself=True, last=row)   # pulled out and nobody pressed anything
            return
        if air is not None and air >= HOT and air > core:   # only the heat shows which sensor is which
            if (out := probe.outside(cook["began"])) is not None:
                cook["outside"] = out
            cook["middle"] = probe.coldest(cook["began"], cook["outside"])
        if alert is not None:
            said = probe.trail[-1][2 + self.middle(cook)] is not None   # a value that only stands in does not sound an alarm
            cook["above"] = (cook["above"] or newest) if core >= alert and said else cook["above"] if core >= alert else 0
            left = cook["forecast"]["likely"] - now if cook["forecast"] and not cook["forecast"]["rough"] else None
            if cook["stage"] != "reached" and said and cook["above"] and newest > cook["above"]:   # two readings in a row
                cook["stage"] = "reached"
                if "reached" not in cook["told"]:
                    cook["rang"], cook["rings"] = now, 0
                tell("reached", f"{name} {degrees(core)}", f"{self.asks(cook)}. It reached {self.goal(alert)}.")
            elif cook["stage"] == "cooking" and core < alert and (core >= alert - (1 if slow else NEAR) or (left is not None and left <= SOON and core >= alert - 25)):   # a slow cook needs most of an hour for the last degrees
                cook["stage"] = "soon"
                tell("soon", f"{name} {degrees(core)}", f"{self.goal(alert)} in about {minutes(left)}." if left and left > 60 else f"Almost {self.goal(alert)}.")
        # The air of the last half hour, once it had time to settle, is what is usual. Well below that the heat may be going
        half = sorted(r[1] for r in probe.after(now - 1800) if r[1] is not None) if newest - cook["began"] >= 2400 else []
        if half:
            cook["usual"] = max(cook["usual"] or 0, half[len(half) // 2])
        cook["low"] = (cook["low"] or newest) if cook["usual"] and air is not None and air < cook["usual"] - WELL_BELOW else cook["low"] if air is None else None
        if slow and air is not None and air < HOLDS and cook["low"] and newest - cook["low"] >= GOING * 1.5 and self.going(cook, now) and core < (alert or HOLDS):
            chilled(f"{name}: losing heat", f"The air around it fell from {degrees(cook['usual'])} to {degrees(air)}, and it is at {degrees(core)}. Check the heat.")
        lately = [r[1] for r in probe.after(now - 600) if r[1] is not None]
        if {"cold", "hot"} & {*cook["told"]} and len(lately) >= 20:   # it is as it was for ten minutes, so the next time is news again
            if min(lately) >= (cook["usual"] - WELL_BELOW if cook["usual"] else 140):
                cook["told"] = [t for t in cook["told"] if t != "cold"]
            if cook["usual"] and max(lately) < cook["usual"] - WELL_BELOW / 2:
                cook["told"] = [t for t in cook["told"] if t != "hot"]
        if slow and air is not None and "hot" not in cook["told"] and (was := self.flares(cook, now)):
            tell("hot", f"{name}: getting too hot", f"The air around it is at {degrees(air)}, it was {degrees(was)}. Check the heat.")
        if slow and self.weak(cook, now) and "cold" not in cook["told"]:
            tell("weak", f"{name}: not hot enough", f"The air around it is at {degrees(air)}, no warmer than its target. Check the heat." if air is not None else "Check the heat.")
        cook["still"] = (cook["still"] or max(cook["began"], newest - 1800)) if self.stalled(cook, now) else None
        # The air around it: far cooler than a moment ago
        recent = [r[1] for r in probe.after(max(now - 2400, cook["began"])) if r[1] is not None]
        hottest = max(recent, default=0)
        cool = air is not None and hottest > 140 and air < 80 + (hottest - 80) * 0.6
        if cook["cool"] and not cool and air is not None and newest - cook["cool"] > 300:   # basted, turned, or carried to another heat. A shorter one shows in the air
            cook["marks"] += [{"at": round(cook["cool"]), "kind": "off_heat", "text": ""}, {"at": newest, "kind": "on_heat", "text": ""}]
        cook["cool"] = (cook["cool"] or newest) if cool else None
        if cook["cool"] and newest - cook["cool"] >= OPEN:
            if alert is not None and core >= alert - 8 and "stay" not in cook["told"]:
                self._left(cook, probe)
            elif newest - cook["cool"] >= OPEN * 3 and air < 120 and alert is None and not slow and core >= COOKED and "stay" not in cook["told"]:   # it rests since it left the heat
                self._left(cook, probe)
            elif newest - cook["cool"] >= OPEN * 3 and air < 120:
                chilled(f"{name}: the heat is gone", f"The air around it fell to {degrees(air)}, and it is at {degrees(core)}.")

    def _left(self, cook, probe):
        """It is out, and only the air told, minutes later. It left the heat with the last reading before the air began to fall."""
        rows = [r for r in probe.after(max(cook["cool"] - 600, cook["began"])) if r[1] is not None and self.core(cook, r) is not None]
        before = [r for r in rows if r[0] <= cook["cool"]]
        if not before:   # no reading with both, so nobody knows it better
            self.out(cook["probe"], cook["cool"], by_itself=True)
            return
        high = max(r[1] for r in before)
        row = next(r for r in reversed(before) if r[1] >= high - 0.1 * (high - ROOM))
        after = [self.core(cook, r) for r in rows if r[0] >= row[0]]
        self.out(cook["probe"], row[0], by_itself=True)
        cook["pulled"], cook["peak"] = after[0], max(after)

    # ---- what the page shows ----

    def view(self, now):
        probes = []
        for p in self.probes.values():
            row = p.last()
            probes.append({"key": p.key, "number": p.number, "name": p.name, "color": p.color, **p.facts, "heard": round(p.heard) or None, "quiet": p.quiet(now), "docked": p.docked, "dock_seen": p.docked and p.in_dock and now - p.in_dock > QUIET and round(p.in_dock) or None, "battery": p.battery,
                           "signal": p.signal, "via": p.via, "air": row and row[1], "tips": row[2:6] if row else [None] * 4, "core": self.core(p), "middle": self.middle(p), "rate": self.rate(p), "began": p.began(), "seen": p.seen()})
        cooks = {}
        for key, c in self.cooks.items():
            cooks[key] = {k: c[k] for k in ("id", "probe", "food", "by", "began", "entered", "stage", "out", "pulled", "peak", "alert", "plate", "thick", "phones", "forecast")}
            cooks[key].update(self.method(c))
            cooks[key].update(rise=round(self.rise(c), 1), worked_out=c["rise"] is not None, wraps=self.wraps(c), onward=self.onward(c), spot=c["spot"], outside=c["outside"], bare=c["bare"], marks=c["marks"], rest=c["rest"], said=c["said"], stalled=self.stalled(c, now), still=c["still"], going=self.going(c, now), by_itself=c["by_itself"], seen=c["seen"], auto=c["auto"], waits=c["waits"])
        return {"probes": probes, "cooks": cooks, "time": now}

    def trail(self, key, points=1200):
        """A probe's readings for the chart: those of its cook, or of the last hours. Old ones are thinned out."""
        rows = self.probes[key].trail
        cook = self.cooks.get(key)
        since = cook["began"] - 300 if cook else (rows[-1][0] - 4 * 3600 if rows else 0)
        return thin([r for r in rows if r[0] >= since], points)

    # ---- over a restart ----

    def dump(self):
        return {"probes": {p.key: {"trail": p.trail, "heard": p.heard, "battery": p.battery, "facts": p.facts, "since": p.since, "in_dock": p.in_dock} for p in self.probes.values()},
                "cooks": self.cooks, "past": self.past, "usual": self.usual}

    def load(self, data, now):
        """What dump() said. All of it or, with an error, nothing."""
        probes, cooks, past = {}, {}, []
        for key, saved in data["probes"].items():
            if key in self.probes:
                for row in saved["trail"]:
                    if len(row) != 6 or not all(v is None or isinstance(v, (int, float)) for v in row) or row[0] is None:
                        raise ValueError("A reading is not one")
                probes[key] = saved["trail"], float(saved["heard"]), saved["battery"], FACTS | saved.get("facts", {}), float(saved.get("since", 0)), saved.get("in_dock") and float(saved["in_dock"])
        for key, cook in data["cooks"].items():
            if key in self.probes and cook["food"] in FOODS:
                cooks[key] = deepcopy(BLANK) | cook
                cooks[key]["phones"] = [p for p in cook["phones"] if p in self.phones]
                float(cook["began"]), float(cook["entered"]), cook["id"], list(cook["told"]), [(float(at), str(how), hot and float(hot)) for at, how, hot in cooks[key]["methods"]]
        for cook in data["past"]:
            if cook["food"] in FOODS:
                float(cook["began"]), float(cook["ended"]), cook["id"], len(cook["curve"])
                past.append({"number": None, "name": None, "color": None, "cut": False, "seen": True} | cook)
        for key, (trail, heard, battery, facts, since, in_dock) in probes.items():
            probe = self.probes[key]
            probe.trail, probe.heard, probe.battery, probe.facts, probe.since, probe.in_dock = trail, heard, battery, facts, since, in_dock
        self.cooks, self.past, self.usual = cooks, past, data.get("usual")
        newest = max((p.heard for p in self.probes.values()), default=0)
        if newest > now + 60:   # the clock is behind, as on a small computer that has just started
            self.shift(now - newest)

    def shift(self, by):
        """The clock was set back: what was measured goes back with it, or the time of a cook would stand still until the clock is there again.
        When it is set right after that, it all goes ahead again, but not further than it went back."""
        self.behind = max(0, self.behind - by)
        def moved(moment):
            return moment and moment + by
        for probe in self.probes.values():
            probe.heard, probe.since, probe.in_dock = moved(probe.heard), moved(probe.since), moved(probe.in_dock)
            for row in probe.trail:
                row[0] = round(row[0] + by)
        for cook in self.cooks.values():
            for word in ("entered", "began", "out", "asked", "above", "cool", "bare", "rang", "low", "still", "set"):
                cook[word] = moved(cook[word])
            for turn in cook["methods"]:
                turn[0] = moved(turn[0])
            if cook["chill"]:
                cook["chill"][0] = moved(cook["chill"][0])
            if cook["crest"]:
                cook["crest"][0] = moved(cook["crest"][0])
            for mark in cook["marks"]:
                mark["at"] = round(mark["at"] + by)
            cook["said"] = [[round(at + by), round(ready + by)] for at, ready in cook["said"]]
            if f := cook["forecast"]:
                f.update({word: f[word] + by for word in ("at", "early", "likely", "late")}, curve=[[round(at + by), *rest] for at, *rest in f["curve"]])
        self.first = moved(self.first)
        self.before = {}   # a press of before cannot be taken back any more


def by_address(data):
    """Stored data of version 1, from before this was published: a probe had a name of its own there instead of its address, and a cook that
    is over did not say which probe it was."""
    keys = {name: key_of(p["address"]) for name, p in data["probes"].items() if p.get("address")}

    def of(cook):
        return cook | {"probe": keys[cook["probe"]]}
    return {"probes": {keys[name]: p for name, p in data["probes"].items() if name in keys},
            "cooks": {keys[name]: of(c) for name, c in data["cooks"].items() if name in keys},
            "past": [of(c) for c in data["past"] if c["probe"] in keys]}


def key_of(address):
    return address.replace(":", "").lower()
