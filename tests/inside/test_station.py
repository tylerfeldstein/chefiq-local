"""The base station: pairing, what it passes on, how the connection is lost and comes back, and what is left of it. Home Assistant's own Bluetooth
connects to a pretended one through a pretended proxy (chefiq_simulator/station.py)."""

import asyncio
import json
import logging
import time
from unittest import mock

from house import DOMAIN, KEY1, KEY2, ONE, STATION, THREE, TWO, House, main, packets, probes, receive

from custom_components.chefiq_local import station
from custom_components.chefiq_local.diagnostics import async_get_config_entry_diagnostics
from custom_components.chefiq_simulator import Receiver
from custom_components.chefiq_simulator.station import PROBES, Station

from homeassistant.config_entries import SOURCE_USER
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

BASE = probes.key_of(STATION)


class Stations(House):
    async def asyncSetUp(self):
        for name, value in (("FIRST", 0.05), ("LONGEST", 0.2), ("PATIENCE", 1), ("PRESSED", 3)):
            patch = mock.patch.object(station, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        await super().asyncSetUp()
        self.base = Station(STATION)
        self.receiver.stations = {STATION: self.base}
        self.receivers, self.moment = [self.receiver], 0
        self.speaking = asyncio.create_task(self._speak())

    async def asyncTearDown(self):
        self.speaking.cancel()
        await super().asyncTearDown()

    async def _speak(self):
        while True:
            self.base.speak(self.receivers, [])
            await asyncio.sleep(0.02)

    def report(self, address=ONE, number=1, tips=(120, 122, 130, 150), air=300, **more):
        """One report over the connection."""
        self.moment += 1
        self.base.link.told(bytearray(packets.report(address, number, list(tips), air, moment=self.moment, **more)))

    async def pair(self, page, **more):
        self.base.press()
        await page.do("station/pair", address=STATION, **more)
        return await self.until(lambda: next((e for e in page.said("pairing") if e["step"] in ("done", "failed")), None), 20)

    async def paired(self, page=None):
        self.assertEqual((await self.pair(page or self.browser()))["step"], "done")
        await self.until(lambda: self.base.link and self.base.link.told and self.now()["connected"])

    def now(self):
        return next(iter(self.stove.view()["stations"]), None)

    def probe(self, key=KEY1):
        return next(p for p in self.stove.view()["probes"] if p["key"] == key)

    def lost(self):
        return [m for _, m in self.messages if "no word" in m.get("title", "")]

    async def test_pairing_from_the_page(self):
        await self.taken(ONE)
        page = self.browser()
        await page.do("seek")
        await self.until(lambda: self.stove.radio.say()["stations"])
        self.assertEqual({w: self.stove.radio.say()["stations"][0][w] for w in ("address", "key", "pairing", "name")}, {"address": STATION, "key": None, "pairing": False, "name": "iQ Sense 100"})
        await page.do("station/pair", address=STATION.lower())
        await asyncio.sleep(0.7)
        self.assertEqual(([e["step"] for e in page.said("pairing")], self.base.tries), (["waiting"], 0))   # nobody pressed yet, so it is left in peace
        self.base.fails = 2   # as on the real one
        self.base.press()
        await self.until(lambda: len(page.said("pairing")) == 3)
        self.assertEqual(page.said("pairing"), [{"type": "pairing", "step": "waiting", "left": 3}, {"type": "pairing", "step": "connecting"}, {"type": "pairing", "step": "done"}])
        await self.until(lambda: self.now()["connected"])
        self.assertEqual(self.now(), {"key": BASE, "name": "iQ Sense 100", "use": True, "connected": True, "heard": round(self.now()["heard"]), "signal": -58, "via": "Kitchen", "probes": []})
        self.assertEqual((self.stove.now(self.admin)["stations"][0]["address"], "address" in self.stove.now(self.guest)["stations"][0]), (STATION, False))
        self.report()
        self.stove.changed()
        await self.settle()
        self.assertEqual((self.now()["probes"], self.device(BASE).name, self.device(BASE).model), ([KEY1], "iQ Sense 100", "iQ Sense"))
        self.assertEqual((self.state("connected", BASE, "binary_sensor").state, er.async_get(self.hass).async_get(er.async_get(self.hass).async_get_entity_id("sensor", DOMAIN, f"{BASE}_signal")).disabled_by), ("on", "integration"))
        self.assertEqual((await self.pair(self.browser()))["code"], "known")
        self.assertEqual(set(self.base.read), {PROBES})   # nothing private
        self.assertEqual(self.complaints(), [])

    async def test_why_it_did_not_work(self):
        await self.taken(ONE)

        async def why(**more):
            page = self.browser()
            answer = await self.pair(page, **more)
            return answer.get("code")
        with mock.patch.object(self.base, "press"):
            self.assertEqual(await why(), "no_window")
        self.receiver.slots = 0
        self.assertEqual(await why(), "no_slot")
        self.receiver.slots, self.base.fails = 3, 99
        self.assertEqual(await why(), "too_weak")
        self.base.fails, self.receiver.pairs = 0, False
        self.assertEqual(await why(), "cannot_pair")
        self.receiver.pairs = True
        with mock.patch("custom_components.chefiq_simulator.station.OPEN", 0.7), mock.patch.object(self.base, "fails", 1), mock.patch.object(station, "TRIES", 3), \
                mock.patch.object(station, "unpair", lambda *a: asyncio.sleep(1)):
            self.assertEqual(await why(), "refused")   # it closed in the meantime
        self.assertEqual((station.listed(self.entry), self.base.bonds, self.base.link, self.complaints()), ({}, set(), None, []))

    async def test_only_for_those_who_manage_it(self):
        await self.taken(ONE)
        guest = self.browser(self.guest)
        for command, fields in (("station/pair", {"address": STATION}), ("station/change", {"station": BASE}), ("station/remove", {"station": BASE})):
            self.assertEqual(await guest.ask(command, **fields), (False, "unauthorized"))
        self.assertEqual(await self.browser().ask("station/remove", station=BASE), (False, "no_station"))
        self.assertEqual(await self.browser().ask("station/change", station=BASE, use=False), (False, "no_station"))

    async def test_a_page_that_stops_waiting(self):
        await self.taken(ONE)
        page = self.browser()
        await page.do("station/pair", address=STATION)
        page.connection.subscriptions.pop(page.number)()
        self.base.press()
        await asyncio.sleep(1)
        self.assertEqual((self.base.tries, station.listed(self.entry), [e["step"] for e in page.said("pairing")]), (0, {}, ["waiting"]))

    async def test_a_reading_counts_once(self):
        await self.taken(ONE)
        await self.paired()
        self.later += 60
        await self.say(tips=(120, 122, 130, 150), air=300, signal=-90)
        rows = len(self.stove.kitchen.probes[KEY1].trail)
        self.report(signal=-45)
        self.assertEqual((len(self.stove.kitchen.probes[KEY1].trail), self.probe()["signal"], self.probe()["via"]), (rows, -45, "iQ Sense 100"))   # the one that hears it best is shown
        self.assertEqual([(r["name"], r["signal"], r["kind"]) for r in self.probe()["reach"]], [("iQ Sense 100", -45, "station"), ("Kitchen", -90, "proxy")])
        self.later += 60
        self.report(tips=(140, 142, 150, 170), signal=-45)
        self.moment -= 1
        self.later += 60
        self.report(tips=(140, 142, 150, 170), signal=-45)   # the same time once more
        probe = self.stove.kitchen.probes[KEY1]
        self.assertEqual((len(probe.trail), probe.trail[-1][1:], self.probe()["signal"], self.probe()["via"]), (rows + 1, [300, 140, 142, 150, 170], -45, "iQ Sense 100"))
        self.assertEqual((probe.facts["protocol"], probe.facts["sensors"]), ("5.0.0", 4))   # the station does not say these
        self.assertEqual(self.complaints(), [])

    async def test_a_walk_from_the_kitchen_to_the_office(self):
        """Whoever hears it delivers, at once, and the curve has no hole. The receiver in the office is set up when the cook is already running."""
        await self.taken(ONE)
        await self.paired()
        await self.browser().do("start", probe=KEY1, food="beef-roast", alert=125, phones=[])
        trail, via = self.stove.kitchen.probes[KEY1].trail, []
        begin = len(trail)

        async def walk(seconds, *speaks):
            for _ in range(0, seconds, 5):
                self.later += 5
                for speak in speaks:
                    speak()
                await self.settle()
                self.stove.tick()
                via.append(self.probe()["via"])
        message = packets.temperatures(5, ONE, 72, (72, 73, 74, 75))
        await walk(120, lambda: self.report(tips=(72, 73, 74, 75), air=72, signal=-45), lambda: self.receiver.say(ONE, message, signal=-60))
        office = Receiver("Office", 2)
        self.addCleanup(receive(self.hass, office))
        await walk(60, lambda: self.receiver.say(ONE, message, signal=-75), lambda: office.say(ONE, message, signal=-94))
        await walk(120, lambda: office.say(ONE, message, signal=-94))   # it hears it badly, and the others were much better: it still delivers
        await walk(60, lambda: self.report(tips=(72, 73, 74, 75), air=72, signal=-45))
        gaps = [b[0] - a[0] for a, b in zip(trail[begin:], trail[begin + 1:])]
        self.assertLessEqual(max(gaps), 20)
        self.assertGreater(len(gaps), 15)
        self.assertEqual([name for name, before in zip(via, [None, *via]) if name != before], ["iQ Sense 100", "Kitchen", "Office", "iQ Sense 100"])
        self.assertEqual(self.complaints(), [])

    async def test_a_cook_that_only_the_station_hears(self):
        await self.taken(ONE)
        page, phone = self.browser(), await self.phone()
        await page.do("phones/choose", keys=[phone])
        await self.paired()
        await page.do("start", probe=KEY1, food="beef-roast", alert=125, phones=[phone])
        for minute in range(41):
            self.report(tips=[t + 2 * minute for t in (50, 53, 65, 90)], air=300)
            self.stove.tick()
            self.later += 60
        await self.until(lambda: self.loud())
        self.assertEqual(self.stove.kitchen.cooks[KEY1]["stage"], "reached")
        self.assertEqual(self.complaints(), [])

    async def test_a_probe_in_its_dock(self):
        await self.taken(ONE)
        page, phone = self.browser(), await self.phone()
        await page.do("phones/choose", keys=[phone])
        await self.paired()
        self.assertFalse(self.probe()["docked"])   # it was heard a moment ago, so it is out
        await page.do("start", probe=KEY1, food="ham", alert=140, phones=[phone])
        self.later += 60
        self.report()
        rows, cook = len(self.stove.kitchen.probes[KEY1].trail), self.stove.kitchen.cooks[KEY1]["id"]
        for _ in range(30):
            self.later += 60
            self.report(tips=(90, 90, 90, 90), air=90, battery=41, docked=True)
            self.stove.tick()
        await self.settle()
        self.assertEqual((self.probe()["docked"], self.probe()["battery"], self.probe()["quiet"], len(self.stove.kitchen.probes[KEY1].trail)), (True, 41, True, rows))
        self.assertEqual((self.stove.kitchen.cooks[KEY1]["id"], self.stove.kitchen.cooks[KEY1]["stage"], self.lost()), (cook, "cooking", []))   # neither over nor lost
        self.stove.changed()
        self.assertEqual((self.state("battery").state, self.state("middle").state), ("41", "unavailable"))
        self.base.switch(False)
        await self.until(lambda: not self.now()["connected"])
        self.assertIsNone(self.probe()["docked"])   # now nobody knows
        self.stove.tick()
        await self.until(self.lost)
        await self.say()
        self.assertIs(self.probe()["docked"], False)

    async def test_put_away_and_switched_off(self):
        """After the cook: the probe charges, and the base station goes off. Nothing is wrong then, also after a restart."""
        await self.taken(ONE)
        page = self.browser()
        await self.paired()
        self.report(tips=(90, 90, 90, 90), air=90, battery=41, docked=True)
        self.base.switch(False)
        await self.until(lambda: not self.now()["connected"])
        self.later += 3600
        self.stove.tick()
        self.stove.changed()
        self.assertEqual((self.probe()["docked"], self.probe()["battery"], self.state("battery").state, self.lost()), (True, 41, "41", []))
        self.assertAlmostEqual(self.probe()["dock_seen"], time.time() - 3600, delta=60)
        kitchen, saved = self.stove.kitchen, json.loads(json.dumps(self.stove.kitchen.dump()))
        self.stove.radio.voices.clear()   # a new start knows only what was saved
        kitchen.probes[KEY1].docked = kitchen.probes[KEY1].in_dock = None
        self.assertIsNone(self.probe()["docked"])
        kitchen.load(saved, time.time())
        self.assertIs(self.probe()["docked"], True)
        # With food on it this is no knowledge any more: it is missed
        phone = await self.phone()
        await page.do("phones/choose", keys=[phone])
        await page.do("start", probe=KEY1, food="ham", alert=140, phones=[phone])
        self.assertIsNone(self.probe()["docked"])
        self.later += 700
        self.stove.tick()
        await self.until(self.lost)
        await page.do("end", probe=KEY1)
        self.assertIs(self.probe()["docked"], True)
        await self.say()
        self.assertEqual((self.probe()["docked"], self.probe()["dock_seen"]), (False, None))
        self.later += 3600
        self.assertIsNone(self.probe()["docked"])   # it came out, so nobody knows where it went
        self.assertEqual(self.complaints(), [])

    async def test_what_bluetooth_only_remembers_was_not_heard(self):
        """Home Assistant passes on what it knows of a paired device when somebody begins to listen, after a start with the time of the start."""
        await self.taken(ONE)
        await self.paired()
        self.base.switch(False)
        await self.until(lambda: not self.now()["connected"])
        await self.hass.config_entries.async_reload(self.entry.entry_id)
        await self.settle()
        self.assertEqual((self.now()["connected"], self.now()["heard"]), (False, None))
        self.base.switch(True)
        await self.until(lambda: self.now()["heard"] and self.now()["connected"])
        self.assertEqual(self.complaints(), [])

    async def test_strangers_are_offered(self):
        await self.taken(ONE)
        page = self.browser()
        await self.paired(page)
        self.report(TWO, 2, tips=(70, 71, 72, 73), air=74)
        self.report(THREE, 3, docked=True)
        two, three = (next(f for f in self.stove.radio.heard() if f["address"] == a) for a in (TWO, THREE))
        self.assertEqual({w: two[w] for w in ("suggests", "tips", "signal", "via", "key", "docked")}, {"suggests": {"number": 2, "name": "Probe 2"}, "tips": [70, 71, 72, 73], "signal": -45, "via": "iQ Sense 100", "key": None, "docked": False})
        self.assertEqual({w: three[w] for w in ("tips", "signal", "via", "docked")}, {"tips": [None] * 4, "signal": None, "via": "iQ Sense 100", "docked": True})
        self.later += 40
        self.stove.tick()
        self.assertEqual([f["address"] for f in self.stove.radio.heard()], [THREE])   # of one in the dock it speaks every half minute only
        self.assertEqual(self.now()["probes"], [])
        await page.do("probe/add", address=TWO, number=2)
        await self.settle()
        self.report(TWO, 2)
        self.assertEqual((self.now()["probes"], self.probe(KEY2)["tips"]), ([KEY2], [120, 122, 130, 150]))
        self.assertEqual(self.complaints(), [])

    async def test_it_goes_and_comes_back(self):
        await self.taken(ONE)
        await self.paired()
        with self.assertLogs("custom_components.chefiq_local.station", logging.INFO) as log:
            self.base.switch(False)
            await self.until(lambda: not self.now()["connected"])
            self.assertEqual(self.state("connected", BASE, "binary_sensor").state, "off")
            self.base.tries = 0
            await asyncio.sleep(2)
            self.assertEqual(self.base.tries, 0)   # nobody hears it, and what is off does not answer
            self.base.opened, self.base.fails = None, 3   # it lets us in although it does not pair at the moment
            self.base.switch(True)
            await self.until(lambda: self.now()["connected"])
            self.assertLess(self.base.tries, 8)
        self.assertEqual([line.split(":", 2)[2] for line in log.output], ["The base station iQ Sense 100 is not connected. Home Assistant connects again when it is heard", "The base station iQ Sense 100 is connected again"])
        await self.until(lambda: self.base.link.told)
        self.report()
        self.assertEqual(self.complaints(), [])

    async def test_a_try_that_breaks_off_does_not_end_the_next_one(self):
        """BlueZ often needs two tries. The first one says that the connection is gone, when the second one has made it already."""
        await self.taken(ONE)
        await self.paired()
        self.base.switch(False)
        await self.until(lambda: not self.now()["connected"])
        changes, self.base.tries, self.base.breaks = [], 0, 1
        with mock.patch.object(self.stove.stations[BASE], "_changed", lambda: changes.append(self.stove.stations[BASE].connected)):
            self.base.switch(True)
            await self.until(lambda: changes)
            await asyncio.sleep(0.5)
        self.assertEqual((changes, self.base.tries, self.base.breaks), ([True], 1, 0))
        self.assertEqual(self.complaints(), [])

    async def cooks(self, seconds):
        """The probe is out, and the station says so all the time. The answer: what the entity of the connection said in the meantime."""
        said, entity_id = [], self.state("connected", BASE, "binary_sensor").entity_id
        end = self.hass.bus.async_listen("state_changed", lambda e: e.data["entity_id"] == entity_id and said.append(e.data["new_state"].state))
        until = asyncio.get_running_loop().time() + seconds
        while asyncio.get_running_loop().time() < until:
            if self.base.link and self.base.link.told:
                self.report()
                self.stove.tick()
            await asyncio.sleep(0.03)
        end()
        return said

    async def test_it_stays_on_while_somebody_cooks(self):
        """It switches itself off some time after a connection, so there is a new one before that, and nobody sees it."""
        await self.taken(ONE)
        with mock.patch.multiple(station, RENEW=0.4, IN_USE=0.3, LOOK=0.05):
            await self.paired()
            self.base.switch(True)
            self.base.sleeps, self.base.tries = 1, 0
            self.base.link.lost()   # so that the numbers above count from here
            await self.until(lambda: self.base.tries and self.now()["connected"] and self.base.link.told)
            changes = []
            patch = mock.patch.object(self.stove.stations[BASE], "_changed", lambda: changes.append(self.base.on))
            patch.start()
            with self.assertNoLogs("custom_components.chefiq_local", logging.INFO):
                self.assertEqual(await self.cooks(3), [])
            patch.stop()
            self.assertEqual((self.base.on, self.now()["connected"], changes), (True, True, []))
            self.assertGreaterEqual(self.base.tries, 5)
            # In its dock: now it may go, and it is not kept from it
            await self.until(lambda: self.base.link and self.base.link.told)   # not between two connections
            tries = self.base.tries
            self.report(docked=True)
            await self.until(lambda: not self.base.on)
            self.assertLessEqual(self.base.tries, tries + 1)
            await self.until(lambda: not self.now()["connected"])
            self.stove.changed()
            self.assertEqual(self.state("connected", BASE, "binary_sensor").state, "off")
            # Somebody presses its power button. The probe comes out late, when the connection is older than that already
            self.base.switch(True)
            await self.until(lambda: self.now()["connected"] and self.base.link.told)
            await asyncio.sleep(0.6)
            self.assertEqual(await self.cooks(1.5), [])
            self.assertTrue(self.base.on)
        self.assertEqual(self.complaints(), [])

    async def test_a_new_connection_that_fails_is_a_loss(self):
        await self.taken(ONE)
        with mock.patch.multiple(station, RENEW=0.3, IN_USE=5, LOOK=0.05), self.assertLogs("custom_components.chefiq_local.station", logging.INFO) as log:
            await self.paired()
            self.report()
            self.base.fails = 99
            await self.until(lambda: not self.now()["connected"])
            self.stove.changed()
            self.assertEqual(self.state("connected", BASE, "binary_sensor").state, "off")
            self.base.fails = 0
            await self.until(lambda: self.now()["connected"])
        self.assertEqual([line.split(" iQ Sense 100 ")[1] for line in log.output], ["is not connected. Home Assistant connects again when it is heard", "is connected again"])

    async def test_one_that_does_not_come_back(self):
        """Home Assistant forgets who did not broadcast for a while. It has to hear it again first."""
        await self.taken(ONE)
        with mock.patch.multiple(station, RENEW=0.3, IN_USE=5, LOOK=0.05, AGAIN=0.2):
            await self.paired()
            self.report()
            with mock.patch.object(station.bluetooth, "async_ble_device_from_address", lambda *a, **k: None):
                await self.until(lambda: not self.now()["connected"])
            await self.until(lambda: self.now()["connected"])
            self.assertIsNotNone(self.base.link)
        self.assertEqual(self.complaints(), [])

    async def test_name_use_and_unpair(self):
        await self.taken(ONE)
        page = self.browser()
        await self.paired(page)
        await page.do("station/change", station=BASE, name="Oven")
        await self.settle()
        self.assertEqual((self.now()["name"], self.device(BASE).name, self.now()["connected"]), ("Oven", "Oven", True))
        await page.do("station/change", station=BASE, use=False)
        await self.until(lambda: not self.base.link)
        self.base.tries = 0
        await asyncio.sleep(0.6)
        self.assertEqual((self.base.tries, self.now()["use"], self.now()["connected"], self.now()["name"]), (0, False, False, "Oven"))
        await self.until(lambda: self.now()["signal"] == -58)   # it is still heard
        for use in (True, False, True):   # somebody plays with the switch
            await page.do("station/change", station=BASE, use=use)
        await self.until(lambda: self.now()["connected"])
        await page.do("station/remove", station=BASE)
        await self.until(lambda: not self.base.link and not self.base.bonds)
        await self.settle()
        self.assertEqual((self.now(), self.device(BASE), self.state("connected", BASE, "binary_sensor"), self.stove.radio.relays), (None, None, None, {}))
        self.assertEqual(self.complaints(), [])

    async def test_reload_unload_and_remove_leave_nothing(self):
        await self.taken(ONE)
        await self.paired()

        def tasks():
            return [t.get_name() for t in asyncio.all_tasks() if "base station" in t.get_name() or "pairing" in t.get_name()]
        for _ in range(3):
            await self.hass.config_entries.async_reload(self.entry.entry_id)
            await self.until(lambda: self.now()["connected"])
        self.assertEqual((len(tasks()), self.base.bonds), (1, {self.receiver.source}))
        await self.hass.config_entries.async_unload(self.entry.entry_id)
        await self.settle()
        self.assertEqual((tasks(), self.base.link, self.base.bonds), ([], None, {self.receiver.source}))
        await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.until(lambda: self.now()["connected"])
        await self.hass.config_entries.async_remove(self.entry.entry_id)
        await self.settle()
        self.assertEqual((tasks(), self.base.link, self.issues()), ([], None, {}))
        self.assertEqual(self.complaints(), [])

    async def test_home_assistant_stops(self):
        await self.taken(ONE)
        await self.paired()
        await self.stop()
        self.assertIsNone(self.base.link)
        await self.start()
        self.receiver.stations, self.receivers[:] = {STATION: self.base}, [self.receiver]
        await self.until(lambda: self.now()["connected"])
        self.assertEqual(self.complaints(), [])

    async def test_one_that_was_reset(self):
        await self.taken(ONE)
        page = self.browser()
        await self.paired(page)
        self.base.opened = None
        self.base.bonds.clear()
        self.base.link.lost()
        await self.until(lambda: self.stove.stations[BASE].failures >= 5, 20)
        self.stove.tick()
        self.assertEqual(self.issues(), {})
        self.stove.stations[BASE].since -= 1000
        self.stove.tick()
        self.assertEqual(list(self.issues()), [f"station_stuck_{BASE}"])
        self.assertEqual(self.issues()[f"station_stuck_{BASE}"].translation_placeholders, {"name": "iQ Sense 100"})
        await self.paired(self.browser())
        self.stove.tick()
        self.assertEqual((self.issues(), len(station.listed(self.entry))), ({}, 1))

    async def test_two_receivers_and_the_bond_is_with_one(self):
        """The other one hears it better, but the station hangs up on it."""
        await self.taken(ONE)
        await self.paired()
        near = Receiver("Hallway", 2)
        near.stations = self.receiver.stations
        self.addCleanup(receive(self.hass, near))
        self.receivers.insert(0, near)
        self.base.opened = None
        self.base.switch(False)
        await asyncio.sleep(0.2)
        self.base.switch(True)
        await self.until(lambda: self.now()["connected"], 20)
        self.assertIs(self.base.link.receiver, self.receiver)

    async def test_from_settings(self):
        await self.taken(ONE)
        flows = self.hass.config_entries.subentries

        async def ask():
            return await flows.async_init((self.entry.entry_id, "station"), context={"source": SOURCE_USER})
        form = await ask()
        self.assertEqual((form["type"], form["step_id"]), ("form", "user"))
        going = await flows.async_configure(form["flow_id"], {})
        self.assertEqual((going["type"], going["progress_action"]), ("progress", "pair"))
        await asyncio.sleep(3.6)
        failed = await flows.async_configure(form["flow_id"])
        self.assertEqual((failed["type"], failed["step_id"], failed["errors"]), ("form", "paired", {"base": "no_window"}))
        self.base.press()
        again = await flows.async_configure(form["flow_id"], {})
        self.assertEqual(again["type"], "progress")
        await self.until(lambda: self.base.bonds and not self.base.link)
        await asyncio.sleep(0.1)
        done = await flows.async_configure(form["flow_id"])
        self.assertEqual((done["type"], done["title"], done["unique_id"]), ("create_entry", "iQ Sense 100", STATION))
        await self.until(lambda: self.now() and self.now()["connected"])
        one = station.listed(self.entry)[BASE]
        change = await flows.async_init((self.entry.entry_id, "station"), context={"source": "reconfigure", "subentry_id": one.subentry_id})
        self.assertEqual((await flows.async_configure(change["flow_id"], {"name": "Grill", "use": False}))["reason"], "reconfigure_successful")
        await self.until(lambda: not self.base.link)
        self.assertEqual(dict(station.listed(self.entry)[BASE].data), {"address": STATION, "name": "Grill", "use": False})
        # One that is there already, but not connected, gets a new bond
        form = await ask()
        await flows.async_configure(form["flow_id"], {})
        self.base.press()
        self.base.bonds.clear()
        await self.until(lambda: self.base.bonds and not self.base.link)
        await asyncio.sleep(0.1)
        self.assertEqual((await flows.async_configure(form["flow_id"]))["reason"], "paired_again")
        self.assertEqual(self.complaints(), [])

    async def test_the_diagnostics_say_nothing_private(self):
        await self.taken(ONE)
        await self.paired()
        self.report()
        self.report(docked=True)
        report = await async_get_config_entry_diagnostics(self.hass, self.entry)
        said = report["paired_stations"][0]
        self.assertEqual((said["probes"], [one["tag"] for one in said["not_understood"]]), (1, ["0x0012", "0x001d", "0x0026", "0x0027"]))
        self.assertTrue(said["reports"] == said["understood"] > 0)
        text = json.dumps(report).lower()
        for secret in (ONE, STATION, KEY1, BASE, "invented", "iq sense", "kitchen"):
            self.assertNotIn(secret.lower(), text)


class Pretended(House):
    async def test_the_station_of_the_simulator(self):
        """As somebody uses it who works on the page: a thermometer that only the base station hears, and one in its dock."""
        self.end_receiver()
        self.assertTrue(await async_setup_component(self.hass, "chefiq_simulator", {"chefiq_simulator": {"receivers": ["Hallway", "Cellar"], "station": True, "thermometers": [
            {"name": "Probe 1", "address": ONE, "far": True, "radius": 4, "into": 1200}, {"name": "Probe 2", "address": TWO, "heard": False}]}}))
        page = self.browser()
        await self.hass.config_entries.flow.async_configure((await self.hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}))["flow_id"], {})
        await page.do("seek")
        await page.do("station/pair", address=STATION)
        await self.hass.services.async_call("chefiq_simulator", "station", {"press": True})
        await self.until(lambda: [e for e in page.said("pairing") if e["step"] == "done"], 20)
        await self.until(lambda: len(self.stove.radio.heard()) == 2)
        self.assertEqual([(f["address"], f["docked"], f["via"]) for f in self.stove.radio.heard()], [(ONE, False, "iQ Sense 100"), (TWO, True, "iQ Sense 100")])
        await page.do("probe/add", address=ONE)
        await self.until(lambda: self.stove.kitchen.probes[KEY1].trail)
        self.assertGreater(self.stove.kitchen.probes[KEY1].last()[1], 200)
        await self.hass.services.async_call("chefiq_simulator", "station", {"on": False})
        await self.until(lambda: not self.stove.stations[BASE].connected)
        self.assertEqual(self.complaints(), [])


if __name__ == "__main__":
    main()
