"""Whether a probe is heard, and whether a base station is connected."""

import time

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory

from .const import STATION
from .entity import ProbeEntity, StationEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities):
    entry.runtime_data.adds(lambda stove, key: [Heard(stove, key, "heard")], async_add_entities)
    entry.runtime_data.adds(lambda stove, key: [Connected(stove, key, "connected")], async_add_entities, STATION)


class There(BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    every, always = 0, True

    @property
    def is_on(self):
        return self.says()


class Heard(There, ProbeEntity):
    def says(self):
        return not self.probe.quiet(time.time())


class Connected(There, StationEntity):
    def says(self):
        return self.station.connected
