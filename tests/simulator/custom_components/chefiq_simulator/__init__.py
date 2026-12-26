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
out after `out` seconds; without them it lies on the table. The action
chefiq_simulator.set puts one into its dock (heard: false), warms its tip, and so on.
"""

from datetime import timedelta
import time

from habluetooth import BaseHaRemoteScanner
import probatio as vol

from homeassistant.components import bluetooth
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_interval

from . import oven, packets

DOMAIN = "chefiq_simulator"
STATION = "AA:BB:CC:00:00:F0"
THERMOMETER = vol.Schema({
    vol.Required("name"): str, vol.Required("address"): vol.All(str, vol.Upper), vol.Optional("protocol", default=5): vol.In([3, 4, 5]), vol.Optional("battery", default=90): int,
    vol.Optional("signal", default=-65): int, vol.Optional("radius"): vol.Coerce(float), vol.Optional("oven", default=325): vol.Coerce(float), vol.Optional("into", default=0): vol.Coerce(float), vol.Optional("out"): vol.Coerce(float),
    vol.Optional("heard", default=True): bool})
CONFIG_SCHEMA = vol.Schema({DOMAIN: vol.Schema({vol.Optional("receivers", default=["Kitchen"]): [str], vol.Optional("station", default=False): bool, vol.Optional("thermometers", default=[]): [THERMOMETER]})},
                           extra=vol.ALLOW_EXTRA)
SET = vol.Schema({vol.Required("name"): str, vol.Optional("heard"): cv.boolean, vol.Optional("air"): vol.Coerce(float), vol.Optional("tips"): [vol.Any(None, vol.Coerce(float))],
                  vol.Optional("battery"): vol.Coerce(int), vol.Optional("signal"): vol.Coerce(int)})


class Receiver(BaseHaRemoteScanner):
    """Home Assistant takes it for a Bluetooth proxy."""

    def __init__(self, name, number=1):
        super().__init__(f"AA:BB:CC:00:01:{number:02X}", name, None, False)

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
        self.rows, self.began, self.turn = None, time.time() - settings["into"], 0

    def cook(self):
        if radius := self.settings.get("radius"):
            self.rows = oven.cook(radius, self.settings["oven"], out=self.settings.get("out"))

    def message(self):
        """One a second, in turns: its name every seven, its state every three, else the temperatures."""
        s = self.settings
        self.turn += 1
        if self.turn % 7 == 1:
            return packets.name(s["protocol"], s["name"])
        if self.turn % 3 == 0 and (message := packets.status(s["protocol"], s["address"], s["battery"], 77)):
            return message
        if self.rows is not None:
            now = time.time() - self.began
            _, *self.tips, self.air = self.rows[min(int((self.rows[:, 0] < now).sum()), len(self.rows) - 1)].tolist()
        return packets.temperatures(s["protocol"], s["address"], self.air, self.tips, battery=s["battery"], chip=77)


async def async_setup(hass, config):
    settings = config[DOMAIN]
    receivers = [Receiver(name, number) for number, name in enumerate(settings["receivers"], 1)]
    for receiver in receivers:
        receive(hass, receiver)
    thermometers = [Thermometer(one) for one in settings["thermometers"]]
    for one in thermometers:
        await hass.async_add_executor_job(one.cook)

    @callback
    def speak(_):
        for one in thermometers:
            if one.settings["heard"]:
                message = one.message()
                for further, receiver in enumerate(receivers):
                    receiver.say(one.settings["address"], message, signal=one.settings["signal"] - 12 * further)
        if settings["station"]:
            receivers[0].say(STATION, packets.STATION, name="iQ Sense 100", signal=-58)

    @callback
    def change(call):
        for one in thermometers:
            if one.settings["name"] == call.data["name"]:
                one.settings.update({word: call.data[word] for word in ("heard", "battery", "signal") if word in call.data})
                if "tips" in call.data or "air" in call.data:
                    one.rows, one.tips, one.air = None, (call.data.get("tips", one.tips) + [None] * 4)[:4], call.data.get("air", one.air)
    hass.services.async_register(DOMAIN, "set", change, schema=SET)
    async_track_time_interval(hass, speak, timedelta(seconds=1), cancel_on_shutdown=True)
    return True
