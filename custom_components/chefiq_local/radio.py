"""What the thermometers say, and which receivers hear it.

A probe says three kinds of packets in turn and to anybody: its temperatures about every second, its state with the battery about every three
seconds, and its name with its number about every seven.
It is never connected to. A base station can pass on what it hears of them (station.py). chefiq-ble reads the packets; its parser.py describes them byte by byte. Some bytes are not understood by anybody
yet. They are kept in a notebook for the diagnostics, so that somebody with a probe can find out what they say (docs/developers/protocol.md).
"""

from collections import Counter, deque
from dataclasses import dataclass, field
import re
import time

from chefiq_ble import ChefIqBluetoothDeviceData, ChefIqSensor
from habluetooth import BaseHaRemoteScanner

from homeassistant.components import bluetooth
from homeassistant.core import callback

from .kitchen import key_of

CHEF_IQ = 0x05CD
NAME, TEMPERATURES, STATE = 0, 1, 3          # the kinds of packets
FORGET = 30        # seconds. A stranger that says nothing for so long is no longer offered, and a receiver that hears nothing for so long no longer counts
IN_DOCK = 90       # one in its dock is only spoken of every half minute, by a base station
STATION_FORGET = 300
TIPS = (ChefIqSensor.PROBE_TIP_1_TEMPERATURE, ChefIqSensor.PROBE_TIP_2_TEMPERATURE, ChefIqSensor.PROBE_TIP_3_TEMPERATURE, ChefIqSensor.PROBE_TIP_4_TEMPERATURE)
SENSORS = {2: 0, 3: 0, 4: 3, 5: 4}           # protocol -> how many tips its packets have. Only 5 was tried on a device
NOTES = 40


def _fahrenheit(celsius):
    return None if celsius is None else round(celsius * 1.8 + 32, 1)


def _version(message):
    return f"{message[1] >> 4}.{message[1] & 0x0F}.{message[0] >> 4}" if len(message) > 1 else "?"


@dataclass
class Packet:
    kind: int
    protocol: str
    model: str
    air: float | None
    tips: list             # always four, None for one that has no reading or is not there
    sensors: int | None    # how many there are, None if that is not said. A probe without tips says one temperature of the food, which counts as the first
    food: float | None     # what the probe itself takes for the temperature of the food
    chip: float | None     # the temperature of its electronics
    battery: int | None
    name: str | None


def is_station(info):
    return len(info.manufacturer_data.get(CHEF_IQ, b"")) >= 20 and info.name.startswith("iQ Sense")


def opens(info):
    """Whether this is a base station that lets somebody pair with it at the moment. That is all that is understood of what it broadcasts."""
    return is_station(info) and info.manufacturer_data[CHEF_IQ][-1] == 1


def read(info):
    """What one packet says, or None if it is not one that is known."""
    said = ChefIqBluetoothDeviceData().update(info)   # a new reader each time, so that nothing in it is left from an earlier packet
    if said.title is None:
        return None
    values = {key.key: value.native_value for key, value in said.entity_values.items()}
    message = info.manufacturer_data[CHEF_IQ]
    kind, tips, food = message[0] & 0x0F, [_fahrenheit(values.get(tip)) for tip in TIPS], _fahrenheit(values.get(ChefIqSensor.FOOD_TEMPERATURE))
    if not (sensors := SENSORS[message[1] >> 4]):
        sensors, tips[0] = 1, food
    name = message[2:14].rstrip(b"\0").decode(errors="replace").strip() if kind == NAME else None
    return Packet(kind, _version(message), said.devices[None].model or "CQ60", _fahrenheit(values.get(ChefIqSensor.AMBIENT_TEMPERATURE)), tips, sensors, food,
                  _fahrenheit(values.get(ChefIqSensor.SOC_TEMPERATURE)), values.get(ChefIqSensor.BATTERY_PERCENT), name or None)


class Notebook:
    """The packets of one probe as they came, without its address and its name."""

    def __init__(self):
        self.counts = Counter()                     # (kind, version, length) -> how often
        self.states, self.odd = {}, {}              # packet -> [first, last, how often]. The last two bytes of a packet are a checksum
        self.temperatures = deque(maxlen=NOTES)     # [moment, packet]

    def write(self, info, now, understood):
        message = info.manufacturer_data[CHEF_IQ]
        kind = message[0] & 0x0F
        self.counts[kind, _version(message), len(message)] += 1
        if kind == NAME:
            return
        text = _nameless(message, info.address).hex()
        if understood and kind == TEMPERATURES:
            self.temperatures.append([round(now), text])
            return
        notes = self.states if understood else self.odd
        first, _, times = notes.pop(text, (round(now), 0, 0))
        notes[text] = [first, round(now), times + 1]   # at the end, so the one that was not seen for the longest time goes first
        if len(notes) > NOTES:
            del notes[next(iter(notes))]

    def dump(self):
        return {"counts": [{"type": kind, "version": version, "length": length, "times": times} for (kind, version, length), times in sorted(self.counts.items())],
                "status": [{"packet": text, "first": first, "last": last, "times": times} for text, (first, last, times) in self.states.items()],
                "temperatures": [{"at": at, "packet": text} for at, text in self.temperatures],
                "not_understood": [{"packet": text, "first": first, "last": last, "times": times} for text, (first, last, times) in self.odd.items()]}


