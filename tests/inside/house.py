"""An empty Home Assistant in memory with everything real in it: Bluetooth with a pretended receiver, the config flows, the registries, the
websocket commands, and the integration of the app with phones whose messages arrive at a small server in here. Nothing outside is reached.
"""

import asyncio
import json
import logging
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path(tempfile.mkdtemp())   # one for all tests, because Python loads a module only once
for part in ("custom_components/chefiq_local", "tests/simulator/custom_components/chefiq_simulator"):
    shutil.copytree(ROOT / part, CONFIG / "custom_components" / Path(part).name, ignore=shutil.ignore_patterns("__pycache__"))
FRONTEND = CONFIG / "custom_components/chefiq_local/frontend"
FRONTEND.mkdir(exist_ok=True)
for file in ("page.js", "card.js"):
    (FRONTEND / file).touch()
sys.path.insert(0, str(CONFIG))
sys.dont_write_bytecode = True

from aiohttp import ClientSession, web   # noqa: E402
from custom_components.chefiq_local import const, probes   # noqa: E402
from custom_components.chefiq_simulator import STATION, Receiver, packets, receive   # noqa: E402

from homeassistant import auth, bootstrap, loader   # noqa: E402
from homeassistant.components import websocket_api   # noqa: E402
from homeassistant.config_entries import SOURCE_USER, ConfigEntries   # noqa: E402
from homeassistant.core import HomeAssistant   # noqa: E402
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir   # noqa: E402
from homeassistant.setup import async_setup_component   # noqa: E402
from homeassistant.util.unit_system import METRIC_SYSTEM, US_CUSTOMARY_SYSTEM   # noqa: E402

DOMAIN = const.DOMAIN
ONE, TWO, THREE = (f"AA:BB:CC:00:00:0{i}" for i in (1, 2, 3))
KEY1, KEY2 = probes.key_of(ONE), probes.key_of(TWO)
CLOCK = time.time


class Browser:
    """The websocket of one browser, as Home Assistant handles it."""

    def __init__(self, hass, user):
        self.sent, self.number = [], 0
        self.connection = websocket_api.ActiveConnection(logging.getLogger("browser"), hass, self._hear, user, None, "test")

    def _hear(self, message):
        self.sent.append(json.loads(message) if isinstance(message, (bytes, str)) else message)

    async def ask(self, command, **fields):
        """(whether it went well, the answer or the code of the refusal)"""
        self.number += 1
        number = self.number
        self.connection.async_handle({"id": number, "type": f"{DOMAIN}/{command}", **fields})
        for _ in range(300):
            if found := next((m for m in self.sent if m["id"] == number and m["type"] == "result"), None):
                return found["success"], found.get("result") if found["success"] else found["error"]["code"]
            await asyncio.sleep(0.01)
        raise AssertionError(f"{command} was not answered")

    async def do(self, command, **fields):
        """The answer of what has to go well."""
        well, answer = await self.ask(command, **fields)
        assert well, f"{command}: {answer}"
        return answer

    def said(self, kind):
        return [m["event"] for m in self.sent if m["type"] == "event" and m["event"]["type"] == kind]


