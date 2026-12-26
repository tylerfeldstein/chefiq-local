"""For tests only: a pretended Bluetooth receiver and pretended Chef iQ thermometers, so that the integration, its page and its pictures can be
made without a probe. It says packets with the bytes of real ones, as often as real ones, and they go through Home Assistant's own
Bluetooth. Never put it into a house that cooks. In configuration.yaml:

    chefiq_simulator:
      receivers: [Kitchen, Hallway]
      station: true
      thermometers:
        - {name: Probe 1, address: "AA:BB:CC:00:00:01", radius: 6, oven: 325, into: 3600}
        - {name: Probe 2, address: "AA:BB:CC:00:00:02", protocol: 4}

With radius (cm) and oven (°F) food cooks on it that was put in `into` seconds ago and came
out after `out` seconds; without them it lies on the table. With heard: false it is in its dock, with far: true only the base station hears it. The base station
(station: true, or paired: it remembers a bond from before a restart) can be paired: it lets somebody in for a minute after the action station with press: true. Its actions change all of that while Home Assistant runs:

    set        one thermometer: into its dock (heard: false), a warm tip, other food; with an address it may be a new one, or one with a new name
    receivers  which receivers there are, none with an empty list
    say        one packet as it is written, for what a thermometer should not say
    clock      sets the clock of the integration, and of nothing else, some seconds ahead or back
    station    what somebody does with the base station: presses its button twice, switches it off or on, resets it. It switches itself off
               20 minutes after somebody connected, or after so many seconds as sleeps says
    pass       lets hours go by in seconds: the thermometers speak and the integration works as it would have
"""

import asyncio
from datetime import timedelta
import sys
import time

from bleak_retry_connector import Allocations
from habluetooth import BaseHaRemoteScanner
import probatio as vol

from homeassistant.components import bluetooth
from homeassistant.core import SupportsResponse, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_interval

from . import oven, packets
from .station import Station, connects

DOMAIN = "chefiq_simulator"
STATION = "AA:BB:CC:00:00:F0"
OF_ONE = {"address": vol.All(str, vol.Upper), "protocol": vol.In([3, 4, 5]), "battery": vol.Coerce(int), "signal": vol.Coerce(int), "radius": vol.Any(None, vol.Coerce(float)), "oven": vol.Coerce(float),
          "into": vol.Coerce(float), "out": vol.Any(None, vol.Coerce(float)), "heard": cv.boolean, "far": cv.boolean}
USUAL = {"protocol": 5, "battery": 90, "signal": -65, "radius": None, "oven": 325, "into": 0, "out": None, "heard": True, "far": False}
THERMOMETER = vol.Schema({vol.Required("name"): str, **{vol.Required(word) if word == "address" else vol.Optional(word, default=USUAL[word]): kind for word, kind in OF_ONE.items()}})
CONFIG_SCHEMA = vol.Schema({DOMAIN: vol.Schema({vol.Optional("receivers", default=["Kitchen"]): [str], vol.Optional("station", default=False): vol.Any(bool, "paired"), vol.Optional("thermometers", default=[]): [THERMOMETER]})},
                           extra=vol.ALLOW_EXTRA)
SET = vol.Schema({vol.Required("name"): str, **{vol.Optional(word): kind for word, kind in OF_ONE.items()}, vol.Optional("air"): vol.Coerce(float), vol.Optional("tips"): [vol.Any(None, vol.Coerce(float))]})
SAY = vol.Schema({vol.Required("address"): str, vol.Required("message"): bytes.fromhex, vol.Optional("name", default="CQ60"): str, vol.Optional("signal", default=-65): vol.Coerce(int)})
STEP = 15   # seconds, between two readings that the integration keeps


class Clock:
    """The module time for the integration, with a clock that can be set."""

    later = 0

    def time(self):
        return time.time() + self.later

    def __getattr__(self, word):
        return getattr(time, word)

    def set(self, later):
        self.later = later
        for name, module in list(sys.modules.items()):
            if name.startswith("custom_components.chefiq_local.") and hasattr(module, "time"):
                module.time = self


CLOCK = Clock()


class Receiver(BaseHaRemoteScanner):
    """Home Assistant takes it for a Bluetooth proxy."""

    def __init__(self, name, number=1):
        source = f"AA:BB:CC:00:01:{number:02X}"
        self.stations, self.slots, self.pairs = {}, 3, True   # address -> Station, free connections, and whether it is new enough to pair
        super().__init__(source, name, connects(self, source), True)

    def get_allocations(self):
        return Allocations(self.source, 3, self.slots, [])

    @callback
    def say(self, address, message, name="CQ60", signal=-65):
        self._async_on_advertisement(address, signal, name, [], {}, {0x05CD: message}, None, {}, time.monotonic())


@callback
def receive(hass, receiver):
    """Makes it known. The answer ends it."""
    ends = [receiver.async_setup(), bluetooth.async_register_scanner(hass, receiver)]

    @callback
    def end():
        while ends:
            ends.pop()()
    return end


