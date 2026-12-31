"""What the page asks for, over the websocket of Home Assistant. docs/developers describes every command and every message."""

import time

import probatio as vol

from homeassistant.components import websocket_api
from homeassistant.core import callback

from . import phones, probes, station
from .const import DOMAIN, PAGES, SEEKERS
from .foods import FOODS, METHODS
from .kitchen import MARKS, Refused


class Page:
    """One browser that has the page open."""

    def __init__(self, connection, number):
        self.user, self._connection, self._number = connection.user, connection, number

    def tell(self, message):
        self._connection.send_message(websocket_api.event_message(self._number, message))


def the_stove(hass):
    if stove := getattr(probes.the_entry(hass), "runtime_data", None):
        return stove
    raise Refused("not_loaded", "The integration is not running. Look at it in Settings, under Devices & services")


def _watch(kind, word):
    @websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/{word}"})
    @callback
    def subscribe(hass, connection, msg):
        page, pages = Page(connection, msg["id"]), hass.data[kind]
        pages.add(page)
        connection.subscriptions[msg["id"]] = lambda: pages.discard(page)
        connection.send_result(msg["id"])
        try:
            stove = the_stove(hass)
        except Refused:
            page.tell({"type": "away"})   # it comes by itself when it runs
            return
        (stove.greet if kind is PAGES else stove.tell_seekers)(page)
    return subscribe


def _command(name, fields, function, admin=False):
    """A command of the page. The answer of function, if there is one, is the answer to the page."""
    async def run(hass, connection, msg):
        try:
            answer = await function(the_stove(hass), msg, connection.user)
        except Refused as err:
            connection.send_error(msg["id"], err.code, str(err))
            return
        connection.send_result(msg["id"], answer)
    run = websocket_api.async_response(run)
    return websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/{name}", **fields})(websocket_api.require_admin(run) if admin else run)


def _press(function):
    """What somebody presses about a cook. Everybody who looks sees it at once."""
    async def run(stove, msg, user):
        kitchen, now, key, word = stove.kitchen, time.time(), msg.get("probe"), msg["type"].split("/")[1]
        number = None
        if word in ("start", "change", "out", "back", "end") or (word == "mark" and kitchen.ends(key, msg["kind"])):
            number, _ = kitchen.press(key, now, lambda: function(kitchen, msg, user.name, now))
        else:
            function(kitchen, msg, user.name, now)
        stove.pressed_by_hand(key if word in ("start", "end", "undo") else None, past="cook" in msg)
        return {"press": number}   # the page names it when somebody takes it back
    return run


async def _add(stove, msg, user):
    voice = stove.radio.voices.get(msg["address"].upper())
    probes.add(stove.hass, stove.entry, probes.new(stove.entry, msg["address"], msg.get("number"), msg.get("name"), msg.get("color"), voice and voice.suggests()))


async def _change(stove, msg, user):
    probes.change(stove.hass, stove.entry, msg["probe"], msg.get("number"), msg.get("name"), msg.get("color"))


async def _remove(stove, msg, user):
    probes.remove(stove.hass, stove.entry, msg["probe"])


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/station/pair", vol.Required("address"): str})
@websocket_api.require_admin
@callback
def _pair(hass, connection, msg):
    """Tells how far it is until it is done or failed. It stops when the page no longer listens."""
    try:
        stove = the_stove(hass)
    except Refused as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    page = Page(connection, msg["id"])

    def tell(step, **more):
        page.tell({"type": "pairing", "step": step, **more})

    async def run():
        try:
            one, new = await stove.pair(tell, msg["address"].upper())
        except Refused as err:
            tell("failed", code=err.code)
            return
        if new:
            station.add(hass, stove.entry, one)
        tell("done")
    connection.send_result(msg["id"])
    connection.subscriptions[msg["id"]] = stove.entry.async_create_background_task(hass, run(), "chefiq_local pairing").cancel


async def _change_station(stove, msg, user):
    station.change(stove.hass, stove.entry, msg["station"], msg.get("name"), msg.get("use"))


async def _remove_station(stove, msg, user):
    station.remove(stove.hass, stove.entry, msg["station"])


async def _phones(stove, msg, user):
    return {"phones": await phones.listed(stove.hass, stove.kitchen.phones)}


async def _choose(stove, msg, user):
    known = {phone["key"]: phone["name"] for phone in await phones.listed(stove.hass, stove.kitchen.phones)}
    if any(key not in known for key in msg["keys"]):
        raise Refused("no_phone", "There is no such phone")
    _set(stove, phones={key: {"name": known[key]} for key in msg["keys"]})


async def _test(stove, msg, user):
    try:
        await phones.write(stove.hass, msg["key"], phones.example(msg["kind"], stove.kitchen, f"/{stove.panel.path}"))
    except Exception as err:   # whatever the integration of the app throws, the person at the page has to read it
        raise Refused("not_sent", f"The message did not go out: {err or type(err).__name__}") from err


