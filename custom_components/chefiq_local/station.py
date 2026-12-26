"""The base station iQ Sense: a second way to hear the probes, for a kitchen that no receiver reaches. Everything works without one.

It stands beside the oven, hears the probes better than a receiver in another room, and passes on what they say to one that it has a bond with.
It gives a bond for about a minute after its power button was pressed twice; before and after that it hangs up on strangers. Whoever has a bond
is let in at any time. While Home Assistant is connected the station does not broadcast, so no phone reaches it over Bluetooth.

It switches itself off 20 minutes after somebody connected, also while the connection stands and the probes are out (seen on one device). A new
connection begins the 20 minutes again. So while a probe is out of its dock the connection is made anew before that. With all of them in their
docks it is left alone and may switch itself off; its power button switches it on again.

Only two things of it are used: the list of its probes and their reports. Nothing is written to it, and what it knows about the Wi-Fi and the
account is never read (docs/developers/protocol.md). Connections go through Home Assistant's own Bluetooth, so through adapters and proxies.
Each station is a subentry of the entry "Cook", like a probe.
"""

import asyncio
from contextlib import nullcontext, suppress
import logging
import sys
import time
from types import MappingProxyType

from bleak.backends.client import get_platform_client_backend_type
from bleak.exc import BleakError
import bleak_retry_connector as connector   # Home Assistant exchanges the class of the client in it when its Bluetooth starts
from habluetooth import BaseHaRemoteScanner, get_manager

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import callback

from . import report
from .const import STATION
from .kitchen import Refused, key_of
from .radio import Voice, opens

if sys.platform == "linux":
    from .agent import agreeing

_LOGGER = logging.getLogger(__name__)
REPORTS = "048af000-cd06-4d57-a048-ccd5cb9f8f43"
PROBES = "048af010-cd06-4d57-a048-ccd5cb9f8f43"
PRESSED = 120         # seconds to press the button twice
FRESH = 10            # seconds. What it said longer ago does not tell whether it lets somebody in now
BOND = 50             # seconds. It lets somebody in for about a minute
TRIES = 6             # some connections fail at the first try
FIRST, LONGEST = 5, 60   # seconds between two tries to connect again
PATIENCE = 300        # seconds until one that nobody hears is tried all the same
STEADY = 60           # a connection that held so long was a good one
STUCK = 900           # seconds in which it was heard and no connection came about
HANG_UP = 15          # seconds for saying goodbye
RENEW = 900           # seconds after which a connection is made anew while a probe is out of its dock
IN_USE = 300          # seconds that one counts as out after the last report that said so
LOOK = 10             # seconds. An older connection looks so often whether one came out in the meantime
AGAIN = 10            # seconds until it broadcasts again after Home Assistant hung up. It takes about one


# ---- which there are ----

def listed(entry):
    """Key -> subentry."""
    return {key_of(s.data["address"]): s for s in entry.subentries.values() if s.subentry_type == STATION}


def _one(entry, key):
    if key not in (known := listed(entry)):
        raise Refused("no_station", "There is no such base station")
    return known[key]


def data(address, name, use=True):
    return {"address": address.upper(), "name": name.strip() or "iQ Sense", "use": use}


@callback
def add(hass, entry, one):
    hass.config_entries.async_add_subentry(entry, ConfigSubentry(data=MappingProxyType(one), subentry_type=STATION, title=one["name"], unique_id=one["address"]))


@callback
def change(hass, entry, key, name=None, use=None):
    one = _one(entry, key)
    new = data(one.data["address"], one.data["name"] if name is None else name, one.data["use"] if use is None else use)
    hass.config_entries.async_update_subentry(entry, one, data=new, title=new["name"])


@callback
def remove(hass, entry, key):
    hass.config_entries.async_remove_subentry(entry, _one(entry, key).subentry_id)


# ---- pairing ----

async def pressed(hass, address=None):
    """Waits until somebody pressed its button twice, and says which one it is: (address, name). address: None for any."""
    with suppress(TimeoutError):
        async with asyncio.timeout(PRESSED):
            while True:
                for info in bluetooth.async_discovered_service_info(hass, connectable=False):
                    if address in (None, info.address) and opens(info) and bluetooth.MONOTONIC_TIME() - info.time <= FRESH:
                        return info.address, info.name
                await asyncio.sleep(0.5)
    raise Refused("no_window", "Nobody pressed its power button twice in time")


