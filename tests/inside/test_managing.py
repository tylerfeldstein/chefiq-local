"""Finding thermometers, taking them in, changing and removing them, from Settings and from the page."""

from unittest import mock

from house import DOMAIN, KEY1, KEY2, ONE, STATION, THREE, TWO, House, main, packets, probes

from custom_components.chefiq_local import config_flow

from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er


class Found(House):
    """Home Assistant found one by itself."""

    async def test_one_press_takes_it_in(self):
        await self.say(name="Probe 1")
        [flow] = self.flows()
        self.assertEqual(flow["context"]["title_placeholders"], {"name": "Probe 1"})
        form = await self.hass.config_entries.flow.async_configure(self.flow(ONE))   # somebody opens it
        self.assertEqual((form["step_id"], form["data_schema"].schema), ("number", {}))   # nothing to ask: it says its number
        result = await self.answer(self.flow(ONE))
        self.assertIs(result["type"], FlowResultType.CREATE_ENTRY)
        self.assertEqual(dict(probes.listed(self.entry)[KEY1].data), {"address": ONE, "number": 1, "name": "Probe 1", "color": "#2b2b2b"})
        await self.say(tips=(100, 101, 102, 103))
        self.stove.tick()
        self.assertAlmostEqual(float(self.state("middle").state), 100, delta=0.1)
        self.assertEqual(self.state("heard", platform="binary_sensor").state, "on")
        self.assertEqual(self.device().name, "Probe 1")
        self.assertEqual(self.complaints(), [])

    async def test_the_number_comes_later(self):
        """The first packet has only temperatures. The number is there when somebody opens the form."""
        await self.say()
        form = await self.hass.config_entries.flow.async_configure(self.flow(ONE))
        self.assertEqual([str(f) for f in form["data_schema"].schema], ["number"])
        await self.say(name="Probe 2")
        form = await self.hass.config_entries.flow.async_configure(self.flow(ONE))
        self.assertEqual((form["data_schema"].schema, form["description_placeholders"]), ({}, {"name": "Probe 2"}))
        await self.answer(self.flow(ONE))
        self.assertEqual(probes.listed(self.entry)[KEY1].data["color"], "#f2c230")

    async def test_a_second_one_goes_into_the_same_entry(self):
        await self.say(ONE, name="Probe 1")
        await self.say(TWO, name="Probe 2")
        self.assertEqual(len(self.flows()), 2)
        await self.answer(self.flow(ONE))
        result = await self.answer(self.flow(TWO))
        self.assertEqual((result["reason"], result["description_placeholders"]), ("added", {"name": "Probe 2"}))
        self.assertEqual([one.data["number"] for one in probes.listed(self.entry).values()], [1, 2])
        self.assertEqual(len(self.hass.config_entries.async_entries(DOMAIN)), 1)
        await self.say(TWO, tips=(90, 91, 92, 93))
        self.stove.tick()
        self.assertAlmostEqual(float(self.state("middle", KEY2).state), 90, delta=0.1)   # its entities came without a reload

    async def test_two_with_the_same_number(self):
        await self.taken(ONE)
        await self.say(TWO, name="Probe 1")
        form = await self.hass.config_entries.flow.async_configure(self.flow(TWO))
        self.assertEqual([(str(f), f.default()) for f in form["data_schema"].schema], [("number", 2)])
        self.assertEqual((await self.answer(self.flow(TWO), {"number": 1}))["errors"], {"base": "number_taken"})
        await self.answer(self.flow(TWO), {"number": 5})
        self.assertEqual(probes.listed(self.entry)[KEY2].title, "Probe 5")

    async def test_what_is_no_thermometer_is_not_offered(self):
        self.receiver.say(STATION, packets.STATION, name="iQ Sense 100")
        self.receiver.say(THREE, bytes.fromhex("0250"))
        await self.settle()
        self.assertEqual(self.flows(), [])

    async def test_ignored_is_ignored(self):
        await self.say(name="Probe 1")
        await self.hass.config_entries.flow.async_init(DOMAIN, context={"source": "ignore"}, data={"unique_id": ONE, "title": "Probe 1"})
        await self.settle()
        self.assertIsNone(self.entry)
        await self.say(TWO, name="Probe 2")
        await self.answer(self.flow(TWO))   # and that one does not stand in the way of the others
        self.assertEqual(list(probes.listed(self.entry)), [KEY2])

    async def test_other_protocols(self):
        """After their description. No device was there to try it."""
        await self.say(ONE, protocol=4)
        await self.answer(self.flow(ONE), {"number": 4})
        await self.say(TWO, protocol=3)
        await self.answer(self.flow(TWO), {"number": 3})
        await self.say(ONE, protocol=4, tips=(100, 110, 120, None), air=300)
        await self.say(TWO, protocol=3, tips=(90, None, None, None), air=250)
        four, three = (next(p for p in self.stove.now(self.admin)["probes"] if p["number"] == n) for n in (4, 3))
        self.assertEqual((four["protocol"], four["sensors"], [t and round(t) for t in four["tips"]], round(four["air"]), four["battery"]), ("4.0.0", 3, [100, 110, 120, None], 300, 100))
        self.assertEqual((three["protocol"], three["sensors"], [t and round(t) for t in three["tips"]], round(three["core"]), three["battery"]), ("3.0.0", 1, [90, None, None, None], 90, 100))


