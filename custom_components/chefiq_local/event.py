"""What happened on a probe, for automations."""

from homeassistant.components.event import EventEntity
from homeassistant.core import callback

from .entity import ProbeEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    entry.runtime_data.adds(lambda stove, key: [Happened(stove, key, "cook")], async_add_entities)


class Happened(ProbeEntity, EventEntity):
    _attr_event_types = ["soon", "reached", "out", "lost", "rested"]
    always = True

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.stove.bells[self.key] = self.ring
        self.async_on_remove(lambda: self.stove.bells.pop(self.key, None))

    @callback
    def ring(self, kind, food, temperature):
        kitchen = self.stove.kitchen
        self._trigger_event(kind, {"food": food, "probe": self.probe.number, "temperature": None if temperature is None else round(kitchen.here(temperature), 1)})
        self.async_write_ha_state()
