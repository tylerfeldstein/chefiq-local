"""What several files need to know."""

from homeassistant.const import Platform
from homeassistant.util.hass_dict import HassKey

DOMAIN = "chefiq_local"
PLATFORMS = [Platform.BINARY_SENSOR, Platform.EVENT, Platform.NUMBER, Platform.SENSOR]
TITLE = "Cook"
PROBE, STATION = "probe", "station"   # the kinds of subentries
DOCS = "https://github.com/tylerfeldstein/chefiq-local/blob/main/docs/"
STORE_VERSION = 2
# Who looks at the page and who seeks thermometers. Kept outside of the entry, so that an open page goes on after a reload
PAGES: HassKey[set] = HassKey(f"{DOMAIN}_pages")
SEEKERS: HassKey[set] = HassKey(f"{DOMAIN}_seekers")
