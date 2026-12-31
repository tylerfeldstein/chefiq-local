"""The page and the card in a browser, with simulated food instead of thermometers and without Home Assistant. It uses the real page and the real
kitchen; what only Home Assistant can do (Bluetooth, phones, settings) is imitated here and remembers what is pressed until the page is loaded again.

    uv run --no-project --python 3.14 --with numpy --with aiohttp python dev/preview.py

Then open http://localhost:8377/cook?at=60: a roast 60 minutes into its cook. PORT in the environment changes the port. The page loads itself again when
one of its files is saved, and the keys in the corner jump ahead in time. Other parts of the address, in any combination:

  what is cooking   at=60 minutes in, food=salmon, oven=225 (°F), alert=125 (°F), cook=0 hot but nobody said what it is, out=5 minutes since it came out, later=20 minutes
                    ahead, marks=1 notes of the chef, past=1 earlier cooks, probes=4 so many thermometers with food (1 to 9), idle=1 nothing in use
  the thermometer   sensors=1 or 3, missing=2 a sensor without a reading, quiet=6 silent for 6 minutes, docked=1 the first in its dock, docked=all put away hours ago, color=2f7fd6
  the house         units=C, lang=de, clock=24, notadmin=1, nobody=1 no thermometer yet (begins the first run), radio=none or off, seek=none nothing is heard,
                    hand=1 one tip gets warm, phones=none, chosen or gone, station=on, lost or unused, stations=none no base station nearby,
                    pair=done, no_window, refused, too_weak, no_slot, cannot_pair or known, and press=4 seconds until somebody presses its button,
                    long=1 names as long as they can be
  trouble           drop=5 the connection breaks after 5 seconds and is back 15 seconds later, away=5 the same for the integration, refuse=1 every command fails
  the window        narrow=1, safe=1 the edges of an iPhone, whole=1 with them left to the page, still=1 does not load itself again, clean=1 without the keys

The screens are at /cook/thermometers, /cook/add, /cook/station, /cook/phones, /cook/reach and /cook/settings. /card shows the card (theme=light or dark).
"""

import asyncio
import json
import os
from pathlib import Path
import sys
import time

from aiohttp import web

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests/unit"))
from alone import foods, forecast, kitchen, oven   # noqa: E402

FILES = ROOT / "custom_components/chefiq_local/frontend"
COLORS = ["#2b2b2b", "#f2c230", "#2f7fd6", "#e8632c", "#3fa66a", "#b05fc4", "#e9e4d8", "#1fb5b0", "#8a5a34"]
OVENS = {"steak": 450, "brisket": 250, "pulled-pork": 250, "chicken": 425, "salmon": 400, "bread": 375}
SIZES = {"beef-roast": (6, 1.4, 22, 5), "steak": (1.9, 0.3, 26, 1), "salmon": (1.6, 0.2, 28, 1), "chicken": (4.3, 1.6, 28, 2), "turkey": (7.5, 1.6, 22, 5), "bread": (4.5, 1, 26, 2),
         "pulled-pork": (7, 1.4, 18, 16), "brisket": (5, 0.6, 18, 14), "ground": (3.2, 1, 26, 2), "ham": (6, 1.4, 20, 4), "lamb": (5, 1.4, 22, 3), "pork-loin": (4.5, 1.1, 22, 3)}
OTHERS = ["chicken", "salmon", "lamb", "ham", "turkey", "pork-loin", "steak", "bread"]
PHONES = [{"key": "a", "name": "Alex's iPhone", "user": "Alex", "platform": "ios"}, {"key": "b", "name": "Pixel", "user": "Sam", "platform": "android"}, {"key": "c", "name": "Old phone", "user": None, "platform": "ios"}]
PLACE, STATION = "C0:FF:EE:00:00:%02X", {"address": "C0:FF:EE:00:01:00", "name": "iQ Sense 100"}
ADMIN = ("seek", "probe/", "phones", "settings", "station/")


