"""Chef iQ (local): cooks with the wireless thermometers of Chef iQ, without an account and without a cloud.

The probes say their temperatures aloud over Bluetooth about every second, to anybody. Home Assistant hears them with every receiver it
has, and chefiq-ble, the library of its own Chef iQ integration, reads them. So there is no pairing: a probe is taken in, not connected
to. Only a base station, which can pass on what the probes say, is paired (station.py).

radio.py hears the probes, kitchen.py follows the cooks, forecast.py says when they are done, alerts.py writes to the phones, stove.py brings
them together. The page is in frontend/ and speaks with commands.py.
"""

from homeassistant.components.bluetooth import async_rediscover_address
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.loader import async_get_integration

from . import actions, alerts, commands, phones, probes, station
from .const import DOMAIN, PAGES, PLATFORMS, SEEKERS
from .store import CookStore, cooks_in
from .stove import Stove, cleared

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass, config):
    hass.data[PAGES], hass.data[SEEKERS] = set(), set()
    commands.register(hass)
    actions.register(hass)
    return True


async def async_setup_entry(hass, entry):
    stove = Stove(hass, entry, str((await async_get_integration(hass, DOMAIN)).version))
    try:
        await stove.start()
    except (HomeAssistantError, OSError) as err:   # the disk does not answer
        await stove.stop(save=False)
        raise ConfigEntryNotReady(f"The stored cooks could not be read: {err}") from err
    entry.runtime_data = stove
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_updated))
    stove.run()


async def _updated(hass, entry):
    entry.runtime_data.synced()


async def async_unload_entry(hass, entry):
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
    await entry.runtime_data.stop()


async def async_remove_entry(hass, entry):
    """Leaves nothing behind: no card on a phone, no file, no repair issue. The probes can be found again."""
    store = CookStore(hass)
    for cook in await cooks_in(store):
        for phone in cook["phones"]:
            if phones.service(hass, phone):
                hass.async_create_background_task(_clear(hass, phone, alerts.tag(cook)), "chefiq_local clear")
    await store.async_remove()
    ir.async_delete_issue(hass, DOMAIN, "store_broken")
    for one in probes.listed(entry).values():
        async_rediscover_address(hass, one.data["address"])
    for one in station.listed(entry).values():
        hass.async_create_background_task(station.unpair(hass, one.data["address"]), "chefiq_local unpair")


async def _clear(hass, phone, tag):
    try:
        await phones.write(hass, phone, cleared(tag))
    except (HomeAssistantError, LookupError, TimeoutError):   # then somebody wipes it away
        pass