class House(unittest.IsolatedAsyncioTestCase):
    metric = False

    async def asyncSetUp(self):
        self.later = 0   # seconds that the clock is ahead
        patch = mock.patch("time.time", lambda: CLOCK() + self.later)
        patch.start()
        self.addCleanup(patch.stop)
        self.log = []
        handler = logging.Handler(logging.WARNING)
        handler.emit = lambda record: self.log.append((record.levelname, record.name, record.getMessage()))
        logging.getLogger().addHandler(handler)
        self.addCleanup(logging.getLogger().removeHandler, handler)
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        os.symlink(CONFIG / "custom_components", f"{self.folder}/custom_components")
        self.messages = []
        app = web.Application()
        app.router.add_post("/{phone}", self._phone)
        self.server = web.AppRunner(app)
        await self.server.setup()
        await web.TCPSite(self.server, "127.0.0.1", 0).start()
        self.push = "http://127.0.0.1:{}".format(self.server.addresses[0][1])
        # Home Assistant's own session looks for names in the network, and here is none
        self.session = ClientSession()
        patch = mock.patch("homeassistant.components.mobile_app.notify.async_get_clientsession", lambda hass: self.session)
        patch.start()
        self.addCleanup(patch.stop)
        await self.start()

    async def asyncTearDown(self):
        await self.stop()
        await self.session.close()
        await self.server.cleanup()

    async def start(self):
        self.hass = hass = HomeAssistant(self.folder)
        hass.config.skip_pip = True
        hass.config.units = METRIC_SYSTEM if self.metric else US_CUSTOMARY_SYSTEM
        loader.async_setup(hass)
        hass.config_entries = ConfigEntries(hass, {})
        await bootstrap.async_load_base_functionality(hass)
        hass.auth = await auth.auth_manager_from_config(hass, [], [])
        users = {u.name: u for u in await hass.auth.async_get_users()}
        self.admin = users.get("Admin") or await hass.auth.async_create_user("Admin", group_ids=["system-admin"])
        self.guest = users.get("Guest") or await hass.auth.async_create_user("Guest", group_ids=["system-users"])
        for component in ("http", "repairs", "diagnostics", "bluetooth", "mobile_app", DOMAIN):
            self.assertTrue(await async_setup_component(hass, component, {}), component)
        self.receiver = Receiver("Kitchen")
        self.end_receiver = receive(hass, self.receiver)
        with mock.patch("homeassistant.components.http.server.HomeAssistantHTTP.start", mock.AsyncMock()):
            await hass.async_start()
        await self.settle()

    async def stop(self):
        self.end_receiver()
        await self.hass.async_stop(force=True)

    async def settle(self):
        await self.hass.async_block_till_done()

    async def until(self, true, seconds=8):
        for _ in range(round(seconds / 0.02)):
            if found := true():
                return found
            await asyncio.sleep(0.02)
        raise AssertionError(f"It did not happen in {seconds} s. {self.complaints()}")

    # ---- the thermometers ----

    async def say(self, address=ONE, name=None, tips=(72, 73, 74, 75), air=72, protocol=5, message=None, signal=-65):
        """One packet: its name if there is one, or its temperatures."""
        message = message or (packets.name(protocol, name) if name else packets.temperatures(protocol, address, air, tips))
        self.receiver.say(address, message, signal=signal)
        await self.settle()

    async def taken(self, *addresses):
        """Takes in these thermometers, numbered from 1, as a person does it."""
        addresses = addresses or (ONE,)
        for number, address in enumerate(addresses, 1):
            await self.say(address, name=f"Probe {number}")
            await self.answer(self.flow(address))
        self.assertEqual([one.data["address"] for one in probes.listed(self.entry).values()], list(addresses))

    async def cook_to(self, last, first=45, minutes=60, address=ONE, air=300):
        for minute in range(minutes + 1):
            core = first + (last - first) * minute / minutes
            await self.say(address, tips=(core, core + 3, core + 15, core + 40), air=air)
            self.stove.tick()
            self.later += 60
        await self.settle()

    # ---- what a person does in Settings ----

    @property
    def entry(self):
        return probes.the_entry(self.hass)

    @property
    def stove(self):
        return self.entry.runtime_data

    def flows(self):
        return self.hass.config_entries.flow.async_progress_by_handler(DOMAIN)

    def flow(self, address):
        return next(f["flow_id"] for f in self.flows() if f["context"].get("unique_id") == address)

    async def answer(self, flow_id, given=None):
        result = await self.hass.config_entries.flow.async_configure(flow_id, given or {})
        await self.settle()
        return result

    async def seek(self):
        """Opens "Add thermometer"."""
        return await self.hass.config_entries.subentries.async_init((self.entry.entry_id, "probe"), context={"source": SOURCE_USER})

    async def sought(self, flow_id, given=None):
        result = await self.hass.config_entries.subentries.async_configure(flow_id, given)
        await self.settle()
        return result

    def browser(self, user=None):
        return Browser(self.hass, user or self.admin)

    # ---- the phones ----

    async def _phone(self, request):
        self.messages.append((request.match_info["phone"], await request.json()))
        return web.json_response({"rateLimits": {"successful": 1, "errors": 0, "total": 1, "maximum": 500, "remaining": 499, "resetsAt": "2100-01-01T00:00:00Z"}}, status=201)

    async def phone(self, name="Phone"):
        """The key of a phone that signed in with the app."""
        result = await self.hass.config_entries.flow.async_init("mobile_app", context={"source": "registration"}, data={
            "app_id": "app", "app_name": "Home Assistant", "app_version": "1", "device_name": name, "manufacturer": "Apple", "model": "iPhone", "os_name": "iOS", "os_version": "27",
            "supports_encryption": False, "webhook_id": f"hook-{name}", "user_id": self.admin.id, "device_id": f"device-{name}",
            "app_data": {"push_token": "token", "push_url": f"{self.push}/{name.split()[0]}"}})
        await self.settle()
        return result["result"].entry_id

    def loud(self, phone=None):
        return [m for who, m in self.messages if "sound" in m["data"].get("push", {}) and phone in (None, who)]

    # ---- what can be seen ----

    def state(self, word, key=KEY1, platform="sensor"):
        entity_id = er.async_get(self.hass).async_get_entity_id(platform, DOMAIN, f"{key}_{word}")
        return self.hass.states.get(entity_id) if entity_id else None

    def device(self, key=KEY1):
        return next((d for d in dr.async_entries_for_config_entry(dr.async_get(self.hass), self.entry.entry_id) if (DOMAIN, key) in d.identifiers), None) if self.entry else None

    def issues(self):
        return {name: issue for (domain, name), issue in ir.async_get(self.hass).issues.items() if domain == DOMAIN and issue.active}

    def complaints(self):
        """What was written into the log about the integration."""
        return [line for line in self.log if DOMAIN in " ".join(line) and "has not been tested by Home Assistant" not in line[2]]


def main():
    """Ends at once: integrations that Home Assistant looked into leave threads behind that never do."""
    result = unittest.main("__main__", exit=False).result
    sys.stdout.flush()
    os._exit(not result.wasSuccessful())


__all__ = ["CLOCK", "DOMAIN", "FRONTEND", "KEY1", "KEY2", "ONE", "ROOT", "STATION", "THREE", "TWO", "House", "main", "packets", "probes", "receive"]