ahead = 0.0   # how far dev/moving.mjs has let the clock run


def clock():
    return time.time() + ahead


def key_of(address):
    return address.lower().replace(":", "")


class Room:
    """A kitchen of its own for every page that is open."""

    def __init__(self, query):
        self.query, self.k, self.listeners, self.seekers = query, kitchen.Kitchen(), {}, {}
        now = self.opened = clock()
        self.sims, self.quiet, self.away = {}, now - float(query["quiet"]) * 60 if "quiet" in query else None, False
        self.k.auto = query.get("auto") == "on"   # most of what is looked at here is a probe that nobody has said anything about
        self.title, self.sidebar, self.version = "Cook", True, "1.0.0"
        self.station = None if query.get("station", "none") == "none" else {"name": "Oven", "use": query["station"] != "unused", "connected": query["station"] == "on"}
        if self.station and "long" in query:
            self.station["name"] = "The iQ Sense in the outdoor kitchen, left"
        self.phones = {"none": [], "gone": ["a", "c"], "chosen": ["a", "b"]}.get(query.get("phones", "chosen" if "nobody" not in query else ""), [])
        self.k.celsius = query.get("units") == "C"
        self.tell_kitchen()
        count = 0 if "nobody" in query else max(1, min(9, int(query.get("probes", 2 if "yellow" in query or "idle" in query else 1))))
        for n in range(1, count + 1):
            self.k.put(key_of(PLACE % n), n, f"Thermometer for the big smoker, no. {n}" if "long" in query else f"Probe {n}", "#" + query["color"] if "color" in query and n == 1 else COLORS[n - 1], PLACE % n)
            facts = self.k.probes[key_of(PLACE % n)].facts
            facts.update(model="CQ60", protocol={1: "2.1.0", 3: "4.0.0"}.get(self.sensors, "5.0.0"), sensors=self.sensors, chip=88.0)
        if not count or "idle" in query:
            for i, probe in enumerate(self.k.probes.values()):
                probe.heard, probe.battery = (now - 86400 * 2, 64) if i == 0 else (0, None)
            self.earlier()
            return
        at = float(query.get("at", 60)) * 60
        for i, key in enumerate(list(self.k.probes)):
            self.put(key, query.get("food", "beef-roast") if i == 0 else OTHERS[i - 1], now - at * (1 if i == 0 else 0.55 if i == 1 else 0.3 + 0.08 * i))
        for i, (key, (rows, base, name)) in enumerate(self.sims.items()):
            self.feed(key, now - 61)
            if query.get("cook") != "0":
                wanted = float(query["alert"]) if "alert" in query and i == 0 else 165 if i == 1 and "yellow" not in query else None
                self.k.start(key, name, wanted, ["a"], "Alex", now - 1)["entered"] = base
        first = next(iter(self.sims))
        if "marks" in query and first in self.k.cooks:
            for ago, kind in ((30, "basted"), (12, "turned")):
                self.k.mark(first, kind, now - ago * 60)
        for back in (60, 0):   # two readings in a row, as the target wants them
            for key in self.sims:
                self.feed(key, now - back - 1)
            self.step(now - back)
        if "later" in query:
            self.jump(float(query["later"]) * 60)
        if "out" in query:
            self.jump(1)
            self.do("out", {"probe": first})
            self.jump(float(query["out"]) * 60)
        if "missing" in query:
            self.k.probes[first].facts["missing"] = [int(n) for n in query["missing"].split(",")]
        self.earlier()

    @property
    def sensors(self):
        return int(self.query.get("sensors", 4))

    def earlier(self):
        now, past = clock(), [("beef-roast", 134, 11160), ("salmon", 127, 1080), ("chicken", 168, 3420)] if "past" in self.query else []
        for i, (name, peak, long) in enumerate(past):
            days = (i + 1) * 6 * 86400
            curve = [[round(long * j / 40), 200, *([round(40 + (peak - 40 + s) * (j / 40) ** (1.5 - s / 60), 1) for s in (0, 4, 12, 25)][:self.sensors] + [None] * 4)[:4]] for j in range(41)]
            self.k.past.append({"id": f"p{i}", "probe": key_of(PLACE % 1), "number": 1, "name": "Probe 1", "color": COLORS[0], "food": name, "by": "Alex", "began": now - days, "out": now - days + long, "ended": now - days + long + 900, "alert": 125 if i == 0 else None,
                                "spot": 0, "marks": [{"at": now - days + long * 0.6, "kind": "basted", "text": ""}, {"at": now - days + long * 0.8, "kind": "other", "text": "Foil on; 2 \"layers\""}], "rest": None, "gaps": [], "cut": False, "seen": True,
                                **({"verdict": "right", "note": "Two hours of rest"} if i == 0 else {}), "pulled": peak - 6, "peak": peak, "curve": curve})

    def put(self, key, food, base, **moved):
        """moved: out, the second it came out and began to rest, or door, the time it was out before it went in again."""
        size, shape, h, hours = SIZES.get(food, (5, 1.4, 22, 4))
        if "out" in moved:
            hours = max(hours, moved["out"] / 3600 + 2)
        heat = float(self.query["oven"]) if "oven" in self.query and key == next(iter(self.k.probes)) else OVENS.get(food, 325)
        rows = oven.cook(size, heat, geometry=shape, h=h, hours=hours, **moved)
        before = [(t, *rows[0][1:5], 72) for t in range(-150, 0, 30)]   # it was in the food before the food went in
        self.sims[key] = (before + list(rows), base, food)

    def feed(self, key, now):
        rows, base, _ = self.sims[key]
        probe = self.k.probes[key]
        for t, a, b, c, d, air in rows:
            if probe.heard < base + t <= min(now, self.quiet or now):
                probe.hear(base + t, air, ([a, b, c, d][:self.sensors] + [None] * 4)[:4], 84, -72, "Kitchen")
                probe.facts["food"] = a

    def step(self, now, ask=True):
        for cook in list(self.k.cooks.values()):
            if ask and now - cook["asked"] > 20:
                q = self.k.question(cook)
                last = q["rows"][-1][0] if q else now
                self.k.answer(cook, forecast.forecast(**q) if q else None, now, last)
                if rest := self.k.rest_question(cook):
                    self.k.rest_answer(cook, forecast.carryover(**rest))
        self.k.tick(now)

    def jump(self, seconds):
        """Everything that was moves back, and what happens in between is played."""
        for probe in self.k.probes.values():
            probe.heard -= seconds
            for row in probe.trail:
                row[0] -= seconds
        for cook in self.k.cooks.values():
            for word in ("began", "entered", "out", "asked", "above", "cool", "bare", "rang", "low", "still"):
                if cook.get(word):
                    cook[word] -= seconds
            cook["forecast"], cook["said"] = None, [[at - seconds, then - seconds] for at, then in cook["said"]]
            cook["crest"] = cook["crest"] and [cook["crest"][0] - seconds, cook["crest"][1]]
            cook["marks"] = [{**m, "at": round(m["at"] - seconds)} for m in cook["marks"]]
        self.sims = {k: (rows, base - seconds, food) for k, (rows, base, food) in self.sims.items()}
        end = clock()
        for at in range(int(end - seconds), int(end) + 1, 30):
            for key in self.sims:
                self.feed(key, at)
            self.step(at, end - at < 61 or (end - at) % 300 < 30)   # the forecast every five minutes is enough here, and the page opens at once

    def on(self, seconds):
        """The clock itself goes on, for all pages, and what happens in between is played. jump() would move the curves back instead."""
        global ahead
        begin = clock()
        ahead += seconds
        for at in (*range(int(begin) + 30, int(begin + seconds), 30), begin + seconds):
            for key in self.sims:
                self.feed(key, at)
            self.step(at)

    # ---- what the page is told ----

    def tell_kitchen(self):
        self.k.phones = {p["key"]: p["name"] for p in PHONES if p["key"] in self.phones}

    def tell(self, message, to=None):
        for listener in to or self.listeners.values():
            listener(message)

    @property
    def admin(self):
        return "notadmin" not in self.query

    def all(self, to=None):
        self.tell({"type": "menu", "foods": foods.menu(), "methods": foods.METHODS, "phones": [{"key": k, "name": n} for k, n in self.k.phones.items()], "mine": "a" if "a" in self.phones else None, "units": self.query.get("units", "F"), "manage": self.admin,
                   "version": self.version, "page": "cook", "title": self.title, "sidebar": self.sidebar, "auto": self.k.auto}, to)
        self.tell({"type": "past", "past": self.k.past}, to)
        for key in self.k.probes:
            self.tell({"type": "trail", "probe": key, "rows": self.k.trail(key)}, to)
        self.now(to)

    def now(self, to=None):
        now = clock()
        view, linked = self.k.view(now), self.station and self.station["use"] and self.station["connected"]
        for i, p in enumerate(view["probes"]):
            there = not p["quiet"]
            p["docked"] = i == 0 or self.query["docked"] == "all" if "docked" in self.query else None if not there else False
            p["reach"] = [] if not there or p["docked"] else [*([{"name": self.station["name"], "signal": -48 - 6 * i, "age": 2, "kind": "station"}] if linked else []), {"name": "Kitchen", "signal": -72 - 5 * i, "age": 3, "kind": "proxy"}, *([{"name": "Home Assistant", "signal": -91, "age": 6, "kind": "adapter"}] if i == 0 else [])]
            if p["reach"]:
                p.update(via=p["reach"][0]["name"], signal=p["reach"][0]["signal"])
            if self.query.get("docked") == "all":
                p["dock_seen"] = now - 9000
            if p["docked"]:
                p.update(battery=100, via=self.station["name"] if linked else None)
            if self.admin:
                p["address"] = self.k.probes[p["key"]].address
        stations = [{"key": key_of(STATION["address"]), "name": self.station["name"], "use": self.station["use"], "connected": linked, "heard": now - (3 if linked else 1500), "signal": -80 if linked else None, "via": "Home Assistant" if linked else None,
                     "probes": [p["key"] for p in view["probes"] if not p["quiet"]] if linked else [], **({"address": STATION["address"]} if self.admin else {})}] if self.station else []
        self.tell({"type": "now", **view, "stations": stations}, to)

    def heard(self):
        """What a page that adds a thermometer is told."""
        age, problem = clock() - self.opened, self.query.get("radio")
        if problem or "none" == self.query.get("seek"):
            return []
        found = []
        for n in range(1, 4):
            key, warm = key_of(PLACE % n), max(0, min(24, (age - 6) * 1.1)) if n == 2 and "hand" in self.query else 0
            if self.sims.get(key):
                probe = self.k.probes[key]
                tips, air = (probe.last() or [0, None, None, None, None, None])[2:], probe.last() and probe.last()[1]
            else:
                tips, air = [round(71.2 + n * 0.6 + warm + (age * n % 0.4), 1), *([round(71 + warm / 2, 1)] * 3)], 71.6
            found.append({"address": PLACE % n, "model": "CQ60", "protocol": "5.0.0", "suggests": {"number": n, "name": f"Probe {n}"} if age > 3 + n else None, "tips": tips, "air": air, "signal": -60 - 9 * n, "via": "Kitchen", "age": 1, "docked": False, "key": key if key in self.k.probes else None})
        if self.station and self.station["use"] and self.station["connected"]:   # one that only the base station knows, and that lies in its dock
            found.append({"address": PLACE % 4, "model": None, "protocol": None, "suggests": {"number": 4, "name": "Probe 4"}, "tips": [None] * 4, "air": None, "signal": None, "via": self.station["name"], "age": 9, "docked": True, "key": key_of(PLACE % 4) if key_of(PLACE % 4) in self.k.probes else None})
        return found

    def radio(self):
        problem = self.query.get("radio")
        receivers = [] if problem == "none" else [{"name": "Kitchen", "kind": "proxy", "active": problem != "off"}, {"name": "Home Assistant", "kind": "adapter", "active": False if problem == "off" else "idle" not in self.query}]
        near = problem or self.query.get("stations") == "none" or (self.station and self.station["use"] and self.station["connected"])   # while it is connected it says nothing
        return {"type": "radio", "receivers": receivers, "problem": problem, "stations": [] if near else [{**STATION, "signal": -74, "via": "Kitchen", "age": 4, "pairing": False, "key": key_of(STATION["address"]) if self.station else None}]}

    def seek(self, to=None):
        self.tell(self.radio(), to or self.seekers.values())
        self.tell({"type": "heard", "list": self.heard()}, to or self.seekers.values())

    async def pair(self, say):
        end, left = self.query.get("pair", "done"), 120
        if end != "known":
            for _ in range(int(self.query.get("press", 4 if end != "no_window" else 6))):
                say({"type": "pairing", "step": "waiting", "left": left})
                left -= 1
                await asyncio.sleep(1)
            if end != "no_window":
                say({"type": "pairing", "step": "connecting"})
                await asyncio.sleep(2)
        if end == "done":
            self.station = {"name": STATION["name"], "use": True, "connected": True}
            self.now()
            self.seek()
        say({"type": "pairing", "step": "done"} if end == "done" else {"type": "pairing", "step": "failed", "code": end})

    # ---- what somebody presses ----

    def do(self, what, m):
        k, now, number = self.k, clock(), None
        if "refuse" in self.query and what not in ("jump", "on"):
            raise kitchen.Refused("not_loaded", "It is not running")
        if self.away:
            raise kitchen.Refused("not_loaded", "It is not running")
        if what.startswith(ADMIN):
            if not self.admin:
                raise kitchen.Refused("unauthorized", "Unauthorized")
            return self.manage(what, m)
        if what in ("start", "change", "out", "back", "end"):
            number, _ = k.press(m["probe"], now, lambda: self.cook(what, m, now))
        elif what == "mark" and k.ends(m["probe"], m["kind"]):
            number, _ = k.press(m["probe"], now, lambda: k.mark(m["probe"], m["kind"], now))
        elif what == "forget":
            k.forget(m["cook"])
        elif what == "undo":
            k.undo(m["probe"], now, m.get("press"))
        elif what == "mark":
            k.mark(m["probe"], m["kind"], now, m.get("text", ""))
        elif what == "unmark":
            k.unmark(m["probe"], m["at"])
        elif what == "review":
            k.review(m["cook"], m["verdict"], m.get("note", ""), **{w: m[w] for w in ("aim", "food") if w in m})
        elif what == "jump":
            self.jump(m["seconds"])
        elif what == "on":
            self.on(m["seconds"])
        else:
            raise kitchen.Refused("unknown_command", f"Unknown command: {what}")
        self.step(now)
        return {"press": number}

    def manage(self, what, m):
        k, address = self.k, m.get("address", "")
        taken = {p.number for p in k.probes.values() if p.key != m.get("probe")}
        if what in ("station/change", "station/remove") and not self.station:
            raise kitchen.Refused("no_station", "There is no such base station")
        if what == "probe/add":
            found = next((f for f in self.heard() if f["address"] == address), None)
            number = m.get("number") or (found and found["suggests"] and found["suggests"]["number"])
            if not found:
                raise kitchen.Refused("no_address", "This is not the address of a thermometer")
            if found["key"]:
                raise kitchen.Refused("known", "It was added already")
            if not number:
                raise kitchen.Refused("number_missing", "It has not said its number yet")
            if number in taken:
                raise kitchen.Refused("number_taken", "This number is taken")
            k.put(key_of(address), number, m.get("name") or f"Probe {number}", m.get("color") or COLORS[number - 1], address)
            k.probes[key_of(address)].hear(clock(), found["air"], found["tips"], 91, found["signal"], "Kitchen")
        elif what == "probe/change":
            probe = k.probes[m["probe"]]
            number = m.get("number", probe.number)
            if number in taken:
                raise kitchen.Refused("number_taken", "This number is taken")
            name = m.get("name", "" if probe.name == f"Probe {probe.number}" else probe.name) or f"Probe {number}"
            k.put(probe.key, number, name, m.get("color", probe.color), probe.address)
        elif what == "probe/remove":
            k.take(m["probe"], clock())
            self.sims.pop(m["probe"], None)
        elif what == "phones":
            shown = [] if self.query.get("phones") == "none" else [p for p in PHONES if p["key"] != "c" or "c" in self.phones]
            return {"phones": [{**p, "chosen": p["key"] in self.phones, "gone": p["key"] == "c"} for p in shown]}
        elif what == "phones/choose":
            self.phones = m["keys"]
            self.tell_kitchen()
        elif what == "phones/test":
            if m["key"] == "c":
                raise kitchen.Refused("not_sent", "The message could not be sent")
        elif what == "settings":
            self.title, self.sidebar = m.get("title", self.title), m.get("sidebar", self.sidebar)
            self.k.auto = m.get("auto", self.k.auto)
        elif what == "station/change":
            self.station.update({w: m[w] for w in ("name", "use") if w in m})
            self.station["connected"] = self.station["use"]
        elif what == "station/remove":
            self.station = None
        self.seek()
        return None

    def cook(self, what, m, now):
        k, key = self.k, m["probe"]
        if what == "start":
            k.start(key, m["food"], m.get("alert"), m.get("phones", []), "Alex", now, m.get("plate"), m.get("thick"), m.get("method"), m.get("heat"))
        elif what == "change":
            k.change(key, now, **{w: m[w] for w in ("food", "alert", "plate", "phones", "thick", "method", "heat") if w in m})
        elif what == "out":
            k.out(key, now)
            if key in self.sims:
                _, base, food = self.sims[key]
                self.put(key, food, base, out=now - base)
        elif what == "back":
            since = k.cooks[key]["out"]
            k.back(key)
            if key in self.sims and since:
                _, base, food = self.sims[key]
                self.put(key, food, base, door=((since - base, now - base),))
        elif what == "end":
            k.end(key, now)