class Heard(House):
    async def test_a_real_packet(self):
        """From Home Assistant's own tests: a CQ60 that says protocol 5.0.0."""
        await self.taken(ONE)
        await self.say(message=bytes.fromhex("015024012b0135012e012b0130012401315a"))
        probe = self.stove.now(self.admin)["probes"][0]
        self.assertEqual((probe["air"], probe["food"], probe["tips"], probe["protocol"], probe["missing"]), (84.6, 85.8, [87.6, 86.4, 85.8, 86.7], "5.0.0", []))
        await self.say(message=bytes.fromhex("0350" + "aabbcc000001" + "64201e010301007ac4"))
        probe = self.stove.now(self.admin)["probes"][0]
        self.assertEqual((probe["battery"], round(probe["chip"], 1), probe["reach"]), (100, 89.6, [{"name": "Kitchen", "signal": -65, "age": 0, "kind": "proxy"}]))


class Sought(House):
    """Somebody begins by hand."""

    async def asyncSetUp(self):
        for word, value in (("SEEK", 3), ("GATHER", 1)):
            patch = mock.patch.object(config_flow, word, value)
            patch.start()
            self.addCleanup(patch.stop)
        await super().asyncSetUp()

    async def begin(self):
        flow = await self.hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await self.hass.config_entries.flow.async_configure(flow["flow_id"], {})   # without waiting for its search
        self.assertIs(result["type"], FlowResultType.CREATE_ENTRY)
        return result["next_flow"][1]

    def step(self, flow_id):
        return next((f["step_id"] for f in self.hass.config_entries.subentries.async_progress() if f["flow_id"] == flow_id), None)

    async def test_without_any_thermometer_near(self):
        flow_id = await self.begin()
        self.assertEqual(probes.listed(self.entry), {})
        await self.until(lambda: self.step(flow_id) == "nothing")
        await self.hass.config_entries.subentries.async_configure(flow_id, {})   # once more
        await self.say(name="Probe 1", signal=-70)
        await self.say(tips=(80, 81, 82, 83))
        await self.until(lambda: self.step(flow_id) == "pick")
        form = await self.sought(flow_id)
        [choice] = form["data_schema"].schema.values()
        self.assertEqual(choice.config["options"], [{"value": ONE, "label": "Probe 1, 80 °F, -65 dBm"}])
        result = await self.sought(flow_id, {"thermometer": ONE})
        self.assertIs(result["type"], FlowResultType.CREATE_ENTRY)
        self.assertEqual(self.stove.kitchen.probes[KEY1].name, "Probe 1")
        self.assertEqual(self.flows(), [])   # the question about the one that Home Assistant found by itself is over
        again = await self.hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        self.assertEqual(again["reason"], "already_there")

    async def test_one_that_did_not_say_its_number(self):
        flow_id = await self.begin()
        self.receiver.say(ONE, packets.temperatures(5, ONE, 72, (72, 73, 74, 75)))
        await self.until(lambda: self.step(flow_id) == "pick")
        form = await self.sought(flow_id, {"thermometer": ONE})
        self.assertEqual((form["step_id"], form["errors"]), ("number", {}))
        await self.sought(flow_id, {"number": 7})
        self.assertEqual(probes.listed(self.entry)[KEY1].title, "Probe 7")

    async def test_a_closed_dialog_leaves_nothing(self):
        flow_id = await self.begin()
        self.hass.config_entries.subentries.async_abort(flow_id)
        await self.settle()
        self.assertEqual([t for t in self.hass._tasks if "seek" in t.get_name() and not t.done()], [])

    async def test_without_a_receiver(self):
        self.end_receiver()
        flow = await self.hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        await self.answer(flow["flow_id"])
        self.assertEqual((await self.seek())["reason"], "no_receiver")

    async def test_change_it(self):
        await self.taken(ONE, TWO)
        one = probes.listed(self.entry)[KEY1]
        flow = await self.hass.config_entries.subentries.async_init((self.entry.entry_id, "probe"), context={"source": "reconfigure", "subentry_id": one.subentry_id})
        self.assertEqual((await self.sought(flow["flow_id"], {"number": 2, "name": "Probe 1", "color": [1, 2, 3]}))["errors"], {"base": "number_taken"})
        result = await self.sought(flow["flow_id"], {"number": 3, "name": "Smoker", "color": [1, 2, 3]})
        self.assertEqual(result["reason"], "reconfigure_successful")
        self.assertEqual((self.device().name, self.stove.kitchen.probes[KEY1].color), ("Smoker", "#010203"))

    async def test_the_options(self):
        await self.taken()
        flow = await self.hass.config_entries.options.async_init(self.entry.entry_id)
        await self.hass.config_entries.options.async_configure(flow["flow_id"], {"title": "Kitchen", "sidebar": False})
        await self.settle()
        panel = self.hass.data["frontend_panels"]["cook"]
        self.assertEqual((panel.sidebar_title, panel.config["title"], self.device(self.entry.entry_id).name), (None, "Kitchen", "Kitchen"))


