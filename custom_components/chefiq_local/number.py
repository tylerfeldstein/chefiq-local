"""The temperature at which the phones are told, in the unit of the house."""

import time

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfTemperature

from .actions import refusals
from .entity import ProbeEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities):
    entry.runtime_data.adds(lambda stove, key: [Target(stove, key, "target")], async_add_entities)


class Target(ProbeEntity, NumberEntity):
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_mode = NumberMode.BOX
    every, always = 0, True

    @property
    def available(self):
        return super().available and self.cook is not None   # without a cook there is nothing to set

    def says(self):
        kitchen, alert = self.stove.kitchen, self.cook["alert"]
        return None if alert is None else round(kitchen.here(alert), 1)

    @property
    def native_value(self):
        return self.says()

    @property
    def native_unit_of_measurement(self):
        return UnitOfTemperature.CELSIUS if self.stove.kitchen.celsius else UnitOfTemperature.FAHRENHEIT

    @property
    def native_min_value(self):
        return 16 if self.stove.kitchen.celsius else 60

    @property
    def native_max_value(self):
        return 100 if self.stove.kitchen.celsius else 212

    @property
    def native_step(self):
        return 0.5 if self.stove.kitchen.celsius else 1

    async def async_set_native_value(self, value):
        kitchen = self.stove.kitchen
        with refusals():
            kitchen.press(self.key, time.time(), lambda: kitchen.change(self.key, alert=kitchen.fahrenheit(value)))
        self.stove.pressed_by_hand()
