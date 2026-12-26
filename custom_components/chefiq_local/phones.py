"""The phones with the Home Assistant app. A phone is known by its entry in the integration mobile_app: its name can change, that does not."""

import asyncio

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError

from . import alerts
from .foods import FOODS

APP = "mobile_app"
PATIENCE = 30   # seconds for one message


@callback
def service(hass, key):
    """The action that writes to this phone, or None: it is gone, or it does not take notifications. Read from the data of mobile_app
    itself, because importing it would need its libraries, also in a house without the app."""
    entry = hass.config_entries.async_get_entry(key)
    if not entry or entry.domain != APP or entry.state is not ConfigEntryState.LOADED:
        return None
    writer = hass.data.get(APP, {}).get("notify")
    name = next((name for name, webhook in writer.registered_targets.items() if webhook == entry.data["webhook_id"]), None) if writer else None
    return name if name and hass.services.has_service("notify", name) else None


@callback
def mine(hass, chosen, user):
    """The chosen phone of this user."""
    return next((key for key in chosen if (entry := hass.config_entries.async_get_entry(key)) and entry.data.get("user_id") == user.id), None)


async def listed(hass, chosen):
    """Every phone that can be chosen, and those that were chosen and are gone."""
    found = []
    for entry in hass.config_entries.async_entries(APP, include_ignore=False, include_disabled=False):
        if service(hass, entry.entry_id):
            user, system = await hass.auth.async_get_user(entry.data["user_id"]), (entry.data.get("os_name") or "").lower()
            found.append({"key": entry.entry_id, "name": entry.title, "user": user and user.name, "platform": system if system in ("ios", "android") else "other",
                          "chosen": entry.entry_id in chosen, "gone": False})
    there = {phone["key"] for phone in found}
    return found + [{"key": key, "name": name, "user": None, "platform": "other", "chosen": True, "gone": True} for key, name in chosen.items() if key not in there]


async def write(hass, key, message):
    """An error is for whoever asked. A message that waits for a phone which does not answer must not wait for ever."""
    if not (name := service(hass, key)):
        raise LookupError("This phone is gone, or its app does not take notifications")
    try:
        async with asyncio.timeout(PATIENCE):
            await hass.services.async_call("notify", name, message, blocking=True)
    except HomeAssistantError:   # its text has the webhook of the phone in it, which is a secret
        raise LookupError("The app on this phone is not connected to Home Assistant") from None


def example(kind, kitchen, page):
    """A harmless message that shows what will come."""
    roast = FOODS["beef-roast"]["name"]
    if kind == "alarm":
        test = alerts.alert("test", "reached", f"Test: {roast} {kitchen.say(129.2)}", "This is how it sounds when your food is ready. Nothing is cooking.", page)
        test["data"]["actions"] = []
        return test
    return {"title": "Test", "message": f"{roast} · 35 min left · Air {kitchen.say(325)}. Nothing is cooking.", "data": {
        **alerts.look(kitchen.say(98.6), page), "tag": "chefiq-test", "notification_icon": "mdi:numeric-1-circle", "notification_icon_color": alerts.PAPER, "timeout": 120}}
