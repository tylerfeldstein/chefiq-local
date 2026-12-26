"""The thermometers that were taken in. Each is a subentry of the entry "Cook", so adding, renaming and removing one works the same from the
page, from Settings and from a found device, and never needs a reload.
"""

import re
from types import MappingProxyType

from homeassistant.config_entries import SOURCE_IGNORE, ConfigSubentry
from homeassistant.core import callback

from .const import DOMAIN, PROBE
from .kitchen import Refused, key_of

NUMBERS = range(1, 10)
# The first two are those of the probes 1 and 2. The others stay apart from them and from each other
COLORS = ("#2b2b2b", "#f2c230", "#2f7fd6", "#e8632c", "#3fa66a", "#b05fc4", "#e9e4d8", "#1fb5b0", "#8a5a34")
ADDRESS = re.compile(r"([0-9A-F]{2}:){5}[0-9A-F]{2}|[0-9A-F]{8}(-[0-9A-F]{4}){3}-[0-9A-F]{12}")   # the second is what a Mac says instead


@callback
def the_entry(hass):
    return next((e for e in hass.config_entries.async_entries(DOMAIN) if e.source != SOURCE_IGNORE), None)


def listed(entry):
    """Key -> subentry, by their numbers."""
    found = [s for s in entry.subentries.values() if s.subentry_type == PROBE]
    return {key_of(s.data["address"]): s for s in sorted(found, key=lambda s: s.data["number"])}


def suggest(entry, said=None):
    """The number that the probe says, or else the lowest free one."""
    taken = {s.data["number"] for s in listed(entry).values()} if entry else set()
    return next((n for n in (said, *NUMBERS) if n and n not in taken), 1)


def called(number):
    return f"Probe {number}"


def data(address, number, name=None, color=None):
    return {"address": address, "number": number, "name": (name or "").strip() or called(number), "color": color or COLORS[number - 1]}


def _free(entry, number, but=None):
    for key, one in listed(entry).items():
        if key != but and one.data["number"] == number:
            raise Refused("number_taken", f"{one.title} has the number {number} already")


def new(entry, address, number=None, name=None, color=None, said=None):
    """The data of one that is to be taken in. said: what the probe says about itself, {number, name}. It counts where nothing else is given."""
    address, said = address.upper(), said or {"number": None, "name": None}
    if not ADDRESS.fullmatch(address):
        raise Refused("no_address", "This is not the address of a thermometer")
    if entry and key_of(address) in listed(entry):
        raise Refused("known", "This thermometer was added already")
    if not (number := number or said["number"]):
        raise Refused("number_missing", "The thermometer did not say its number yet. Wait a moment, or give it one")
    if entry:
        _free(entry, number)
    if not name and said["number"] in (None, number):   # with another number, "Probe 1" would be a lie
        name = said["name"]
    return data(address, number, name, color)


@callback
def add(hass, entry, one, flow_id=None):
    hass.config_entries.async_add_subentry(entry, ConfigSubentry(data=MappingProxyType(one), subentry_type=PROBE, title=one["name"], unique_id=one["address"]))
    settled(hass, one["address"], flow_id)


@callback
def settled(hass, address, flow_id=None):
    """Nobody has to be asked about this probe any more. flow_id: the flow that took it in, which ends by itself."""
    for flow in hass.config_entries.flow.async_progress_by_handler(DOMAIN, match_context={"unique_id": address}):
        if flow["flow_id"] != flow_id:
            hass.config_entries.flow.async_abort(flow["flow_id"])


@callback
def change(hass, entry, key, number=None, name=None, color=None):
    one = _one(entry, key)
    old, number = one.data, number or one.data["number"]
    _free(entry, number, but=key)
    if name is None and old["name"] != called(old["number"]):   # a name that only says the number goes with the number
        name = old["name"]
    new = data(old["address"], number, name, color or old["color"])
    hass.config_entries.async_update_subentry(entry, one, data=new, title=new["name"])


@callback
def remove(hass, entry, key):
    hass.config_entries.async_remove_subentry(entry, _one(entry, key).subentry_id)


def _one(entry, key):
    if key not in (known := listed(entry)):
        raise Refused("no_probe", "There is no such thermometer")
    return known[key]
