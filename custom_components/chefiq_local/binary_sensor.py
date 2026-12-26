"""Whether a probe is heard."""

import time

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory

from .entity import ProbeEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    entry.runtime_data.adds(lambda stove, key: [Heard(stove, key, "heard")], async_add_entities)


class Heard(ProbeEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    every, always = 0, True

    def says(self):
        return not self.probe.quiet(time.time())

    @property
    def is_on(self):
        return self.says()
