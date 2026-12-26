"""Restarts, reloads and everything that can be missing or broken."""

import gc
import json
import os
import time
from unittest import mock

from house import DOMAIN, FRONTEND, KEY1, ONE, STATION, TWO, House, main, packets, probes, receive

from custom_components.chefiq_local import store
from custom_components.chefiq_local.const import PAGES, SEEKERS
from custom_components.chefiq_local.diagnostics import async_get_config_entry_diagnostics
from custom_components.chefiq_local.radio import Radio
from custom_components.chefiq_local.stove import Stove

from homeassistant.components import frontend
from homeassistant.components.repairs import DOMAIN as REPAIRS
from homeassistant.setup import async_setup_component


def alive(hass):
    """How many of ours are still held by anybody: a listener or a timer that was forgotten holds one."""
    gc.collect()
    return sum(isinstance(thing, (Radio, Stove)) and thing.hass is hass for thing in gc.get_objects())


class Robust(House):
    def listeners(self):
        """Everything of ours that is called when something happens, to find what was forgotten."""
        timers = [h for h in self.hass.loop._scheduled if not h.cancelled() and "chefiq_local" in repr(h)]
        return {"timers": len(timers), "bus": self.hass.bus.async_listeners().get("mobile_app_notification_action", 0), "alive": alive(self.hass)}

    async def test_a_restart_in_the_middle_of_a_cook(self):
        await self.taken(ONE)
        await self.browser().do("start", probe=KEY1, food="beef-roast", alert=125)
        await self.cook_to(90, minutes=20)
        before = json.loads(json.dumps(self.stove.kitchen.dump()))
        await self.stop()
        self.assertTrue(os.path.exists(f"{self.folder}/.storage/{DOMAIN}"))
        await self.start()
        after = self.stove.kitchen.dump()
        self.assertEqual((after["cooks"][KEY1]["id"], after["cooks"][KEY1]["alert"]), (before["cooks"][KEY1]["id"], 125))
        self.assertEqual(after["probes"][KEY1]["trail"][:len(before["probes"][KEY1]["trail"])], before["probes"][KEY1]["trail"])
        self.assertEqual(self.state("stage").state, "cooking")
        await self.cook_to(130, first=90, minutes=10)
        self.assertEqual(self.stove.kitchen.cooks[KEY1]["stage"], "reached")
        self.assertEqual(self.complaints(), [])

    async def test_reload_unload_and_remove_leave_nothing(self):
        await self.taken(ONE)
        page = self.browser()
        await page.do("subscribe")
        await page.do("seek")
        await page.do("start", probe=KEY1, food="ham")
        first = self.listeners()
        self.assertEqual(first["alive"], 2)
        for _ in range(3):
            await self.hass.config_entries.async_reload(self.entry.entry_id)
            await self.settle()
        self.assertEqual({**self.listeners(), "timers": 0}, {**first, "timers": 0})
        self.assertEqual(self.stove.kitchen.cooks[KEY1]["food"], "ham")
        self.assertEqual(len(page.said("away")), 6)   # each time for the page and for its search
        self.assertGreaterEqual(len(page.said("menu")), 4)   # and it goes on by itself
        await self.hass.config_entries.async_unload(self.entry.entry_id)
        await self.settle()
        self.assertEqual(self.listeners(), {"timers": 0, "bus": first["bus"] - 1, "alive": 0})
        self.assertNotIn("cook", self.hass.data["frontend_panels"])
        self.assertEqual(await page.ask("out", probe=KEY1), (False, "not_loaded"))
        await self.hass.config_entries.async_setup(self.entry.entry_id)
        await self.hass.config_entries.async_remove(self.entry.entry_id)
        await self.settle()
        self.assertEqual((os.path.exists(f"{self.folder}/.storage/{DOMAIN}"), self.issues(), self.state("middle"), self.device()), (False, {}, None, None))
        self.assertEqual((len(self.hass.data[PAGES]), len(self.hass.data[SEEKERS])), (1, 1))
        for unsubscribe in page.connection.subscriptions.values():
            unsubscribe()
        self.assertEqual((self.hass.data[PAGES], self.hass.data[SEEKERS]), (set(), set()))
        await self.say(name="Probe 1")
        self.assertEqual(len(self.flows()), 1)   # it is offered again
        self.assertEqual(self.complaints(), [])

    async def test_a_thermometer_is_removed_while_it_cooks(self):
        await self.taken(ONE, TWO)
        page = self.browser()
        await page.do("start", probe=KEY1, food="ham")
        await self.cook_to(100, minutes=10)
        await page.do("probe/remove", probe=KEY1)
        await self.settle()
        self.stove.tick()
        self.assertEqual((self.stove.kitchen.cooks, self.stove.kitchen.past[0]["name"], self.device()), ({}, "Probe 1", None))
        self.assertEqual(await page.ask("out", probe=KEY1), (False, "over"))
        self.assertEqual(self.complaints(), [])

    async def test_no_receiver(self):
        await self.taken(ONE)
        self.end_receiver()
        self.stove.tick()
        self.assertEqual(self.issues(), {})   # a proxy may need a moment after a start
        self.stove.began -= 200
        self.stove.tick()
        self.assertEqual(list(self.issues()), ["no_receiver"])
        self.end_receiver = receive(self.hass, self.receiver)
        self.stove.tick()
        self.assertEqual(self.issues(), {})

    async def test_a_new_firmware_that_nobody_knows(self):
        await self.taken(ONE)
        unknown = bytes.fromhex("0190") + bytes(16)
        await self.say(message=unknown)
        self.later += 200
        self.stove.tick()
        self.assertEqual(self.issues(), {})
        self.later += 200
        await self.say(message=unknown)
        self.stove.tick()
        self.assertEqual(list(self.issues()), [f"unknown_packets_{KEY1}"])
        report = await async_get_config_entry_diagnostics(self.hass, self.entry)
        self.assertIn({"type": 1, "version": "9.0.0", "length": 18, "times": 2}, report["probes"][0]["packets"]["counts"])
        await self.say()
        self.stove.tick()
        self.assertEqual(self.issues(), {})

    async def test_the_diagnostics_say_nobodys_name(self):
        await self.taken(ONE)
        page, key = self.browser(), await self.phone("Somebodys iPhone")
        await page.do("phones/choose", keys=[key])
        await self.settle()
        await page.do("probe/change", probe=KEY1, name="Grandmother")
        await self.settle()
        await page.do("start", probe=KEY1, food="ham", phones=[key])
        await page.do("mark", probe=KEY1, kind="other", text="A secret spice")
        for battery in (90, 90, 80):
            await self.say(message=packets.status(5, ONE, battery))
        await self.cook_to(100, minutes=5)
        for _ in range(2):
            self.receiver.say(STATION, packets.STATION, name="iQ Sense 100")
        report = await async_get_config_entry_diagnostics(self.hass, self.entry)
        text = json.dumps(report).lower()
        for secret in (ONE, ONE.replace(":", ""), "grandmother", "iphone", key, "admin", self.admin.id, "spice", "kitchen", "iq sense"):
            self.assertNotIn(secret.lower(), text)
        states = report["probes"][0]["packets"]["status"]
        self.assertEqual([(s["packet"][:20], s["times"]) for s in states], [("0350" + "0" * 12 + "5a15", 2), ("0350" + "0" * 12 + "5015", 1)])
        self.assertGreaterEqual(len(report["probes"][0]["packets"]["temperatures"]), 5)

    async def test_a_phone_that_is_gone(self):
        await self.taken(ONE)
        page, key = self.browser(), await self.phone("Old phone")
        await page.do("phones/choose", keys=[key])
        await self.settle()
        await self.hass.config_entries.async_remove(key)
        self.stove.began -= 200
        self.stove.tick()
        self.assertEqual(list(self.issues()), [f"phone_gone_{key}"])
        self.assertTrue((await page.do("phones"))["phones"][0]["gone"])
        flows = self.hass.data[REPAIRS].flow_manager
        flow = await flows.async_init(DOMAIN, data={"issue_id": f"phone_gone_{key}"})
        self.assertEqual(flow["description_placeholders"], {"phone": "Old phone"})
        await flows.async_configure(flow["flow_id"], {})
        await self.settle()
        self.stove.tick()
        self.assertEqual((self.entry.options["phones"], self.issues()), ({}, {}))

    async def test_a_broken_file(self):
        await self.taken(ONE)
        path = f"{self.folder}/.storage/{DOMAIN}"
        for content in ({"version": 2, "minor_version": 1, "key": DOMAIN, "data": {"probes": 5}}, {"version": 99, "minor_version": 1, "key": DOMAIN, "data": {}}):
            await self.hass.config_entries.async_unload(self.entry.entry_id)
            with open(path, "w") as file:
                json.dump(content, file)
            self.assertTrue(await self.hass.config_entries.async_setup(self.entry.entry_id))
            await self.settle()
            self.assertTrue(os.path.exists(self.issues()["store_broken"].translation_placeholders["file"]))
        await self.browser().do("start", probe=KEY1, food="ham")
        await self.hass.config_entries.async_unload(self.entry.entry_id)
        with open(path, "w") as file:   # and one that is not even JSON
            file.write("{")
        self.assertTrue(await self.hass.config_entries.async_setup(self.entry.entry_id))
        self.assertEqual(self.stove.kitchen.cooks, {})

    async def test_what_was_stored_before_it_was_published(self):
        await self.taken(ONE)
        await self.hass.config_entries.async_unload(self.entry.entry_id)
        now = round(time.time())
        cook = {"id": "left-1", "probe": "left", "food": "ham", "by": "Somebody", "began": now - 5000, "out": None, "alert": 140, "pulled": None, "ended": now - 100, "peak": 141, "spot": 0,
                "marks": [], "rest": None, "gaps": [], "curve": [[0, 300, 40, 41, 42, 43]]}
        with open(f"{self.folder}/.storage/{DOMAIN}", "w") as file:
            json.dump({"version": 1, "minor_version": 1, "key": DOMAIN, "data": {
                "probes": {"left": {"address": ONE, "trail": [[now, 300, 50, 51, 52, 53]], "heard": now, "battery": 80}}, "cooks": {}, "past": [cook]}}, file)
        await self.hass.config_entries.async_setup(self.entry.entry_id)
        self.assertEqual((self.stove.kitchen.past[0]["probe"], self.stove.kitchen.probes[KEY1].battery), (KEY1, 80))

    async def test_the_clock_is_set_back(self):
        await self.taken(ONE)
        await self.browser().do("start", probe=KEY1, food="ham", alert=140)
        await self.cook_to(100, minutes=20)
        self.later -= 7200
        self.stove.tick()
        await self.say(tips=(101, 102, 103, 104), air=300)
        probe = self.stove.now(self.admin)["probes"][0]
        self.assertEqual((probe["quiet"], round(probe["core"])), (False, 100))
        self.assertAlmostEqual(time.time() - self.stove.kitchen.cooks[KEY1]["began"], 1260, delta=70)

    async def test_readings_that_never_stop_are_stored(self):
        await self.taken(ONE)
        path = f"{self.folder}/.storage/{DOMAIN}"
        self.assertFalse(os.path.exists(path))
        self.stove.store.due = 0

        def said():
            self.later += 16
            self.receiver.say(ONE, packets.temperatures(5, ONE, 300, (50, 51, 52, 53 + self.later % 7)))
            return os.path.exists(path)
        with mock.patch.object(store, "OTHERWISE", 0.3):
            await self.until(said)

    async def test_an_address_of_the_page_that_is_taken(self):
        frontend.async_register_built_in_panel(self.hass, "iframe", sidebar_title="Mine", frontend_url_path="cook")
        await self.taken(ONE)
        page = self.browser()
        await page.do("subscribe")
        self.assertEqual((page.said("menu")[0]["page"], self.hass.data["frontend_panels"]["chefiq-local"].component_name), ("chefiq-local", "custom"))

    async def test_without_the_files_of_the_page(self):
        os.rename(FRONTEND, f"{FRONTEND}.away")
        self.addCleanup(os.rename, f"{FRONTEND}.away", FRONTEND)
        await self.taken(ONE)
        self.assertEqual(self.entry.state.value, "loaded")
        self.assertNotIn("cook", self.hass.data["frontend_panels"])

    async def test_the_simulator(self):
        """What the pictures are made with."""
        self.assertTrue(await async_setup_component(self.hass, "chefiq_simulator", {"chefiq_simulator": {"receivers": ["Hallway"], "station": True, "thermometers": [
            {"name": "Probe 1", "address": ONE, "radius": 5, "into": 3600}]}}))
        await self.until(self.flows)
        await self.answer(self.flow(ONE))
        await self.until(lambda: self.stove.kitchen.probes[KEY1].trail)
        self.assertGreater(self.stove.kitchen.probes[KEY1].trail[-1][1], 150)
        await self.hass.services.async_call("chefiq_simulator", "set", {"name": "Probe 1", "heard": False}, blocking=True)
        self.assertEqual(list(probes.listed(self.entry)), [KEY1])


if __name__ == "__main__":
    main()
