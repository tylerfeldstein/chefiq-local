"""The page in the side bar and the card for dashboards. Their files are in frontend/ and are served by Home Assistant itself."""

import hashlib
import logging
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
FILES = Path(__file__).parent / "frontend"
PATHS = ("cook", "chefiq-local")   # the second one if something else has the first
SERVED: HassKey[set] = HassKey(f"{DOMAIN}_served")


def _look():
    """(fingerprint, whether there is a card). The fingerprint changes with the files, so a browser may keep them for ever and still never shows
    old ones. None without a page."""
    if not (FILES / "page.js").is_file():
        return None
    files = sorted(f for f in FILES.rglob("*") if f.is_file())
    print_ = hashlib.sha256(b"".join(str(f.relative_to(FILES)).encode() + hashlib.sha256(f.read_bytes()).digest() for f in files)).hexdigest()[:12]
    return print_, (FILES / "card.js").is_file()


class Panel:
    def __init__(self, hass):
        self.hass, self.base, self.card, self.path, self.shown = hass, None, None, PATHS[0], None

    async def serve(self):
        """Makes the files available. What was served once stays until Home Assistant restarts, there is no way to take it back."""
        if not (found := await self.hass.async_add_executor_job(_look)):
            _LOGGER.warning("The files of the page are missing, so there is only the part in Settings")
            return
        self.base = f"/{DOMAIN}/{found[0]}"
        if self.base not in (served := self.hass.data.setdefault(SERVED, set())):
            served.add(self.base)
            await self.hass.http.async_register_static_paths([StaticPathConfig(self.base, str(FILES))])
        if found[1]:
            self.card = f"{self.base}/card.js"
            frontend.add_extra_js_url(self.hass, self.card)

    async def show(self, title, sidebar):
        """Puts the page into the side bar. Without its title it is there but not listed: links to it still work."""
        if not self.base or self.shown == (title, sidebar):
            return
        if self.shown:
            frontend.async_remove_panel(self.hass, self.path)
        self.shown = (title, sidebar)
        self.path = next((p for p in PATHS if not frontend.async_panel_exists(self.hass, p)), None)
        if not self.path:
            self.path, self.shown = PATHS[0], None
            _LOGGER.error("The page has no address: /%s and /%s are both used by something else", *PATHS)
            return
        await panel_custom.async_register_panel(self.hass, frontend_url_path=self.path, webcomponent_name="chefiq-page", sidebar_title=title if sidebar else None,
                                                sidebar_icon="mdi:thermometer-probe" if sidebar else None, module_url=f"{self.base}/page.js", config={"title": title},
                                                handle_safe_area=True)   # the page itself goes up to the edges of the screen

    def hide(self):
        if self.shown:
            frontend.async_remove_panel(self.hass, self.path)
        if self.card:
            frontend.remove_extra_js_url(self.hass, self.card)
        self.base = self.card = self.shown = None