class Thermometer:
    def __init__(self, settings):
        self.settings = settings
        self.air, self.tips = 72, [72.4, 72.3, 72.2, 72.3]
        self.rows, self.began, self.turn = None, 0, 0

    def cook(self):
        """Puts the food in, or takes the thermometer out of it."""
        s = self.settings
        self.rows, self.began = s["radius"] and oven.cook(s["radius"], s["oven"], out=s["out"]), CLOCK.time() - s["into"]

    def measure(self):
        if self.rows is not None:
            now = CLOCK.time() - self.began
            _, *self.tips, self.air = self.rows[min(int((self.rows[:, 0] < now).sum()), len(self.rows) - 1)].tolist()

    def report(self, number):
        """What the base station says about it."""
        s = self.settings
        self.measure()
        return packets.report(s["address"], int(s["name"][-1]) if s["name"][-1] in "123456789" else number, self.tips, self.air, docked=not s["heard"], moment=int(CLOCK.time()), battery=s["battery"])

    def message(self):
        """One a second, in turns: its name every seven, its state every three, else the temperatures."""
        s = self.settings
        self.turn += 1
        if self.turn % 7 == 1:
            return packets.name(s["protocol"], s["name"])
        if self.turn % 3 == 0 and (message := packets.status(s["protocol"], s["address"], s["battery"], 77)):
            return message
        self.measure()
        return packets.temperatures(s["protocol"], s["address"], self.air, self.tips, battery=s["battery"], chip=77)


async def async_setup(hass, config):
    settings = config[DOMAIN]
    receivers = {}   # the receiver -> what ends it
    station = Station(STATION)
    stations = {STATION: station} if settings["station"] else {}

    @callback
    def there(names):
        while receivers:
            receivers.popitem()[1]()
        for number, name in enumerate(names, 1):
            receivers[receiver] = receive(hass, receiver := Receiver(name, number))
            receiver.stations = stations
    there(settings["receivers"])
    if settings["station"] == "paired":
        station.bonds.update(receiver.source for receiver in receivers)
    thermometers = [Thermometer(one) for one in settings["thermometers"]]
    for one in thermometers:
        await hass.async_add_executor_job(one.cook)

    @callback
    def speak(_=None):
        for one in thermometers:
            if one.settings["heard"] and not one.settings["far"]:
                message = one.message()
                for further, receiver in enumerate(receivers):
                    receiver.say(one.settings["address"], message, signal=one.settings["signal"] - 12 * further)
        for one in stations.values():
            one.speak(receivers, [t.report(number) for number, t in enumerate(thermometers, 1)])

    async def change(call):
        given = dict(call.data)
        one = next((one for one in thermometers if given.get("address", one.settings["address"]) == one.settings["address"] and (given["name"] == one.settings["name"] or "address" in given)), None)
        if not one:
            thermometers.append(one := Thermometer(THERMOMETER({word: value for word, value in given.items() if word not in ("air", "tips")})))
        one.settings.update({word: given[word] for word in ("name", *OF_ONE) if word in given})
        if given.keys() & {"radius", "oven", "into", "out"}:
            await hass.async_add_executor_job(one.cook)
        if given.keys() & {"air", "tips"}:
            one.rows, one.tips, one.air = None, (given.get("tips", one.tips) + [None] * 4)[:4], given.get("air", one.air)

    @callback
    def say(call):
        next(iter(receivers)).say(call.data["address"], call.data["message"], call.data["name"], call.data["signal"])

    @callback
    def handle(call):
        if call.data.get("press"):
            station.press()
        if call.data.get("reset"):
            station.bonds.clear()
        if "on" in call.data:
            station.switch(call.data["on"])
        station.sleeps = call.data.get("sleeps", station.sleeps)

    async def go_by(call):
        """The answer: how long a look of the integration at everything took, in milliseconds."""
        [entry], took = hass.config_entries.async_loaded_entries("chefiq_local"), []
        for _ in range(call.data["seconds"] // STEP):
            CLOCK.set(CLOCK.later + STEP)
            for _ in range(3):   # one of three is no temperature
                speak()
            began = time.perf_counter()
            entry.runtime_data.tick()
            took.append((time.perf_counter() - began) * 1000)
            await asyncio.sleep(0)
            if asking := entry.runtime_data.asking:   # a forecast is not left behind
                await asyncio.wait([asking])
        took.sort()
        return {"ticks": len(took), "median": round(took[len(took) // 2], 2), "longest": round(took[-1], 2)}
    for name, does, schema, answers in (
            ("set", change, SET, SupportsResponse.NONE), ("say", say, SAY, SupportsResponse.NONE),
            ("receivers", callback(lambda call: there(call.data["names"])), vol.Schema({"names": [str]}), SupportsResponse.NONE),
            ("station", handle, vol.Schema({vol.Optional("press"): cv.boolean, vol.Optional("on"): cv.boolean, vol.Optional("reset"): cv.boolean, vol.Optional("sleeps"): vol.Coerce(float)}), SupportsResponse.NONE),
            ("clock", callback(lambda call: CLOCK.set(call.data["later"])), vol.Schema({"later": vol.Coerce(float)}), SupportsResponse.NONE),
            ("pass", go_by, vol.Schema({"seconds": vol.Coerce(int)}), SupportsResponse.OPTIONAL)):
        hass.services.async_register(DOMAIN, name, does, schema=schema, supports_response=answers)
    async_track_time_interval(hass, speak, timedelta(seconds=1), cancel_on_shutdown=True)
    return True