async def talk(request):
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    out, room, pairs = asyncio.Queue(), Room(request.query), {}

    async def write():
        while True:
            await ws.send_str(json.dumps(await out.get(), default=float))

    async def live():
        count = 0
        while True:
            await asyncio.sleep(1)
            count += 1
            if room.away:
                continue
            if room.seekers:
                room.seek()
            if count % 4:
                continue
            for key in room.sims:
                n = len(room.k.probes[key].trail)
                room.feed(key, clock())
                if len(room.k.probes[key].trail) != n:
                    room.tell({"type": "reading", "probe": key, "row": room.k.probes[key].trail[-1]})
            room.step(clock())
            room.now()

    async def leave():
        await asyncio.sleep(float(request.query["away"]))
        room.away = True
        room.tell({"type": "away"})
        room.tell({"type": "away"}, room.seekers.values())
        await asyncio.sleep(12)
        room.away = False
        room.all()
    tasks = [asyncio.create_task(write()), asyncio.create_task(live())] + ([asyncio.create_task(leave())] if "away" in request.query else [])
    async for message in ws:
        m = json.loads(message.data)
        number, what = m["id"], m["type"].removeprefix("chefiq_local/")
        say = lambda event, number=number: out.put_nowait({"id": number, "event": event})
        try:
            if what == "stop":
                room.listeners.pop(m["of"], None), room.seekers.pop(m["of"], None)
                if m["of"] in pairs:
                    pairs.pop(m["of"]).cancel()
            elif what == "subscribe":
                room.listeners[number] = say
                out.put_nowait({"id": number, "result": None})
                room.tell({"type": "away"}, [say]) if room.away else room.all([say])
            elif what in ("seek", "station/pair") and not room.admin:
                raise kitchen.Refused("unauthorized", "Unauthorized")
            elif what == "seek":
                room.seekers[number] = say
                out.put_nowait({"id": number, "result": None})
                room.seek([say])
            elif what == "station/pair":
                out.put_nowait({"id": number, "result": None})
                pairs[number] = asyncio.create_task(room.pair(say))
            else:
                out.put_nowait({"id": number, "result": room.do(what, m)})
                if what != "phones":   # that one only reads
                    room.all()
        except kitchen.Refused as err:
            out.put_nowait({"id": number, "error": {"code": err.code, "message": str(err)}})
    for task in [*tasks, *pairs.values()]:
        task.cancel()
    return ws


