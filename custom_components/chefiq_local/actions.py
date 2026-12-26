"""The actions for automations and scripts. They do what the page does. A probe is named by the number that is printed on it, a temperature is
in the unit of the house."""

from contextlib import contextmanager
import time

import probatio as vol

from homeassistant.core import SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .commands import the_stove
from .const import DOMAIN
from .foods import FOODS
from .kitchen import MARKS, Refused

PROBE = {vol.Required("probe"): vol.All(vol.Coerce(int), vol.Range(1, 9))}
TARGET = vol.Coerce(float)


@contextmanager
def refusals():
    """What the kitchen refuses, as Home Assistant says it to people."""
    try:
        yield
    except Refused as err:
        raise ServiceValidationError(str(err), translation_domain=DOMAIN, translation_key=err.code) from err


def _target(kitchen, value):
    if value is None:
        return None
    if not 60 <= (alert := kitchen.fahrenheit(value)) <= 212:
        raise Refused("no_target", "The target has to be between 60 and 212 °F, or 16 and 100 °C")
    return alert


def _start(kitchen, key, data, who, now):
    cook = kitchen.start(key, data["food"], _target(kitchen, data.get("target")), list(kitchen.phones) if data["phones"] else [], who, now)
    return {"cook": cook["id"], "began": round(cook["began"])}


def _set_target(kitchen, key, data, who, now):
    kitchen.change(key, alert=_target(kitchen, data.get("target")))


def _out(kitchen, key, data, who, now):
    cook = kitchen.out(key, now)
    return {"temperature": _here(kitchen, cook["pulled"])}


def _finish(kitchen, key, data, who, now):
    food, done = kitchen.on(key)["food"], kitchen.end(key, now)
    if not done:   # too short to be remembered
        return {"remembered": False, "food": food}
    return {"remembered": True, "food": food, "cook": done["id"], "minutes": round((done["ended"] - done["began"]) / 60), "highest": _here(kitchen, done["peak"]), "came_out_at": _here(kitchen, done["pulled"])}


def _note(kitchen, key, data, who, now):
    kitchen.mark(key, data["kind"], now, data["text"])


def _here(kitchen, value):
    return None if value is None else round(kitchen.here(value), 1)


ACTIONS = {   # name -> (what it does, its fields, whether it answers)
    "start": (_start, {vol.Optional("food", default="other"): vol.In(FOODS), vol.Optional("target"): TARGET, vol.Optional("phones", default=True): cv.boolean}, SupportsResponse.OPTIONAL),
    "set_target": (_set_target, {vol.Optional("target"): TARGET}, SupportsResponse.NONE),
    "out": (_out, {}, SupportsResponse.OPTIONAL),
    "finish": (_finish, {}, SupportsResponse.OPTIONAL),
    "note": (_note, {vol.Optional("kind", default="other"): vol.In(MARKS), vol.Optional("text", default=""): vol.All(cv.string, vol.Length(max=60))}, SupportsResponse.NONE),
}


@callback
def register(hass):
    for name, (function, fields, answers) in ACTIONS.items():
        hass.services.async_register(DOMAIN, name, _action(hass, name, function), schema=vol.Schema({**PROBE, **fields}), supports_response=answers)


def _action(hass, name, function):
    async def run(call):
        user = await hass.auth.async_get_user(call.context.user_id) if call.context.user_id else None
        with refusals():
            stove = the_stove(hass)
            kitchen, now = stove.kitchen, time.time()
            key = next((key for key, probe in kitchen.probes.items() if probe.number == call.data["probe"]), None)
            if key is None:
                raise Refused("no_probe", "There is no such thermometer")
            _, answer = kitchen.press(key, now, lambda: function(kitchen, key, call.data, user.name if user else "Home Assistant", now))
        stove.pressed_by_hand(key if name in ("start", "finish") else None)
        return answer if call.return_response else None
    return run