class Page(House):
    """The same from the page."""

    async def test_seek_add_change_remove(self):
        await self.taken(ONE)
        page = self.browser()
        await page.do("subscribe")
        await page.do("seek")
        self.assertEqual(page.said("radio")[0]["receivers"], [{"name": "Kitchen", "kind": "proxy", "active": True}])
        await self.say(TWO, tips=(80, 81, 82, 83))

        def second():
            return next((f for f in page.said("heard")[-1]["list"] if f["address"] == TWO), None)
        found = await self.until(second)
        self.assertEqual((found["suggests"], found["key"], found["via"], found["signal"], found["protocol"]), (None, None, "Kitchen", -65, "5.0.0"))
        self.assertEqual(await page.ask("probe/add", address=TWO), (False, "number_missing"))
        await self.say(TWO, name="Probe 2")
        for _ in range(2):
            self.receiver.say(STATION, packets.STATION, name="iQ Sense 100", signal=-50)
        self.stove.tick()
        self.assertEqual(page.said("radio")[-1]["stations"], [{"address": STATION, "key": None, "name": "iQ Sense 100", "pairing": False, "signal": -50, "via": "Kitchen", "age": 0}])
        self.assertEqual(second()["suggests"], {"number": 2, "name": "Probe 2"})
        await page.do("probe/add", address=TWO)
        await self.settle()
        self.assertEqual(self.flows(), [])
        self.assertEqual(second()["key"], KEY2)
        self.assertEqual(await page.ask("probe/add", address=TWO, number=4), (False, "known"))
        self.assertEqual(await page.ask("probe/add", address="nothing", number=4), (False, "no_address"))
        self.assertEqual(await page.ask("probe/change", probe=KEY2, number=1), (False, "number_taken"))
        await page.do("probe/change", probe=KEY2, number=4, color="#aabbcc")
        await self.settle()
        now = page.said("now")[-1]["probes"][1]
        self.assertEqual((now["name"], now["number"], now["color"], now["address"]), ("Probe 4", 4, "#aabbcc", TWO))   # its name only said its number
        self.assertEqual(self.device(KEY2).name, "Probe 4")
        entities = er.async_entries_for_config_entry(er.async_get(self.hass), self.entry.entry_id)
        await page.do("probe/remove", probe=KEY2)
        await self.settle()
        self.assertEqual((self.device(KEY2), len(page.said("now")[-1]["probes"])), (None, 1))
        self.assertEqual(len(er.async_entries_for_config_entry(er.async_get(self.hass), self.entry.entry_id)), len(entities) // 2)
        await self.say(TWO, name="Probe 2")
        self.assertEqual(len(self.flows()), 1)   # and it can be found again
        self.assertEqual(self.complaints(), [])

    async def test_who_may_do_what(self):
        await self.taken(ONE)
        guest = self.browser(self.guest)
        for command, fields in (("seek", {}), ("probe/add", {"address": TWO, "number": 2}), ("probe/change", {"probe": KEY1, "number": 2}), ("probe/remove", {"probe": KEY1}), ("phones", {}),
                                ("phones/choose", {"keys": []}), ("phones/test", {"key": "x", "kind": "card"}), ("settings", {"title": "Mine"})):
            self.assertEqual(await guest.ask(command, **fields), (False, "unauthorized"), command)
        await guest.do("subscribe")
        self.assertFalse(guest.said("menu")[0]["manage"])
        self.assertNotIn("address", guest.said("now")[0]["probes"][0])
        await guest.do("start", probe=KEY1, food="steak")   # cooking is for everybody

    async def test_settings_and_phones(self):
        await self.taken(ONE)
        page, key = self.browser(), await self.phone("Somebodys iPhone")
        await page.do("subscribe")
        self.assertEqual(await page.do("phones"), {"phones": [{"key": key, "name": "Somebodys iPhone", "user": "Admin", "platform": "ios", "chosen": False, "gone": False}]})
        self.assertEqual(await page.ask("phones/choose", keys=["nobody"]), (False, "no_phone"))
        await page.do("phones/choose", keys=[key])
        await self.settle()
        self.assertEqual((page.said("menu")[-1]["phones"], page.said("menu")[-1]["mine"]), ([{"key": key, "name": "Somebodys iPhone"}], key))
        for kind in ("alarm", "card"):
            await page.do("phones/test", key=key, kind=kind)
        alarm, card = (message for _, message in self.messages)
        self.assertEqual((alarm["data"]["push"]["sound"]["critical"], card["data"]["live_update"]), (1, True))
        await self.hass.config_entries.async_unload(key)
        self.assertEqual(await page.ask("phones/test", key=key, kind="card"), (False, "not_sent"))
        await page.do("settings", title="Oven", sidebar=False)
        await self.settle()
        self.assertEqual((page.said("menu")[-1]["title"], self.hass.data["frontend_panels"]["cook"].sidebar_title), ("Oven", None))


if __name__ == "__main__":
    main()
