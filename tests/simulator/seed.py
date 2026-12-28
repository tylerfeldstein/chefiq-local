"""Writes cooks into the storage of a Home Assistant that has the simulator, so that its page has something to show at once: one roast in the
oven, one steak that rests, and three from before. Add the thermometers of configuration.yaml in Home Assistant first, stop it, then

    uv run --no-project --python 3.14 --with numpy python tests/simulator/seed.py <config folder>

and start it again. The two in configuration.yaml have to be those that are printed at the end, so that the curves go on where these stop.
With --json they are printed as JSON; dev/house does all of this.
"""

import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "unit"))
from alone import forecast, kitchen, oven   # noqa: E402

ROAST = {"radius": 5, "oven": 225, "into": 4800}
STEAK = {"radius": 2.2, "oven": 225, "into": 2100, "out": 1520}
BEFORE = (("turkey", 7.5, 325, 165, 1.6, 12), ("salmon", 2, 400, 125, 0.6, 5), ("bread", 5.5, 400, 200, 1.5, 2))   # food, radius, oven, target, shape, days ago


def follow(k, key, food, target, rows, began, until, out=None):
    """What would have happened with these readings."""
    probe = k.probes[key]
    for t, *tips, air in rows:
        now = began + t
        if now > until:
            break
        probe.hear(now, air, tips, 90, -65, "Kitchen")
        if key not in k.cooks:
            k.start(key, food, target, [], "Somebody", now)
        if out and t >= out and not k.cooks[key]["out"]:
            k.out(key, now)
            if question := k.rest_question(k.cooks[key]):
                k.rest_answer(k.cooks[key], forecast.carryover(**question))
        k.tick(now)
        if key not in k.cooks:
            return


def main(folder, as_json):
    entries = json.loads((folder / ".storage/core.config_entries").read_text())["data"]["entries"]
    taken = sorted((s["data"] for e in entries if e["domain"] == "chefiq_local" for s in e["subentries"]), key=lambda one: one["number"])[:2]
    k, now = kitchen.Kitchen(), time.time()
    for one in taken:
        k.put(kitchen.key_of(one["address"]), **one)
    first, second = k.probes
    for food, radius, heat, target, shape, days in BEFORE:
        whole = oven.cook(radius, heat, geometry=shape, hours=6)
        out = float(whole[(whole[:, 1:5].min(1) >= target).argmax(), 0])
        began = now - days * 86400
        follow(k, first, food, target, oven.cook(radius, heat, geometry=shape, hours=out / 3600 + 0.5, out=out).tolist(), began, now, out)
        k.end(first, began + out + 1800)
        k.probes[first].trail = []
    for key, food, target, one in ((first, "beef-roast", 130, ROAST), (second, "steak", 125, STEAK)):
        follow(k, key, food, target, oven.cook(one["radius"], one["oven"], out=one.get("out")).tolist(), now - one["into"], now, one.get("out"))
    cook = k.cooks[first]
    question = k.question(cook)
    k.answer(cook, forecast.forecast(**question), now, question["rows"][-1][0])
    (folder / ".storage/chefiq_local").write_text(json.dumps({"version": 2, "minor_version": 1, "key": "chefiq_local", "data": k.dump()}))
    if as_json:
        print(json.dumps([{"name": one["name"], "address": one["address"], **settings} for one, settings in zip(taken, (ROAST, STEAK), strict=True)]))
        return
    for one, settings in zip(taken, (ROAST, STEAK), strict=True):
        print(f"        - {{name: {one['name']}, address: \"{one['address']}\", " + ", ".join(f"{word}: {value}" for word, value in settings.items()) + "}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), "--json" in sys.argv)
