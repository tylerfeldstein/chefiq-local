"""What the test house (tests/end-to-end) found."""

import asyncio

from house import KEY1, KEY2, ONE, TWO, House, main, probes


class Found(House):
    async def test_a_name_that_is_taken_away(self):
        """An empty field does not come at all. The form says that the number is the name then."""
        await self.taken(ONE)
        one = probes.listed(self.entry)[KEY1]
        form = await self.hass.config_entries.subentries.async_init((self.entry.entry_id, "probe"), context={"source": "reconfigure", "subentry_id": one.subentry_id})
        done = await self.sought(form["flow_id"], {"number": 4, "color": [1, 2, 3]})
        self.assertEqual((done["reason"], dict(probes.listed(self.entry)[KEY1].data)), ("reconfigure_successful", {"address": ONE, "number": 4, "name": "Probe 4", "color": "#010203"}))

    async def test_every_cook_gets_a_forecast_on_a_slow_computer(self):
        """There a forecast takes seconds, and the next one waits 20 times as long. Until then the first cook is due again."""
        await self.taken(ONE, TWO)
        page, asked = self.browser(), []
        for address, key, target in ((ONE, KEY1, 150), (TWO, KEY2, 160)):
            await self.cook_to(100, minutes=10, address=address)
            await page.do("start", probe=key, food="ham", alert=target)

        async def slow(_, rows, target):
            asked.append(target)
            self.stove.rest_until = self.hass.loop.time() + 0.05
        self.stove.calculate = slow
        for _ in range(6):
            self.later += 40
            self.stove.tick()
            await asyncio.sleep(0.06)
        self.assertLessEqual(abs(asked.count(150) - asked.count(160)), 1, asked)


if __name__ == "__main__":
    main()
