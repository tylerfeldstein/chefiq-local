"""What station.py and agent.py ask of BlueZ, the Bluetooth of Linux, on a message bus of its own with a pretended BlueZ on it. Home Assistant's real
client (bleak) does the talking. The radio, and what a real BlueZ decides, are not tried here."""

import asyncio
import os
import subprocess
from types import SimpleNamespace
import unittest
from unittest import mock

import house   # noqa: F401   it makes the integration known to Python
from custom_components.chefiq_local import agent, station
from dbus_fast import DBusError, Message, MessageType, PropertyAccess
from dbus_fast.aio import MessageBus
from dbus_fast.service import ServiceInterface, dbus_method, dbus_property

OURS, OTHER = "AA:BB:CC:00:00:F0", "AA:BB:CC:00:00:F1"


def path(address, adapter="hci0"):
    return f"/org/bluez/{adapter}/dev_{address.replace(':', '_')}"


class Device(ServiceInterface):
    def __init__(self, address, adapter, paired):
        super().__init__("org.bluez.Device1")
        self.address, self.adapter, self.paired = address, f"/org/bluez/{adapter}", paired

    @dbus_property(access=PropertyAccess.READ)
    def Address(self) -> "s":   # noqa: F821
        return self.address

    @dbus_property(access=PropertyAccess.READ)
    def Adapter(self) -> "o":   # noqa: F821
        return self.adapter

    @dbus_property(access=PropertyAccess.READ)
    def Alias(self) -> "s":   # noqa: F821
        return "iQ Sense 100"

    @dbus_property(access=PropertyAccess.READ)
    def Paired(self) -> "b":   # noqa: F821
        return self.paired

    @dbus_property(access=PropertyAccess.READ)
    def Connected(self) -> "b":   # noqa: F821
        return False


class Adapter(ServiceInterface):
    def __init__(self, bluez):
        super().__init__("org.bluez.Adapter1")
        self.bluez = bluez

    @dbus_method()
    def RemoveDevice(self, device: "o"):   # noqa: F821
        self.bluez.removed.append(device)
        self.bluez.bus.unexport(device)


class Agents(ServiceInterface):
    def __init__(self, bluez):
        super().__init__("org.bluez.AgentManager1")
        self.bluez = bluez

    @dbus_method()
    def RegisterAgent(self, agent: "o", capability: "s"):   # noqa: F821
        self.bluez.agent, self.bluez.capability = agent, capability

    @dbus_method()
    def RequestDefaultAgent(self, agent: "o"):   # noqa: F821
        if self.bluez.stubborn:
            raise DBusError("org.bluez.Error.Failed", "No")
        self.bluez.usual = agent


class BlueZ(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.daemon = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address"], stdout=subprocess.PIPE, text=True)
        self.addCleanup(self.daemon.wait)
        self.addCleanup(self.daemon.terminate)
        address = (await asyncio.to_thread(self.daemon.stdout.readline)).strip()
        patch = mock.patch.dict(os.environ, {"DBUS_SYSTEM_BUS_ADDRESS": address})
        patch.start()
        self.addCleanup(patch.stop)
        self.removed, self.agent, self.usual, self.capability, self.stubborn = [], None, None, None, False
        self.bus = await MessageBus(bus_address=address).connect()
        self.bus.add_message_handler(self._sender)
        self.bus.export("/", ServiceInterface("chefiq.Root"))
        self.bus.export("/org/bluez", Agents(self))
        for name in ("hci0", "hci1"):
            self.bus.export(f"/org/bluez/{name}", Adapter(self))
        await self.bus.request_name("org.bluez")

    async def asyncTearDown(self):
        self.bus.disconnect()

    def _sender(self, message):
        if message.member == "RegisterAgent":
            self.who = message.sender

    async def ask(self, member, signature, *words):
        reply = await self.bus.call(Message(destination=self.who, path=self.agent, interface="org.bluez.Agent1", member=member, signature=signature, body=list(words)))
        return "yes" if reply.message_type is MessageType.METHOD_RETURN else reply.error_name

    async def test_the_agent_agrees_to_one_only(self):
        async with agent.agreeing(OURS):
            self.assertEqual((self.capability, self.usual), ("NoInputNoOutput", self.agent))
            for member, signature, more in (("RequestAuthorization", "o", ()), ("RequestConfirmation", "ou", (123456,)), ("AuthorizeService", "os", ("180a",))):
                self.assertEqual(await self.ask(member, signature, path(OURS), *more), "yes")
                self.assertEqual(await self.ask(member, signature, path(OTHER), *more), "org.bluez.Error.Rejected")
        self.assertNotEqual(await asyncio.wait_for(self.ask("RequestAuthorization", "o", path(OURS)), 5), "yes")   # it is gone again

    async def test_a_bluez_that_wants_no_agent(self):
        self.stubborn = True
        async with agent.agreeing(OURS):
            pass
        self.daemon.terminate()
        async with agent.agreeing(OURS):   # and none at all
            pass

    async def test_only_the_bond_with_the_station_is_removed(self):
        for adapter, address, paired in (("hci0", OURS, False), ("hci1", OURS, True), ("hci1", OTHER, True)):
            self.bus.export(path(address, adapter), Device(address, adapter, paired))
        scanners = [SimpleNamespace(adapter=name) for name in ("hci0", "hci1", "Kitchen")]
        with mock.patch.object(station.bluetooth, "async_current_scanners", lambda hass: scanners):
            await station.unpair(None, OURS)
            self.assertEqual(self.removed, [path(OURS, "hci1")])
            await asyncio.sleep(0.2)
            await station.unpair(None, OURS)
            self.assertEqual(len(self.removed), 1)


if __name__ == "__main__":
    house.main()
