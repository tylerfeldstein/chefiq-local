"""Between the kitchen, which knows the cooks, and Home Assistant: the radio, the page, the phones, the entities and the file."""

import asyncio
from collections import defaultdict
from datetime import timedelta
from functools import partial
import logging
import time

from homeassistant.components.bluetooth import async_rediscover_address
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, UnitOfTemperature
from homeassistant.core import CoreState, callback
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from . import alerts, phones, probes, station
from .const import DOCS, DOMAIN, PAGES, PROBE, SEEKERS, STATION, TITLE
from .foods import METHODS, menu
from .forecast import carryover, forecast
from .kitchen import Kitchen, Refused, key_of
from .panel import Panel
from .radio import TEMPERATURES, Radio
from .store import CookStore

_LOGGER = logging.getLogger(__name__)
TICK = 5              # seconds
ASK_EVERY = 30        # seconds between two forecasts of a cook
SHARE = 20            # and at least this many times what the last one took, so a small computer has time for something else
BEGINNING = 180       # seconds after a start in which receivers and phones may still be on their way
UNKNOWN = 300         # seconds in which a probe said only what nobody understands
SET_BACK = 30         # seconds. A clock that jumps further than that is noticed

HALVES = {"US", "CA", "AU", "NZ", "PH", "IN", "PK", "BD", "EG", "SA", "CO", "MY"}   # the countries that write a time of day in two halves