async def _settings(stove, msg, user):
    _set(stove, **{word: msg[word] for word in ("title", "sidebar", "auto") if word in msg})


def _set(stove, **options):
    stove.hass.config_entries.async_update_entry(stove.entry, options={**stove.entry.options, **options})


PROBE, COOK, STATION = {vol.Required("probe"): str}, {vol.Required("cook"): str}, {vol.Required("station"): str}
FOOD, ALERT, PHONES = vol.In(FOODS), vol.Any(None, vol.All(vol.Coerce(float), vol.Range(60, 212))), [str]
THICK = vol.Any(None, vol.All(vol.Coerce(float), vol.Range(0.5, 20)))   # cm
METHOD = vol.Any(None, vol.In(METHODS))
HEAT = vol.Any(None, vol.All(vol.Coerce(float), vol.Range(140, 700)))   # °F
NUMBER, NAME, COLOR = vol.All(int, vol.Range(1, 9)), vol.All(str, vol.Length(max=40)), vol.Match(r"^#[0-9a-f]{6}$")
COMMANDS = (
    _watch(PAGES, "subscribe"),
    websocket_api.require_admin(_watch(SEEKERS, "seek")),
    _command("start", {**PROBE, vol.Required("food"): FOOD, vol.Optional("alert", default=None): ALERT, vol.Optional("plate", default=None): ALERT, vol.Optional("phones", default=[]): PHONES,
                       vol.Optional("thick", default=None): THICK, vol.Optional("method", default=None): METHOD, vol.Optional("heat", default=None): HEAT},
             _press(lambda k, m, who, now: k.start(m["probe"], m["food"], m["alert"], m["phones"], who, now, m["plate"], m["thick"], m["method"], m["heat"]))),
    _command("change", {**PROBE, vol.Optional("food"): FOOD, vol.Optional("alert"): ALERT, vol.Optional("plate"): ALERT, vol.Optional("phones"): PHONES, vol.Optional("thick"): THICK, vol.Optional("method"): METHOD, vol.Optional("heat"): HEAT},
             _press(lambda k, m, who, now: k.change(m["probe"], now, **{word: m[word] for word in ("food", "alert", "plate", "phones", "thick", "method", "heat") if word in m}))),
    _command("out", PROBE, _press(lambda k, m, who, now: k.out(m["probe"], now))),
    _command("back", PROBE, _press(lambda k, m, who, now: k.back(m["probe"]))),
    _command("end", PROBE, _press(lambda k, m, who, now: k.end(m["probe"], now))),
    _command("undo", {**PROBE, vol.Optional("press"): int}, _press(lambda k, m, who, now: k.undo(m["probe"], now, m.get("press")))),
    _command("mark", {**PROBE, vol.Required("kind"): vol.In(MARKS), vol.Optional("text", default=""): vol.All(str, vol.Length(max=60))},
             _press(lambda k, m, who, now: k.mark(m["probe"], m["kind"], now, m["text"]))),
    _command("unmark", {**PROBE, vol.Required("at"): int}, _press(lambda k, m, who, now: k.unmark(m["probe"], m["at"]))),
    _command("forget", COOK, _press(lambda k, m, who, now: k.forget(m["cook"]))),
    _command("review", {**COOK, vol.Required("verdict"): vol.In([None, "under", "right", "over"]), vol.Optional("note", default=""): vol.All(str, vol.Length(max=300)), vol.Optional("aim"): ALERT, vol.Optional("food"): FOOD},
             _press(lambda k, m, who, now: k.review(m["cook"], m["verdict"], m["note"], **{word: m[word] for word in ("aim", "food") if word in m}))),
    _command("probe/add", {vol.Required("address"): str, vol.Optional("number"): NUMBER, vol.Optional("name"): NAME, vol.Optional("color"): COLOR}, _add, admin=True),
    _command("probe/change", {**PROBE, vol.Optional("number"): NUMBER, vol.Optional("name"): NAME, vol.Optional("color"): COLOR}, _change, admin=True),
    _command("probe/remove", PROBE, _remove, admin=True),
    _pair,
    _command("station/change", {**STATION, vol.Optional("name"): NAME, vol.Optional("use"): bool}, _change_station, admin=True),
    _command("station/remove", STATION, _remove_station, admin=True),
    _command("phones", {}, _phones, admin=True),
    _command("phones/choose", {vol.Required("keys"): [str]}, _choose, admin=True),
    _command("phones/test", {vol.Required("key"): str, vol.Required("kind"): vol.In(["alarm", "card"])}, _test, admin=True),
    _command("settings", {vol.Optional("title"): vol.All(str, vol.Length(1, 40)), vol.Optional("sidebar"): bool, vol.Optional("auto"): bool}, _settings, admin=True),
)


@callback
def register(hass):
    for command in COMMANDS:
        websocket_api.async_register_command(hass, command)
