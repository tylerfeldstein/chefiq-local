"""A pretended base station that Home Assistant connects to: its own Bluetooth chooses the pretended receiver, as it does with a proxy, and gets the
client in here from it. So everything above BlueZ and the proxies is real. What a radio, BlueZ and a proxy do is not tried here.
"""

import asyncio
import time

from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.backends.client import BaseBleakClient
from bleak.backends.service import BleakGATTService, BleakGATTServiceCollection
from bleak.exc import BleakError
from habluetooth import HaBluetoothConnector

from . import packets

SERVICE, REPORTS, PROBES = (f"048a{part}-cd06-4d57-a048-ccd5cb9f8f43" for part in ("00ff", "f000", "f010"))
PRIVATE = "8a7100fe-0000-0000-0000-000000000000"   # nobody may read what is in there
OPEN = 60       # seconds
SLEEPS = 1200   # seconds after the last connection began, as the real one does it


class Station:
    def __init__(self, address, name="iQ Sense 100"):
        self.address, self.name = address, name
        self.on, self.opened, self.link = True, None, None
        self.bonds = set()          # the receivers that it lets in at any time
        self.fails = 0              # so many of the next connections break off
        self.breaks = 0             # and so many break off while they are made. Bleak tries again by itself then, but says that it was gone
        self.reports, self.tries, self.read = [], 0, []
        self.sleeps, self.connected = SLEEPS, None   # when it switches itself off, and when somebody connected last

    def press(self):
        """Twice, on its power button."""
        self.opened = time.monotonic()

    @property
    def open(self):
        return self.opened is not None and time.monotonic() - self.opened < OPEN

    def switch(self, on):
        self.on, self.connected = on, None
        if not on and self.link:
            self.link.lost()

    def speak(self, receivers, reports=None):
        """To whoever is connected, or to everybody that it is there. Never both."""
        self.reports = self.reports if reports is None else reports
        if self.connected is not None and time.monotonic() - self.connected >= self.sleeps:
            self.switch(False)
        if self.on and self.link:
            for one in self.reports if self.link.told else ():
                self.link.told(bytearray(one))
        elif self.on:
            for further, receiver in enumerate(receivers):
                receiver.say(self.address, packets.STATION_OPENS if self.open else packets.STATION, name=self.name, signal=-58 - 12 * further)


class Client(BaseBleakClient):
    receiver = told = None

    def __init__(self, device, **more):
        super().__init__(device, **more)
        self.station = self.receiver.stations.get(self.address)

    @property
    def mtu_size(self):
        return 247

    @property
    def is_connected(self):
        return self.station is not None and self.station.link is self

    async def connect(self, pair, **more):
        await asyncio.sleep(0)
        station = self.station
        if not station or not station.on or station.link:
            raise BleakError("It does not answer")
        station.tries += 1
        if station.fails:
            station.fails -= 1
            raise BleakError("The connection could not be established")
        if station.breaks:
            station.breaks -= 1
            if self._disconnected_callback:
                self._disconnected_callback()
        if self.receiver.source not in station.bonds:
            if not station.open:
                raise BleakError("The device hung up")
            if pair:
                await self.pair()
        station.connected = time.monotonic()
        station.link, self.services = self, BleakGATTServiceCollection()
        for number, (service, characteristics) in enumerate(((SERVICE, (REPORTS, PROBES)), (PRIVATE, (PRIVATE.replace("00fe", "0001"),))), 1):
            self.services.add_service(place := BleakGATTService(None, number * 10, service))
            for further, one in enumerate(characteristics, 1):
                self.services.add_characteristic(BleakGATTCharacteristic(None, number * 10 + further, one, ["read", "notify"], lambda: 20, place))

    async def pair(self, *args, **more):
        if not self.receiver.pairs:
            raise NotImplementedError("Pairing is not available in this version")
        self.station.bonds.add(self.receiver.source)

    async def unpair(self):
        self.station.bonds.discard(self.receiver.source)

    def lost(self):
        self.station.link = self.told = None
        if self._disconnected_callback:
            self._disconnected_callback()

    async def disconnect(self):
        if self.is_connected:
            self.lost()

    def _knows(self):
        if self.receiver.source not in self.station.bonds:
            raise BleakError("Insufficient authentication")

    async def read_gatt_char(self, characteristic, **more):
        self._knows()
        self.station.read.append(characteristic.uuid)
        return bytearray(b"".join(self.station.reports))

    async def start_notify(self, characteristic, callback, **more):
        self._knows()
        self.told = callback

    async def stop_notify(self, characteristic):
        self.told = None

    async def read_gatt_descriptor(self, descriptor, **more):
        raise BleakError("Not here")

    async def write_gatt_char(self, characteristic, data, response):
        raise AssertionError("Nothing is ever written to a base station")

    async def write_gatt_descriptor(self, descriptor, data):
        raise AssertionError("Nothing is ever written to a base station")


def connects(receiver, source):
    """What a receiver gives to Home Assistant, so that it can connect through it."""
    return HaBluetoothConnector(type("ClientOfReceiver", (Client,), {"receiver": receiver}), source, lambda: receiver.slots > 0)