async def bond(hass, address, name):
    """Pairs with one that lets somebody in at the moment. It asks for no number."""
    why = Refused("too_weak", "The connection broke off")
    with suppress(TimeoutError):
        async with asyncio.timeout(BOND), _agreeing(hass, address):
            for turn in range(TRIES):
                if not (device := bluetooth.async_ble_device_from_address(hass, address, connectable=True)):
                    raise Refused("cannot_pair", "The receiver that hears it can only listen")
                free = [one.scanner.get_allocations() for one in bluetooth.async_scanner_devices_by_address(hass, address, connectable=True)]
                if free and all(one and one.slots and not one.free for one in free):   # not every receiver says how many it has
                    raise Refused("no_slot", "No Bluetooth connection is free")
                try:
                    client = await connector.establish_connection(connector.BleakClientWithServiceCache, device, name, max_attempts=1, pair=True)
                    try:
                        await client.read_gatt_char(PROBES)   # nobody else may read this, so now it is certain
                        return
                    finally:
                        await _hang_up(client)
                except NotImplementedError as err:
                    raise Refused("cannot_pair", "The Bluetooth proxy that hears it is too old to pair") from err
                except Exception as err:   # what exactly depends on the receiver, and the next try may do
                    why = _reason(hass, address, err)
                    _LOGGER.info("Pairing with %s did not work: %s", name, str(err) or type(err).__name__)
                if not turn:   # a bond from before, that the station no longer knows, would be in the way
                    await unpair(hass, address)
    await unpair(hass, address)   # half a bond is of no use
    raise why


def _agreeing(hass, address):
    own = [scanner for scanner in bluetooth.async_current_scanners(hass) if not isinstance(scanner, BaseHaRemoteScanner)]
    return agreeing(address) if own and sys.platform == "linux" else nullcontext()


def _reason(hass, address, err):
    if isinstance(err, connector.BleakOutOfConnectionSlotsError):
        return Refused("no_slot", "No Bluetooth connection is free")
    info = bluetooth.async_last_service_info(hass, address, connectable=False)
    if "Authentication" in str(err) or "Pairing failed" in str(err) or (info and not opens(info)):
        return Refused("refused", "The base station did not let Home Assistant in")
    return Refused("too_weak", "The connection broke off")


async def unpair(hass, address):
    """Removes the bond from the adapters of this computer. A proxy can only do that while it is connected."""
    for adapter in {scanner.adapter for scanner in bluetooth.async_current_scanners(hass)}:
        device = await connector.get_device_by_adapter(address, adapter)
        if device and device.details["props"].get("Paired"):
            with suppress(BleakError, TimeoutError, EOFError, OSError):
                await get_platform_client_backend_type()[0](device, timeout=HANG_UP, bluez={}).unpair()


async def _hang_up(client):
    try:
        async with asyncio.timeout(HANG_UP):
            await client.disconnect()
    except Exception as err:   # then it is gone, or Home Assistant ends it when the receiver goes
        _LOGGER.debug("Saying goodbye failed: %s", err or type(err).__name__)


# ---- the connection ----

