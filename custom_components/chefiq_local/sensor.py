"""What a probe measures, the cook that is on it, and how well a base station is heard."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import PERCENTAGE, SIGNAL_STRENGTH_DECIBELS_MILLIWATT, EntityCategory, UnitOfTemperature

from .const import STATION
from .entity import ProbeEntity, StationEntity
from .foods import FOODS

PARALLEL_UPDATES = 0
NOTHING = "nothing"
STAGES = ["idle", "cooking", "soon", "reached", "out"]


@dataclass(frozen=True, kw_only=True)
class Says(SensorEntityDescription):
    value: Callable     # of the entity
    every: int = 15
    always: bool = False
    in_dock: bool = False


def _temperature(word, value, **more):
    return Says(key=word, value=value, device_class=SensorDeviceClass.TEMPERATURE, native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT, state_class=SensorStateClass.MEASUREMENT,
                suggested_display_precision=1, **more)


def _row(index):
    return lambda e: (e.probe.last() or [None] * 6)[index]


def _moment(seconds, step=1):
    return datetime.fromtimestamp(seconds // step * step, UTC) if seconds else None


HIDDEN = {"entity_category": EntityCategory.DIAGNOSTIC, "entity_registry_enabled_default": False}
SIGNAL = {"device_class": SensorDeviceClass.SIGNAL_STRENGTH, "native_unit_of_measurement": SIGNAL_STRENGTH_DECIBELS_MILLIWATT, "state_class": SensorStateClass.MEASUREMENT, "every": 60, **HIDDEN}
SENSORS = (
    _temperature("middle", lambda e: e.stove.kitchen.core(e.probe)),
    _temperature("air", _row(1)),
    *(_temperature(f"sensor_{i}", _row(1 + i), entity_registry_enabled_default=False) for i in (1, 2, 3, 4)),
    _temperature("electronics", lambda e: e.probe.facts["chip"], **HIDDEN),
    Says(key="battery", value=lambda e: e.probe.battery, device_class=SensorDeviceClass.BATTERY, native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT,
         entity_category=EntityCategory.DIAGNOSTIC, in_dock=True),
    Says(key="signal", value=lambda e: e.probe.signal, **SIGNAL),
    # While it is heard this would be new all the time and says nothing. It matters when the probe is silent, and then it stays the same
    Says(key="last_heard", value=lambda e: _moment(e.probe.heard), device_class=SensorDeviceClass.TIMESTAMP, entity_category=EntityCategory.DIAGNOSTIC, every=600, always=True),
    Says(key="food", value=lambda e: e.cook["food"] if e.cook else NOTHING, device_class=SensorDeviceClass.ENUM, options=[NOTHING, *FOODS], every=0, always=True),
    Says(key="stage", value=lambda e: e.cook["stage"] if e.cook else "idle", device_class=SensorDeviceClass.ENUM, options=STAGES, every=0, always=True),
    # To the minute, or every forecast would be a new state
    Says(key="ready_at", value=lambda e: _moment(e.cook["forecast"]["likely"], 60) if e.cook and e.cook["forecast"] else None, device_class=SensorDeviceClass.TIMESTAMP, every=60, always=True),
    _temperature("highest", lambda e: e.cook["peak"] if e.cook and e.cook["out"] else None, always=True),
)


# While it is connected nobody can measure it: then it stays what it was before
STATION_SIGNAL = Says(key="signal", value=lambda e: e.station.signal, **SIGNAL)


async def async_setup_entry(hass, entry, async_add_entities):
    entry.runtime_data.adds(lambda stove, key: [ProbeSensor(stove, key, one) for one in SENSORS], async_add_entities)
    entry.runtime_data.adds(lambda stove, key: [StationSensor(stove, key, STATION_SIGNAL)], async_add_entities, STATION)


class Sensor(SensorEntity):
    def __init__(self, stove, key, description):
        super().__init__(stove, key, description.key)
        self.entity_description, self.every, self.always, self.in_dock = description, description.every, description.always, description.in_dock

    def says(self):
        return self.entity_description.value(self)

    @property
    def native_value(self):
        return self.says()


class ProbeSensor(Sensor, ProbeEntity):
    pass


class StationSensor(Sensor, StationEntity):
    pass