class Stove:
    def __init__(self, hass, entry, version):
        self.hass, self.entry, self.version = hass, entry, version
        self.kitchen, self.store, self.panel = Kitchen(), CookStore(hass), Panel(hass)
        self.radio = Radio(hass, self.heard)
        self.stations = {}        # key -> Station: the base stations that were paired
        self.adders = []          # (what for, what adds its entities), for each platform
        self.entities = set()
        self.cards = {}           # (phone, tag) -> (moment, news) that was sent last
        self.turns = defaultdict(asyncio.Lock)   # phone -> its messages go out one after the other
        self.asking = None        # the task of the forecasts
        self.rest_until = 0       # in the loop's time
        self.took = None          # seconds, the last forecast
        self.began = hass.loop.time()
        self.offset = time.time() - hass.loop.time()   # between the clock and the time that passes
        self.troubles = set()     # the repair issues that are there
        self.logged = set()       # what was said in the log and is not over yet
        self.told_radio = None    # what the pages that seek know of the receivers
        self.telling = None       # the timer for them
        self.device = None        # the device that stands for all of it
        self.bells = {}           # probe -> its event entity
        self.past = []            # the past cooks that the pages know
        self.ends = []            # what ends the listening and the timer

    # ---- it begins and ends ----

    async def start(self):
        await self.panel.serve()
        self.units()
        self.sync()
        if aside := await self.store.fill(self.kitchen):
            ir.async_create_issue(self.hass, DOMAIN, "store_broken", is_fixable=True, severity=ir.IssueSeverity.WARNING, translation_key="store_broken", translation_placeholders={"file": aside})
        self.past = [cook["id"] for cook in self.kitchen.past]
        self.device = dr.async_get(self.hass).async_get_or_create(
            config_entry_id=self.entry.entry_id, identifiers={(DOMAIN, self.entry.entry_id)}, name=self.title, manufacturer="Chef iQ (local)",
            entry_type=dr.DeviceEntryType.SERVICE, sw_version=self.version, configuration_url=f"homeassistant://{self.panel.path}" if self.panel.shown else None).id

    @callback
    def run(self):
        """When the entities are there."""
        self.sync()   # somebody may have changed something while it started
        for probe in self.kitchen.probes.values():
            self.radio.follow(probe.address)
        self.radio.start()
        self.relays()
        self.ends = [async_track_time_interval(self.hass, self.tick, timedelta(seconds=TICK), cancel_on_shutdown=True),
                     self.hass.bus.async_listen("mobile_app_notification_action", self.pressed),
                     self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self.hang_up)]
        self.greet()
        self.tell_seekers()

    async def stop(self, save=True):
        for end in self.ends:
            end()
        await self.hang_up()
        self.radio.stop()
        self.panel.hide()
        if self.telling:
            self.telling.cancel()
        for name in list(self.troubles):
            self.trouble(name, False)
        for page in self.hass.data[PAGES] | self.hass.data[SEEKERS]:
            page.tell({"type": "away"})
        if save:
            await self.store.async_save(self.kitchen.dump())

    async def hang_up(self, _=None):
        """Lets go of the base stations, so that they can be reached by somebody else."""
        await asyncio.gather(*(one.end() for one in self.stations.values()))

    # ---- what was set ----

    @callback
    def units(self):
        """True if the unit of the house changed."""
        self.kitchen.clock = self.written
        before, self.kitchen.celsius = self.kitchen.celsius, self.hass.config.units.temperature_unit == UnitOfTemperature.CELSIUS
        return before != self.kitchen.celsius

    def written(self, moment):
        """A time of day as people write it where the house stands."""
        there = dt_util.as_local(dt_util.utc_from_timestamp(moment))
        return f"{there.hour % 12 or 12}:{there:%M} {'AM' if there.hour < 12 else 'PM'}" if self.hass.config.country in HALVES else f"{there:%H:%M}"

    @property
    def title(self):
        return self.entry.options.get("title") or TITLE

    @callback
    def sync(self):
        """Makes the kitchen fit to the entry. It can be called at any time, and what is right already stays as it is."""
        kitchen, wanted, now = self.kitchen, probes.listed(self.entry), time.time()
        kitchen.phones = {key: phone["name"] for key, phone in self.entry.options.get("phones", {}).items()}
        kitchen.auto = self.entry.options.get("auto", True)
        for cook in kitchen.cooks.values():
            cook["phones"] = [p for p in cook["phones"] if p in kitchen.phones]
        for key in [key for key in kitchen.probes if key not in wanted]:
            address = kitchen.probes[key].address
            if self.ends:
                self.radio.leave(address)
            kitchen.take(key, now)
            self.trouble(f"unknown_packets_{key}", False)
            async_rediscover_address(self.hass, address)
        for key, one in wanted.items():
            new = key not in kitchen.probes
            kitchen.put(key, **one.data)
            if new:
                if self.ends:   # not before the stored readings are there, or they would take the place of what is heard
                    self.radio.follow(one.data["address"])
                for kind, add in self.adders:
                    if kind == PROBE:
                        add(key, one.subentry_id)
        if self.ends:
            self.relays()
        names = {key: one.data["name"] for key, one in (wanted | station.listed(self.entry)).items()} | {self.entry.entry_id: self.title}
        for device in dr.async_entries_for_config_entry(registry := dr.async_get(self.hass), self.entry.entry_id):
            if name := next((names[key] for domain, key in device.identifiers if domain == DOMAIN and key in names), None):
                registry.async_update_device(device.id, name=name)
        if self.panel.base:
            self.entry.async_create_task(self.hass, self.panel.show(self.title, self.entry.options.get("sidebar", True)))

    @callback
    def relays(self):
        """Makes the base stations fit to the entry."""
        wanted = station.listed(self.entry)
        for key in [key for key in self.stations if key not in wanted]:
            gone = self.stations.pop(key)
            del self.radio.relays[gone.address]
            self.trouble(f"station_stuck_{key}", False)
            self.hass.async_create_background_task(gone.end(for_good=True), "chefiq_local unpair")   # it goes on when the entry is unloaded
        for key, one in wanted.items():
            if key in self.stations:
                self.stations[key].set(one.data["name"], one.data["use"])
                continue
            self.stations[key] = self.radio.relays[one.data["address"]] = station.Station(self.hass, one.data, self.radio.passed_on, self.changed)
            self.stations[key].work()
            for kind, add in self.adders:
                if kind == STATION:
                    add(key, one.subentry_id)

    @callback
    def synced(self):
        """After somebody changed the entry."""
        self.sync()
        self.store.soon(self.kitchen, now=True)
        self.greet()
        self.tell_seekers()
        self.changed()

    @callback
    def adds(self, make, async_add_entities, kind=PROBE):
        """A platform says how the entities of a probe or a base station are made: now for those that are there, later for one that is taken in."""
        def add(key, subentry_id):
            async_add_entities(make(self, key), config_subentry_id=subentry_id)
        self.adders.append((kind, add))
        if kind == PROBE:   # the base stations come when all platforms are there
            for key, one in probes.listed(self.entry).items():
                if key in self.kitchen.probes:
                    add(key, one.subentry_id)

    # ---- the probes ----

    @callback
    def heard(self, voice, packet):
        if not (probe := next((p for p in self.kitchen.probes.values() if p.address == voice.address), None)):
            self.seekers_soon()
            return
        now = time.time()
        for word in ("model", "protocol", "sensors", "food", "chip"):
            if (value := getattr(packet, word)) is not None:
                probe.facts[word] = value
        self.seekers_soon()
        if voice.dock:   # it is charging and measures nothing
            probe.battery = probe.battery if packet.battery is None else packet.battery
            new, probe.in_dock = not probe.in_dock, now
            if new:
                self.store.soon(self.kitchen, now=True)
            return
        source, signal = voice.best(now)
        if packet.kind == TEMPERATURES:
            probe.facts["missing"] = [i + 1 for i, tip in enumerate(packet.tips[:probe.facts["sensors"]]) if tip is None]
        if probe.hear(now, packet.air, packet.tips, packet.battery, signal, source and self.radio.name(source)):
            self.tell({"type": "reading", "probe": probe.key, "row": probe.trail[-1]})
            self.store.soon(self.kitchen)

    @callback
    def look_into_docks(self):
        """Only a base station can say that a probe lies in its dock, and it goes off by itself when all of them do. So what it said last holds until
        the probe is heard. Not with a cook on it: that one must be missed when nobody hears it any more."""
        now = time.time()
        for probe in self.kitchen.probes.values():
            voice = self.radio.voices.get(probe.address)
            if voice and voice.dock:
                probe.docked = voice.dock in self.radio.relays and self.radio.relays[voice.dock].connected or None
            else:
                probe.docked = None if probe.quiet(now) else False
            if probe.docked is None and probe.in_dock and probe.key not in self.kitchen.cooks:
                probe.docked = True

    # ---- the base stations ----

    async def pair(self, tell, address=None):
        """Pairs with this base station, or with any whose button is pressed. tell(step, more) hears how far it is. The answer: its data, and whether
        it is a new one. One that was paired before and does not get a connection, as after it was reset, is paired again."""
        def there():
            if (one := self.stations.get(key_of(address))) and one.connected:
                raise Refused("known", "This base station is paired already")
            return one
        if address:
            there()
        tell("waiting", left=station.PRESSED)
        address, name = await station.pressed(self.hass, address)
        tell("connecting")
        if old := there():
            await old.rest()
        try:
            await station.bond(self.hass, address, name)
        finally:
            if old:
                old.work()
        return station.data(address, name), not old

    # ---- the pages ----

    @callback
    def tell(self, message):
        for page in list(self.hass.data[PAGES]):
            page.tell(message)

    @callback
    def greet(self, only=None):
        """Everything that a page has to know, when it opens or when something of it was set."""
        for page in [only] if only else list(self.hass.data[PAGES]):
            chosen = self.kitchen.phones
            page.tell({"type": "menu", "foods": menu(), "methods": METHODS, "phones": [{"key": key, "name": name} for key, name in chosen.items()], "mine": phones.mine(self.hass, chosen, page.user),
                       "units": "C" if self.kitchen.celsius else "F", "manage": page.user.is_admin, "version": self.version, "page": self.panel.path, "title": self.title,
                       "sidebar": self.entry.options.get("sidebar", True), "auto": self.kitchen.auto})
            page.tell({"type": "past", "past": self.kitchen.past})
            for key in self.kitchen.probes:
                page.tell({"type": "trail", "probe": key, "rows": self.kitchen.trail(key)})
            page.tell(self.now(page.user))

    def now(self, user, view=None):
        """view: the same for every page, so it is made once. Only those who manage the thermometers and base stations see their addresses."""
        view = view or self.view()
        if not user.is_admin:
            return view
        return {**view, "probes": [{**probe, "address": self.kitchen.probes[probe["key"]].address} for probe in view["probes"]],
                "stations": [{**one, "address": self.stations[one["key"]].address} for one in view["stations"]]}

    def view(self):
        self.look_into_docks()
        view = {"type": "now", **self.kitchen.view(time.time())}
        view["stations"] = [{"key": key, "name": one.name, "use": one.use, "connected": one.connected, "heard": one.heard and round(one.heard), "signal": one.signal,
                             "via": one.source and self.radio.name(one.source), "probes": [p.key for p in self.kitchen.probes.values() if p.address in one.members]}
                            for key, one in self.stations.items()]
        for probe in view["probes"]:
            probe["reach"] = self.radio.reach(self.kitchen.probes[probe["key"]].address)
        return view

    @callback
    def changed(self):
        if pages := list(self.hass.data[PAGES]):
            view = self.view()
            for page in pages:
                page.tell(self.now(page.user, view))
        for entity in list(self.entities):
            entity.refresh()

    @callback
    def seekers_soon(self):
        """At most once a second."""
        if self.hass.data[SEEKERS] and not self.telling:
            self.telling = self.hass.loop.call_later(1, self.tell_seekers)

    @callback
    def tell_seekers(self, only=None):
        if not only and self.telling:
            self.telling.cancel()
            self.telling = None
        there = [only] if only else list(self.hass.data[SEEKERS])
        if not there:
            return
        radio = {"type": "radio", **self.radio.say()}
        for page in there:
            if only or radio != self.told_radio:
                page.tell(radio)
            page.tell({"type": "heard", "list": self.radio.heard()})
        self.told_radio = radio

    @callback
    def pressed_by_hand(self, again=None, past=False):
        """After somebody pressed something. again: the probe whose cook begins or ends, which shows another stretch of its readings."""
        self.store.soon(self.kitchen, now=True)
        if past:
            self.tell({"type": "past", "past": self.kitchen.past})
        if again in self.kitchen.probes:
            self.tell({"type": "trail", "probe": again, "rows": self.kitchen.trail(again)})
        self.tick()

    # ---- time passes ----

    @callback
    def tick(self, _=None):
        now = time.time()
        offset = now - self.hass.loop.time()
        if (jump := offset - self.offset) < -SET_BACK:
            self.kitchen.shift(jump)
        elif jump > SET_BACK and self.kitchen.behind:   # it is right again, as on a small computer that has reached a time server
            self.kitchen.shift(min(jump, self.kitchen.behind))
        self.offset = offset
        self.radio.tidy()
        if self.units():
            self.greet()
        self.look_into_docks()
        try:
            due = self.kitchen.tick(now)
            self.fine("tick")
        except Exception:   # the page and the other cooks go on
            due = []
            self.log("tick", "Following the cooks failed")
        for cook, kind, title, message in due:
            for phone in cook["phones"]:
                self.send(phone, alerts.alert(cook["probe"], kind, title, message, f"/{self.panel.path}", loud=self.kitchen.loud(cook, kind), wraps=self.kitchen.wraps(cook)))
        for key in self.kitchen.fresh:   # its page shows another stretch of the readings now
            self.tell({"type": "trail", "probe": key, "rows": self.kitchen.trail(key)})
        self.kitchen.fresh = []
        self.show_cards(now)
        self.happened()
        if due:
            self.store.soon(self.kitchen, now=True)
        if not self.asking or self.asking.done():
            self.asking = self.entry.async_create_background_task(self.hass, self.ask(now), "chefiq_local forecast")
        self.look_around(now)
        self.changed()
        self.tell_seekers()

    @callback
    def happened(self):
        """The events, once each, after everything that can cause one."""
        news, self.kitchen.news = self.kitchen.news, []
        for key, kind, food, temperature in news:
            if bell := self.bells.get(key):
                bell(kind, food, temperature)
        past = [cook["id"] for cook in self.kitchen.past]
        if past != self.past:   # one is over, perhaps by itself, or was taken back or deleted
            self.tell({"type": "past", "past": self.kitchen.past})
        self.past = past

    async def ask(self, now):
        kitchen = self.kitchen
        # The one that waits for the longest time first, or on a slow computer, where only one has its turn, it would always be the same
        for cook in sorted(kitchen.cooks.values(), key=lambda cook: cook["asked"]):
            try:
                if not cook["asked"] or (now - cook["asked"] >= ASK_EVERY and self.hass.loop.time() >= self.rest_until):
                    cook["asked"] = now
                    if question := kitchen.question(cook):
                        answer = await self.calculate(partial(forecast, **question))
                        # Nobody pressed anything in the meantime
                        if kitchen.cooks.get(cook["probe"]) is cook and not cook["out"] and cook["alert"] == question["target"]:
                            kitchen.answer(cook, answer, now, question["rows"][-1][0])
                            self.changed()
                    else:
                        kitchen.answer(cook, None, now, 0)
                    if question := kitchen.rest_question(cook):
                        answer = await self.calculate(partial(carryover, **question))
                        if kitchen.cooks.get(cook["probe"]) is cook and cook["out"] == question["out"]:
                            kitchen.rest_answer(cook, answer)
                            self.changed()
                self.fine(f"forecast {cook['id']}")
            except Exception:   # without a forecast the page still shows the temperatures, and the alerts still come. The next cook is asked too
                self.log(f"forecast {cook['id']}", "The forecast failed")

    async def calculate(self, function, *question):
        began = self.hass.loop.time()
        try:
            return await self.hass.async_add_executor_job(function, *question)
        finally:
            self.took = self.hass.loop.time() - began
            self.rest_until = self.hass.loop.time() + SHARE * self.took

    # ---- the phones ----

    @callback
    def send(self, phone, message):
        self.entry.async_create_background_task(self.hass, self._send(phone, message), "chefiq_local message")

    async def _send(self, phone, message):
        async with self.turns[phone]:
            try:
                await phones.write(self.hass, phone, message)
                self.fine(f"phone {phone}")
            except Exception as err:   # one phone that is gone must not keep the alert from the others
                self.log(f"phone {phone}", "A message to %s did not go out: %s", self.kitchen.phones.get(phone, "a phone"), err or type(err).__name__, trace=False)

    @callback
    def show_cards(self, now):
        for phone in self.kitchen.phones.keys() | {phone for phone, _ in self.cards}:
            cards = alerts.cards(self.kitchen, phone, now, f"/{self.panel.path}")
            for who, tag in [sent for sent in self.cards if sent[0] == phone and sent[1] not in cards]:
                del self.cards[who, tag]
                self.send(phone, cleared(tag))
            for tag, (news, card) in cards.items():
                if alerts.worth_sending(self.cards.get((phone, tag)), news, now):
                    self.cards[phone, tag] = (now, news)
                    self.send(phone, card)

    @callback
    def pressed(self, event):
        """The key on an alert."""
        action = event.data.get("action") or ""
        what = next((one for one in (alerts.OUT, alerts.WRAPPED, alerts.SEEN) if action.startswith(one)), "")
        key = action.removeprefix(what)
        if what and key in self.kitchen.cooks:
            now, kitchen = time.time(), self.kitchen
            if what == alerts.SEEN:
                kitchen.cooks[key]["chill"] = None
            else:
                kitchen.press(key, now, lambda: kitchen.out(key, now) if what == alerts.OUT else kitchen.mark(key, "wrapped", now))
            self.pressed_by_hand()

    # ---- what is wrong ----

    @callback
    def look_around(self, now):
        """Says what somebody has to do something about, and takes it back when it is over."""
        if self.hass.state is CoreState.running and self.hass.loop.time() - self.began > BEGINNING:
            self.trouble("no_receiver", self.radio.problem() is not None, learn_more_url=f"{DOCS}reach.md")
            for key, name in self.kitchen.phones.items():
                self.trouble(f"phone_gone_{key}", not phones.service(self.hass, key), "phone_gone", {"phone": name}, fixable=True, data={"phone": key, "name": name})
            for name in [n for n in self.troubles if n.startswith("phone_gone_") and n.removeprefix("phone_gone_") not in self.kitchen.phones]:
                self.trouble(name, False)
        for key, probe in self.kitchen.probes.items():
            voice = self.radio.voices.get(probe.address)
            self.trouble(f"unknown_packets_{key}", bool(voice and voice.unknown_since and now - voice.unknown_since > UNKNOWN), "unknown_packets", {"name": probe.name},
                         learn_more_url=f"{DOCS}developers/protocol.md")
        for key, one in self.stations.items():
            self.trouble(f"station_stuck_{key}", one.stuck(), "station_stuck", {"name": one.name}, learn_more_url=f"{DOCS}troubleshooting.md#a-paired-base-station-doesnt-connect")

    @callback
    def trouble(self, name, there, key=None, words=None, fixable=False, data=None, learn_more_url=None):
        if there == (name in self.troubles):
            return
        if there:
            self.troubles.add(name)
            ir.async_create_issue(self.hass, DOMAIN, name, is_fixable=fixable, severity=ir.IssueSeverity.WARNING, translation_key=key or name, translation_placeholders=words, data=data,
                                  learn_more_url=learn_more_url)
        else:
            self.troubles.discard(name)
            ir.async_delete_issue(self.hass, DOMAIN, name)

    def log(self, what, text, *words, trace=True):
        """Once, until it was fine again."""
        if what not in self.logged:
            self.logged.add(what)
            _LOGGER.error(text, *words, exc_info=trace)

    def fine(self, what):
        self.logged.discard(what)


def cleared(tag):
    return {"message": "clear_notification", "data": {"tag": tag}}
