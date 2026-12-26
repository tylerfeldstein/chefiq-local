"""What the entities have in common."""

import time

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN


class OurEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    every = 15        # seconds between two states, at least

    def __init__(self, stove, key, word, name, model):
        self.stove, self.key = stove, key
        self._said, self._when = None, 0
        self._attr_unique_id, self._attr_translation_key = f"{key}_{word}", word
        # Without the Bluetooth address: with it this would become one device with that of the integration chef_iq, if that is used as well
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, key)}, name=name, manufacturer="Chef iQ", model=model, via_device_id=stove.device)

    def says(self):
        """The value, None while there is none."""

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.stove.entities.add(self)
        self.async_on_remove(lambda: self.stove.entities.discard(self))

    @callback
    def refresh(self):
        """A new state if there is something new, but not too often. That it is there, or no longer, does not wait."""
        now, new = self.hass.loop.time(), (self.available, self.available and self.says())
        if new != self._said and (now - self._when >= self.every or not self._said or new[0] != self._said[0]):
            self._said, self._when = new, now
            self.async_write_ha_state()


class ProbeEntity(OurEntity):
    always = False    # also there while the probe is not heard: what is cooked does not depend on that
    in_dock = False   # also there while a base station says that the probe is in its dock

    def __init__(self, stove, key, word):
        probe = stove.kitchen.probes[key]
        super().__init__(stove, key, word, probe.name, probe.facts["model"] or "CQ60")

    @property
    def probe(self):
        return self.stove.kitchen.probes.get(self.key)

    @property
    def cook(self):
        return self.stove.kitchen.cooks.get(self.key)

    @property
    def available(self):
        return self.probe is not None and (self.always or not self.probe.quiet(time.time()) or (self.in_dock and bool(self.probe.docked)))


class StationEntity(OurEntity):
    def __init__(self, stove, key, word):
        super().__init__(stove, key, word, stove.stations[key].name, "iQ Sense")

    @property
    def station(self):
        return self.stove.stations.get(self.key)

    @property
    def available(self):
        return self.station is not None