def _nameless(message, address):
    """The packet with zeros instead of the address of the probe."""
    if message[0] & 0x0F == STATE or (len(message) > 1 and message[1] >> 4 in (2, 3)):   # where the address is known to be, also when a Mac does not say it
        message = message[:2] + bytes(len(message[2:8])) + message[8:]
    try:
        own = bytes.fromhex(address.replace(":", ""))
    except ValueError:
        return message
    return message.replace(own, bytes(len(own))).replace(own[::-1], bytes(len(own)))


@dataclass
class Voice:
    """One thermometer, as it is heard."""

    address: str
    model: str = "CQ60"
    protocol: str | None = None
    name: str | None = None
    number: int | None = None                   # the printed one, if a base station said it
    dock: str | None = None                     # the address of the base station in whose dock it lies
    air: float | None = None
    tips: list = field(default_factory=lambda: [None] * 4)
    at: float = 0                               # when something was understood
    by: dict = field(default_factory=dict)      # source of a receiver -> (moment, signal in dBm)
    through: dict = field(default_factory=dict) # address of a base station that passed it on -> the same, at that station
    unknown_since: float | None = None          # nothing was understood since then, although it said something
    notes: Notebook = field(default_factory=Notebook)

    def heard_by(self, info, now):
        if info.rssi:
            self.by[info.source] = (now, info.rssi)

    def best(self, now):
        """The receiver that hears it best, and how well. A base station only counts when no receiver hears the probe itself."""
        for ways in (self.by, self.through):
            if fresh := {source: signal for source, (at, signal) in ways.items() if now - at <= FORGET}:
                return max(fresh.items(), key=lambda s: s[1])
        return None, None

    def suggests(self):
        return {"number": self.number or number_in(self.name), "name": self.name} if self.name else None

    def there(self, now):
        return 0 <= now - self.at <= (IN_DOCK if self.dock else FORGET)