async def changed(request):
    """Answers when a file of the page was saved."""
    def stamp():
        return max(f.stat().st_mtime for f in FILES.rglob("*") if f.is_file())
    was = stamp()
    for _ in range(100):
        await asyncio.sleep(0.3)
        if stamp() != was:
            return web.Response(text="yes")
    return web.Response(text="no")


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><title>Cook, simulated</title>
<style>html, body { margin: 0; background: #070707; } #keys { position: fixed; right: 60px; top: 6px; z-index: 99; display: flex; gap: 4px; } #keys button { font: 12px sans-serif; padding: 4px 7px; background: #333; color: #ccc; border: 0; border-radius: 6px; }
/* the edges of a real phone, handed on as Home Assistant does it */
:root { --safe-area-inset-top: env(safe-area-inset-top, 0px); --safe-area-inset-bottom: env(safe-area-inset-bottom, 0px); --safe-area-inset-left: env(safe-area-inset-left, 0px); --safe-area-inset-right: env(safe-area-inset-right, 0px); --safe-area-content-inset-left: var(--safe-area-inset-left); --safe-area-content-inset-right: var(--safe-area-inset-right); }
.safe { --safe-area-inset-top: 59px; --safe-area-inset-bottom: 34px; } .padded { padding: 59px 0 34px; background: #ddd; }
.cards { box-sizing: border-box; min-height: 100vh; padding: 16px; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 330px), 1fr)); gap: 12px; align-content: start; font: 14px system-ui, sans-serif; background: var(--back); }
.light { --back: #fafafa; --primary-text-color: #141414; --secondary-text-color: #5e5e5e; --divider-color: #0000001f; --card-background-color: #fff; --primary-color: #009ac7; --error-color: #c62828; --warning-color: #b26a00; }
.dark { --back: #111; --primary-text-color: #e1e1e1; --secondary-text-color: #9b9b9b; --divider-color: #ffffff1f; --card-background-color: #1c1c1c; --primary-color: #37c8fd; --error-color: #c62828; --warning-color: #ffa600; }</style></head>
<body><div id="keys"><button data-j="300">+5 min</button><button data-j="1200">+20 min</button></div>
<script type="module">
// The way back to the switches when the page went to an address of its own and is loaded again
if (location.search) sessionStorage.setItem("query", location.search); const text = location.search || (sessionStorage.getItem("query") ?? ""), query = new URLSearchParams(text), has = (name) => query.has(name);
const line = new WebSocket(`ws://${location.host}/talk${text}`), waiting = new Map(), listeners = new Map(), heard = {}; let id = 0, down = false; const open = new Promise((go) => { line.onopen = go; });
const fire = (name) => [...(heard[name] ?? [])].forEach((f) => f()), send = async (message) => { await open; const mine = ++id; return [mine, new Promise((yes, no) => { waiting.set(mine, { yes, no }); line.send(JSON.stringify({ ...message, id: mine })); })]; };
line.onmessage = ({ data }) => { const m = JSON.parse(data); if (down) return; if ("event" in m) return listeners.get(m.id)?.(m.event); const w = waiting.get(m.id); waiting.delete(m.id); if (w) "error" in m ? w.no(m.error) : w.yes(m.result); };
const connection = { connected: true, addEventListener: (name, f) => (heard[name] ??= []).push(f), removeEventListener: (name, f) => { heard[name] = (heard[name] ?? []).filter((g) => g !== f); },
  subscribeMessage: async (f, message) => { await open; const mine = id + 1; listeners.set(mine, f); const [number, result] = await send(message); await result; return async () => { listeners.delete(number); send({ type: "chefiq_local/stop", of: number }); }; } };
const hass = { connection, callWS: async (message) => (window.sent.push(message), (await send(message))[1]), user: { name: "Alex", is_admin: !has("notadmin") }, config: { time_zone: "America/Denver" }, states: {}, dockedSidebar: "docked",
  locale: { language: query.get("lang") ?? "en", number_format: "language", time_format: query.get("clock") ?? "language", time_zone: "local" } };
window.sent = []; window.hass = hass; window.customCards = [];
if (location.pathname === "/card") {
  customElements.define("ha-card", class extends HTMLElement { connectedCallback() { this.attachShadow({ mode: "open" }).innerHTML = "<style>:host { display: block; background: var(--card-background-color); border: 1px solid var(--divider-color); border-radius: 12px; }</style><slot></slot>"; } }); const top = document.createElement("home-assistant"); top.hass = hass; document.body.prepend(top); await import("/files/card.js");
  const box = document.createElement("div"); box.className = `cards ${query.get("theme") ?? "light"}`; document.body.prepend(box);
  for (const config of [{}, { title: "Kitchen", probes: [1] }, { probes: ["2", 3] }, { probes: [9] }]) { const card = document.createElement("chefiq-card"); card.setConfig(config); card.hass = hass; box.append(card); }
} else {
  await import("/files/page.js"); const page = document.createElement("chefiq-page"), holder = document.createElement("div"); holder.className = `${has("safe") ? "safe" : ""} ${has("safe") && !has("whole") ? "padded" : ""}`;
  const go = () => { const path = location.pathname; if (path.startsWith("/cook")) page.route = { prefix: "/cook", path: path.slice(5) }; };
  page.panel = { config: { title: "Cook", _panel_custom: { handle_safe_area: has("whole") } } }; page.narrow = has("narrow") || innerWidth < 870; go(); page.hass = hass; holder.append(page); document.body.prepend(holder);
  addEventListener("location-changed", go); addEventListener("popstate", go); addEventListener("hass-toggle-menu", () => window.sent.push("menu"));
}
if (has("drop")) { setTimeout(() => { down = true; connection.connected = false; fire("disconnected"); }, query.get("drop") * 1000); setTimeout(() => { down = false; connection.connected = true; listeners.clear(); fire("ready"); }, query.get("drop") * 1000 + 15000); }
document.querySelector("#keys").onclick = async (e) => e.target.dataset.j && (await send({ type: "chefiq_local/jump", seconds: Number(e.target.dataset.j) }))[1];
if (has("clean")) document.querySelector("#keys").remove();
if (!has("still")) { while (await fetch("/changed").then((r) => r.text(), () => "no") !== "yes"); location.reload(); }
</script></body></html>"""


async def page(request):
    return web.Response(text=PAGE, content_type="text/html")


async def fresh(request, response):
    response.headers["Cache-Control"] = "no-store"

app = web.Application()
app.add_routes([web.get("/", page), web.get("/card", page), web.get("/cook", page), web.get("/cook/{screen:.*}", page), web.get("/talk", talk), web.get("/changed", changed), web.static("/files", FILES)])
app.on_response_prepare.append(fresh)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8377))
    web.run_app(app, host="127.0.0.1", port=port, print=lambda *_: print(f"Open http://localhost:{port}/cook?at=60", flush=True))
