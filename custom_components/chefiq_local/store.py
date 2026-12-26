"""The file with the cooks: .storage/chefiq_local."""

import logging
import os
import time

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store, UnsupportedStorageVersionError

from .const import DOMAIN, STORE_VERSION
from .kitchen import by_address

_LOGGER = logging.getLogger(__name__)
WHILE_COOKING, OTHERWISE = 120, 900   # seconds between two writes. A power cut loses at most this much of the curve


class CookStore(Store):
    def __init__(self, hass):
        super().__init__(hass, STORE_VERSION, DOMAIN, atomic_writes=True)
        self.due = 0   # when the next write comes, in the loop's time

    async def _async_migrate_func(self, old_major_version, old_minor_version, old_data):
        return by_address(old_data)

    async def fill(self, kitchen):
        """Reads the file into the kitchen. The answer: where a file was put that cannot be read, or None."""
        try:
            if data := await self.async_load():
                kitchen.load(data, time.time())
            return None
        except (UnsupportedStorageVersionError, ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as err:
            aside = f"{self.path}.broken.{int(time.time())}"
            _LOGGER.error("The stored cooks cannot be read (%s: %s). They were put aside as %s, and it goes on without them", type(err).__name__, err, aside)
            await self.hass.async_add_executor_job(os.replace, self.path, aside)
            return aside

    def soon(self, kitchen, now=False):
        """Writes in a second, or in some minutes. async_delay_save begins its wait again with every call, and the readings never stop, so
        without the look at self.due it would never write."""
        moment, wait = self.hass.loop.time(), 1 if now else WHILE_COOKING if kitchen.cooks else OTHERWISE
        if not moment < self.due <= moment + wait:
            self.due = moment + wait
            self.async_delay_save(kitchen.dump, wait)


async def cooks_in(store):
    """The cooks in the file, for the one time that nobody else can say it: when the integration is removed."""
    try:
        return list(((await store.async_load()) or {})["cooks"].values())
    except (HomeAssistantError, AttributeError, KeyError, TypeError):
        return []
