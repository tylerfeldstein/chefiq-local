"""A cook from its first press to its last, on the page, on the phones, in the entities and with the actions."""

import json
from unittest import mock

from house import DOMAIN, KEY1, KEY2, ONE, TWO, House, main

from homeassistant.exceptions import ServiceValidationError


class Cooking(House):
    async def do(self, action, **data):
        return await self.hass.services.async_call(DOMAIN, action, data, blocking=True, return_response=action in ("start", "out", "finish"))

    async def ready(self):
        await self.taken(ONE)
        self.key, self.page = await self.phone("one"), self.browser()
        await self.page.do("phones/choose", keys=[self.key])
        await self.settle()
        await self.page.do("subscribe")
        await self.say(tips=(45, 46, 50, 60), air=70)

    def happened(self):
        return self.state("cook", platform="event").attributes["event_type"]

    async def test_a_whole_cook(self):
        page = (await self.ready()) or self.page
        self.assertEqual((self.state("food").state, self.state("stage").state, self.state("target", platform="number").state), ("nothing", "idle", "unavailable"))
        self.assertIsInstance((await page.do("start", probe=KEY1, food="beef-roast", alert=125, phones=[self.key]))["press"], int)
        self.assertEqual(await page.ask("start", probe=KEY1, food="steak"), (False, "busy"))
        self.assertEqual((self.state("food").state, self.state("stage").state, float(self.state("target", platform="number").state)), ("beef-roast", "cooking", 125))
        await self.cook_to(110, minutes=45)
        self.stove.rest_until = 0
        self.stove.tick()
        await self.until(lambda: self.stove.kitchen.cooks[KEY1]["forecast"])
        json.dumps(self.stove.now(self.admin))   # nothing from numpy in it
        ready = next(e for e in self.stove.entities if e.unique_id == f"{KEY1}_ready_at")
        self.assertIsNotNone(ready.native_value)
        await self.cook_to(130, first=110, minutes=20)
        alarm, *again = await self.until(lambda: len(self.loud()) > 1 and self.loud())
        self.assertEqual([m["message"].startswith("Take it out. It reached 125° ") for m in again], [True], "nobody answered for more than two minutes")
        self.assertEqual((alarm["title"], alarm["message"], alarm["data"]["url"], alarm["data"]["actions"][0]["action"]), ("Beef roast 126°", "Take it out. It reached 125°.", "/cook", f"CHEFIQ_OUT_{KEY1}"))
        self.assertEqual((self.happened(), self.state("cook", platform="event").attributes["probe"]), ("reached", 1))
        self.hass.bus.async_fire("mobile_app_notification_action", {"action": f"CHEFIQ_OUT_{KEY1}"})   # the key on the alert
        await self.settle()
        self.assertEqual((self.state("stage").state, self.happened()), ("out", "out"))
        await self.until(lambda: self.stove.kitchen.cooks[KEY1]["rest"])
        await self.cook_to(135, first=130, minutes=10, air=72)
        highest = next(e for e in self.stove.entities if e.unique_id == f"{KEY1}_highest")
        self.assertAlmostEqual(highest.native_value, 135, delta=0.1)
        await page.do("mark", probe=KEY1, kind="other", text="Smells good")
        ended = await page.do("end", probe=KEY1)
        self.assertEqual(await page.ask("end", probe=KEY1), (False, "over"))
        [past] = page.said("past")[-1]["past"]
        await page.do("review", cook=past["id"], verdict="right", note="Again")
        self.assertEqual(page.said("past")[-1]["past"][0]["verdict"], "right")
        self.assertEqual(await page.ask("undo", probe=KEY1, press=ended["press"] - 1), (False, "changed"))
        await page.do("undo", probe=KEY1, press=ended["press"])
        self.assertEqual((page.said("past")[-1]["past"], self.state("stage").state), ([], "out"))
        await page.do("end", probe=KEY1)
        await page.do("forget", cook=past["id"])
        self.assertEqual(page.said("past")[-1]["past"], [])
        await self.until(lambda: self.messages[-1][1]["message"] == "clear_notification")
        self.assertEqual(self.complaints(), [])

    async def test_what_the_oven_is_set_to(self):
        page = (await self.ready()) or self.page
        await page.do("start", probe=KEY1, food="pork-loin", alert=140, method="oven", heat=400)
        cook = self.stove.kitchen.cooks[KEY1]
        self.assertEqual(cook["methods"], [[0, "oven", 400]])
        await self.cook_to(100, minutes=30)
        self.stove.rest_until = 0
        self.stove.tick()
        await self.until(lambda: cook["forecast"])
        await page.do("change", probe=KEY1, method=None)
        self.assertEqual(cook["methods"], [])
        self.assertFalse((await page.ask("change", probe=KEY1, method="volcano"))[0])
        for wrong in (90, 800, "hot"):
            self.assertFalse((await page.ask("change", probe=KEY1, heat=wrong))[0])

    async def test_the_actions(self):
        await self.ready()
        began = await self.do("start", probe=1, food="turkey", target=165)
        self.assertEqual(began["cook"], self.stove.kitchen.cooks[KEY1]["id"])
        self.assertEqual(self.stove.kitchen.cooks[KEY1]["phones"], [self.key])
        await self.do("set_target", probe=1, target=170)
        await self.hass.services.async_call("number", "set_value", {"entity_id": self.state("target", platform="number").entity_id, "value": 171}, blocking=True)
        self.assertEqual(self.stove.kitchen.cooks[KEY1]["alert"], 171)
        await self.do("note", probe=1, text="Potatoes")
        await self.cook_to(120, minutes=20)
        self.assertAlmostEqual((await self.do("out", probe=1))["temperature"], 120, delta=0.1)
        done = await self.do("finish", probe=1)
        self.assertEqual((done["remembered"], done["food"], self.stove.kitchen.past[0]["marks"][0]["text"]), (True, "turkey", "Potatoes"))
        await self.do("start", probe=1)
        self.assertEqual(self.stove.kitchen.cooks[KEY1]["food"], "other", "without a food it is a quick cook")
        await self.do("finish", probe=1)
        for action, data, code in (("out", {"probe": 1}, "over"), ("start", {"probe": 8, "food": "ham"}, "no_probe"), ("start", {"probe": 1, "food": "ham", "target": 900}, "no_target")):
            with self.assertRaises(ServiceValidationError) as refused:
                await self.do(action, **data)
            self.assertEqual(refused.exception.translation_key, code)

    async def test_a_phone_that_fails_does_not_keep_it_from_the_other(self):
        await self.taken(ONE, TWO)
        page, keys = self.browser(), [await self.phone("one"), await self.phone("two")]
        await page.do("phones/choose", keys=keys)
        await self.settle()
        await self.hass.config_entries.async_unload(keys[0])
        await page.do("start", probe=KEY2, food="lamb", alert=120, phones=keys)
        await self.cook_to(125, minutes=25, address=TWO)
        await self.until(lambda: self.loud("two"))
        self.assertEqual(len([line for line in self.complaints() if "did not go out" in line[2]]), 1)   # said once, though many did not go out

    async def test_a_fire_that_dies_rings(self):
        """Like the target does, through silence, for something big with a target. The key on the alert ends it."""
        await self.ready()
        await self.page.do("start", probe=KEY1, food="brisket", alert=203, phones=[self.key])
        cook = self.stove.kitchen.cooks[KEY1]
        for alert, rings in ((203, True), (None, False)):
            cook.update(alert=alert, chill=[0, 0])
            before = len(self.loud())
            with mock.patch.object(self.stove.kitchen, "tick", return_value=[(cook, "cold", "Brisket: losing heat", "Check the heat.")]):
                self.stove.tick()
            if rings:
                [alarm] = await self.until(lambda: self.loud()[before:])
                self.assertEqual((alarm["title"], [a["action"] for a in alarm["data"]["actions"]]), ("Brisket: losing heat", [f"CHEFIQ_SEEN_{KEY1}"]))
                self.hass.bus.async_fire("mobile_app_notification_action", {"action": f"CHEFIQ_SEEN_{KEY1}"})
                await self.settle()
                self.assertIsNone(cook["chill"])
        await self.settle()
        self.assertEqual(len(self.loud()), before)
        cook["alert"] = 165
        self.hass.bus.async_fire("mobile_app_notification_action", {"action": f"CHEFIQ_WRAPPED_{KEY1}"})
        await self.settle()
        self.assertEqual((cook["alert"], cook["marks"][-1]["kind"]), (203, "wrapped"))
        self.assertEqual(self.stove.written(1_800_000_000 - 1_800_000_000 % 86400), self.stove.kitchen.clock(1_800_000_000 - 1_800_000_000 % 86400))
        self.assertEqual(self.complaints(), [])

    async def test_a_missing_sensor(self):
        await self.ready()
        await self.say(tips=(None, 90, 91, 92), air=80)
        self.stove.tick()
        probe = self.stove.now(self.admin)["probes"][0]
        self.assertEqual((probe["missing"], probe["tips"][0], round(probe["core"])), ([1], None, 45))   # for some minutes the last value of the middle stands in
        for _ in range(25):
            self.later += 20
            await self.say(tips=(None, 90, 91, 92), air=80)
        self.assertEqual(round(self.stove.now(self.admin)["probes"][0]["core"]), 90)


class Celsius(House):
    metric = True

    async def test_a_house_with_celsius(self):
        await self.taken(ONE)
        page, key = self.browser(), await self.phone("one")
        await page.do("phones/choose", keys=[key])
        await self.settle()
        await page.do("subscribe")
        self.assertEqual(page.said("menu")[-1]["units"], "C")
        await self.hass.services.async_call(DOMAIN, "start", {"probe": 1, "food": "salmon", "target": 52.5}, blocking=True)
        self.assertEqual(self.stove.kitchen.cooks[KEY1]["alert"], 126.5)
        self.assertEqual(float(self.state("target", platform="number").state), 52.5)
        await self.cook_to(130, minutes=25)
        [alarm] = await self.until(self.loud)
        self.assertEqual(alarm["message"], "Take it out. It reached 52.5°.")
        self.assertEqual(self.state("middle").attributes["unit_of_measurement"], "°C")
        self.assertLess(float(self.state("middle").state), 56)


if __name__ == "__main__":
    main()