class Station:
    """One that was paired. It is kept connected for as long as it is used."""

    def __init__(self, hass, one, hear, changed):
        """hear(station, report) hears of every report that says something new, changed() of a connection that came or went."""
        self.hass, self.address, self.name, self.use = hass, one["address"], one["name"], one["use"]
        self.key = key_of(self.address)
        self._hear, self._changed = hear, changed
        self.connected = False
        self.source = self.signal = None      # the receiver that hears it or is connected to it, and how well that one heard it last
        self.members = {}                     # address of a probe -> the time in its last report
        self.reported = 0                     # when the last one came
        self.came = self.understood = 0       # how many reports: a firmware that speaks in another way is seen by it
        self.out = -IN_USE                    # when one was last out of its dock, in the loop's time
        self.unknown = set()                  # what nobody understands: (tag, type, length)
        self.failures, self.trouble = 0, None   # in a row, and what kind the last one was
        self.since = hass.loop.time()         # connected, or not, since then
        self._voice, self._sounds = Voice(self.address), asyncio.Event()
        if info := bluetooth.async_last_service_info(hass, self.address, connectable=False):   # not its time, see _broadcast
            self.source, self.signal = info.source, info.rssi
        self._task = self._before = None      # what keeps the connection, and the one that is saying goodbye
        self._told = self._unpair = False
        self._end = None                      # stops the listening
        self._end = bluetooth.async_register_advertisement_callback(hass, self._broadcast, self.address)

    @property
    def heard(self):
        return max(self._voice.at, self.reported) or None

    def stuck(self):
        """It is there, but there was no connection for a long time."""
        return self._task is not None and not self.connected and self.failures >= 5 and self.hass.loop.time() - self.since > STUCK and time.time() - self._voice.at <= STEADY

    @callback
    def set(self, name, use):
        self.name = name
        if use != self.use:
            self.use = use
            self.work() if use else self.hass.async_create_background_task(self.rest(), "chefiq_local base station")

    @callback
    def work(self):
        if self.use and self._end and not self._task:
            self.failures, self.since = 0, self.hass.loop.time()
            self._task = self.hass.async_create_background_task(self._keep(self._before), "chefiq_local base station")

    async def rest(self):
        """Hangs up and stays away."""
        if self._task:
            self._before, self._task = self._task, None
            self._before.cancel()
        if self._before:
            await asyncio.wait([self._before])

    async def end(self, for_good=False):
        if self._end:
            self._end()
            self._end = None
        self._unpair = for_good
        await self.rest()
        if for_good:
            await unpair(self.hass, self.address)

    @callback
    def _broadcast(self, info):
        if not self._end:   # known from before: at a start Home Assistant says "now" about all that the computer is paired with, also about one that is off
            return
        self._voice.at = now = time.time()
        self._voice.heard_by(info, now)
        self.source, self.signal = self._voice.best(now)
        self._sounds.set()

    async def _keep(self, before):
        """Connects, and does so again when it was lost: after a pause that grows, and as soon as it is heard then. If nobody hears it, a try
        every few minutes finds one that is still connected from before."""
        if before:
            await asyncio.wait([before])
        try:
            await self._connect_always()
        finally:
            self._here(False)

    async def _connect_always(self):
        pause = FIRST
        while True:
            self._sounds.clear()
            began = self.hass.loop.time()
            if device := bluetooth.async_ble_device_from_address(self.hass, self.address, connectable=True):
                try:
                    renew = await self._hold(device)
                    self.trouble = None
                    if renew:   # nobody hears of it, unless the new connection fails
                        await self._sound(AGAIN)
                        continue
                except Exception as err:   # what exactly depends on the receiver. None of it may end this
                    self.failures, self.trouble = self.failures + 1, type(err).__name__
                    _LOGGER.debug("No connection to %s: %s", self.name, err or type(err).__name__)
                self._say(False)
                self._here(False)
                pause = FIRST if self.hass.loop.time() - began >= STEADY and not self.trouble else min(pause * 2, LONGEST)
            elif self.connected:   # it did not come back after the connection was to be made anew
                self._say(False)
                self._here(False)
            await asyncio.sleep(pause)
            await self._sound(PATIENCE)

    async def _sound(self, patience):
        with suppress(TimeoutError):
            async with asyncio.timeout(patience):
                await self._sounds.wait()

    async def _hold(self, device):
        """Connected until one of the two hangs up. True if that was only to make the connection anew."""
        gone = asyncio.Event()
        client = await connector.establish_connection(connector.BleakClientWithServiceCache, device, self.name, lambda _: gone.set(), max_attempts=3)
        try:
            gone.clear()   # a try that broke off before this one said that it was gone, too
            if not client.is_connected:
                return False
            await client.start_notify(REPORTS, lambda _, message: self._reported(message))
            self._here(True)
            self._sounds.clear()   # from now on it does not broadcast until the end
            with suppress(BleakError):   # without the list, the reports tell which probes it has, only later
                for one in report.read(await client.read_gatt_char(PROBES)):
                    self.members.setdefault(one.address, None)
            wait = RENEW
            while True:
                try:
                    async with asyncio.timeout(wait):
                        await gone.wait()
                    return False
                except TimeoutError:
                    if self.hass.loop.time() - self.out < IN_USE:
                        return True
                    wait = LOOK
        finally:
            if self._unpair:
                with suppress(Exception):   # an old proxy cannot do it
                    await client.unpair()
            await _hang_up(client)

    @callback
    def _here(self, connected):
        if connected:
            self.failures = 0
            self.source = next((a.source for a in get_manager().async_current_allocations() or [] if self.address in a.allocated), self.source)
            self.signal = self._voice.by.get(self.source, (0, self.signal))[1]
            self._say(True)
        else:
            self.members = dict.fromkeys(self.members)
        if connected != self.connected:
            self.connected, self.since = connected, self.hass.loop.time()
            if connected:
                self._voice.at = time.time()
            self._changed()

    def _say(self, connected):
        """In the log, once when it is lost and once when it is back."""
        if connected and self._told:
            _LOGGER.info("The base station %s is connected again", self.name)
        elif not connected and not self._told:
            _LOGGER.info("The base station %s is not connected. Home Assistant connects again when it is heard", self.name)
        self._told = not connected

    @callback
    def _reported(self, message):
        self.reported, self.came = time.time(), self.came + 1
        for one in report.read(message):
            self.understood += 1
            self.unknown |= one.unknown
            if not one.time or self.members.get(one.address) != one.time:   # the same time once more is nothing new
                self.members[one.address] = one.time
                if not one.docked:
                    self.out = self.hass.loop.time()
                self._hear(self, one)