class Radio:
    def __init__(self, hass, tell):
        """tell(voice, packet) hears of every packet that was understood."""
        self.hass, self.tell = hass, tell
        self.voices = {}      # address -> Voice
        self.ours = {}        # address -> what ends the listening
        self.stations = {}    # address -> [Voice, what ends the listening, whether it lets somebody pair]: the base stations iQ Sense that broadcast
        self.relays = {}      # address -> Station: those that were paired and pass on what they hear
        self.end = None       # what ends the listening to everybody

    @callback
    def start(self):
        """Listens to everybody. The packets that Home Assistant still remembers are left out: nobody knows how old they are."""
        for info in bluetooth.async_discovered_service_info(self.hass, connectable=False):
            self._station(info)
        self.end = bluetooth.async_register_callback(self.hass, self._anybody, bluetooth.BluetoothCallbackMatcher(manufacturer_id=CHEF_IQ, connectable=False),
                                                     bluetooth.BluetoothScanningMode.PASSIVE, replay=bluetooth.BluetoothCallbackReplay.DISABLED)

    @callback
    def follow(self, address):
        """One that was taken in is heard with every packet and by every receiver, also when nothing in the packet has changed."""
        self.ours[address] = bluetooth.async_register_advertisement_callback(self.hass, self.hear, address)

    @callback
    def leave(self, address):
        self.ours.pop(address)()
        self.voices.pop(address, None)

    @callback
    def stop(self):
        if self.end:
            self.end()
            self.end = None
        for address in list(self.ours):
            self.leave(address)
        while self.stations:
            self.stations.popitem()[1][1]()

    @callback
    def _anybody(self, info, change):
        if info.address not in self.ours and not self._station(info):
            self.hear(info)

    @callback
    def hear(self, info):
        message = info.manufacturer_data.get(CHEF_IQ)
        if not message or (info.raw and CHEF_IQ.to_bytes(2, "little") not in info.raw):   # only its name. What Home Assistant adds to that is an earlier packet
            return
        now, packet, ours = time.time(), read(info), info.address in self.ours
        if packet is None and not ours:
            return
        voice = self.voices.setdefault(info.address, Voice(info.address))
        if ours:
            voice.notes.write(info, now, packet is not None)
        if packet is None:
            voice.unknown_since = voice.unknown_since or now
            return
        voice.at, voice.model, voice.protocol, voice.unknown_since, voice.dock = now, packet.model, packet.protocol, None, None   # in its dock it says nothing
        voice.name = packet.name or voice.name
        if packet.kind == TEMPERATURES:
            voice.air, voice.tips = packet.air, packet.tips
        voice.heard_by(info, now)
        self.tell(voice, packet)

    @callback
    def passed_on(self, relay, report):
        """What a base station says of a probe goes the same way as what the probe says itself."""
        voice = self.voices.setdefault(report.address, Voice(report.address))
        voice.at, voice.name, voice.number, voice.dock = time.time(), report.name or voice.name, report.number or voice.number, relay.address if report.docked else None
        voice.air, voice.tips = report.air, report.tips
        if not report.docked and report.signal is not None:
            voice.through[relay.address] = voice.at, report.signal
        self.tell(voice, Packet(STATE if report.docked else TEMPERATURES, voice.protocol, voice.model, report.air, report.tips, None, report.food, report.chip, report.battery, None))

    @callback
    def _station(self, info):
        """That a base station is heard tells how well the kitchen is covered before anything cooks."""
        if not is_station(info):
            return False
        if info.address not in self.stations:
            voice = Voice(info.address, name=info.name)

            @callback
            def hear(info):
                voice.at, one[2] = time.time(), opens(info)
                voice.heard_by(info, voice.at)
            one = self.stations[info.address] = [voice, bluetooth.async_register_advertisement_callback(self.hass, hear, info.address), False]
        return True

    @callback
    def tidy(self):
        """Forgets who went away. A clock that was set back must not keep them."""
        now = time.time()
        for address, voice in list(self.voices.items()):
            if address not in self.ours and not voice.there(now):
                del self.voices[address]
            voice.by, voice.through = ({source: heard for source, heard in ways.items() if 0 <= now - heard[0] <= FORGET} for ways in (voice.by, voice.through))
        for address, (voice, end, _) in list(self.stations.items()):
            if voice.at and not 0 <= now - voice.at <= STATION_FORGET:
                end()
                del self.stations[address]

    # ---- the receivers ----

    def name(self, source):
        if source in self.relays:
            return self.relays[source].name
        scanner = bluetooth.async_scanner_by_source(self.hass, source)
        return _short(scanner.name) if scanner else None

    def _kind(self, source):
        return "station" if source in self.relays else _kind(bluetooth.async_scanner_by_source(self.hass, source))

    def receivers(self):
        return [{"name": _short(s.name), "kind": _kind(s), "active": bool(s.scanning)}
                for s in bluetooth.async_current_scanners(self.hass)]

    def reach(self, address):
        """Who hears this probe, the best first."""
        now, voice = time.time(), self.voices.get(address)
        heard = sorted([*voice.by.items(), *voice.through.items()], key=lambda s: -s[1][1]) if voice else []
        return [{"name": self.name(source), "signal": signal, "age": max(0, round(now - at)), "kind": self._kind(source)} for source, (at, signal) in heard if self.name(source)]

    def problem(self):
        there = self.receivers()
        return "none" if not there else None if any(r["active"] for r in there) else "off"

    def say(self):
        """The receivers and the base stations, for the page that seeks."""
        now, stations = time.time(), []
        for voice, _, pairing in self.stations.values():
            source, signal = voice.best(now)
            if voice.at:
                stations.append({"address": voice.address, "key": key_of(voice.address) if voice.address in self.relays else None, "name": self.name(voice.address) or voice.name, "pairing": pairing, "signal": signal, "via": source and self.name(source), "age": max(0, round(now - voice.at))})
        return {"receivers": self.receivers(), "problem": self.problem(), "stations": stations}

    def heard(self):
        """Everybody who can be heard now, for the page that seeks. Those who say their number first."""
        now, found = time.time(), []
        for voice in self.voices.values():
            if voice.there(now):
                source, signal = (voice.dock, None) if voice.dock else voice.best(now)
                found.append({"address": voice.address, "model": voice.model, "protocol": voice.protocol, "suggests": voice.suggests(), "tips": voice.tips, "air": voice.air, "signal": signal,
                              "via": source and self.name(source), "age": max(0, round(now - voice.at)), "docked": voice.dock is not None, "key": key_of(voice.address) if voice.address in self.ours else None})
        return sorted(found, key=lambda f: ((f["suggests"] or {}).get("number") or 99, f["address"]))


def number_in(name):
    """The number that a probe says with its name, "Probe 1"."""
    found = re.search(r"\b([1-9])$", name or "")
    return found and int(found[1])


def _kind(scanner):
    return "proxy" if isinstance(scanner, BaseHaRemoteScanner) else "adapter"


def _short(name):
    """The name of a receiver without its address."""
    return re.sub(r"\s*\((?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\)$", "", name)
