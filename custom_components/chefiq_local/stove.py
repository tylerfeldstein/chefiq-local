"""Between the kitchen, which knows the cooks, and Home Assistant: the radio, the page, the phones, the entities and the file."""

import asyncio
from collections import defaultdict
from datetime import timedelta
import logging
import time

from homeassistant.components.bluetooth import async_rediscover_address
from homeassistant.const import UnitOfTemperature
from homeassistant.core import CoreState, callback
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.event import async_track_time_interval

from . import alerts, phones, probes
from .const import DOCS, DOMAIN, PAGES, SEEKERS, TITLE
from .foods import menu
from .forecast import carryover, forecast
from .kitchen import Kitchen
from .panel import Panel
from .radio import Radio
from .store import CookStore

_LOGGER = logging.getLogger(__name__)
TICK = 5              # seconds
ASK_EVERY = 30        # seconds between two forecasts of a cook
SHARE = 20            # and at least this many times what the last one took, so a small computer has time for something else
BEGINNING = 180       # seconds after a start in which receivers and phones may still be on their way
UNKNOWN = 300         # seconds in which a probe said only what nobody understands
SET_BACK = 30         # seconds. A clock that is set back further than that is noticed


class Stove:
    def __init__(self, hass, entry, version):
        self.hass, self.entry, self.version = hass, entry, version
        self.kitchen, self.store, self.panel = Kitchen(), CookStore(hass), Panel(hass)
        self.radio = Radio(hass, self.heard)
        self.adders = []          # what adds the entities of a probe, one for each platform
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
        self.ends = [async_track_time_interval(self.hass, self.tick, timedelta(seconds=TICK), cancel_on_shutdown=True),
                     self.hass.bus.async_listen("mobile_app_notification_action", self.pressed)]
        self.greet()
        self.tell_seekers()

    async def stop(self, save=True):
        for end in self.ends:
            end()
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

    # ---- what was set ----

    @callback
    def units(self):
        """True if the unit of the house changed."""
        before, self.kitchen.celsius = self.kitchen.celsius, self.hass.config.units.temperature_unit == UnitOfTemperature.CELSIUS
        return before != self.kitchen.celsius

    @property
    def title(self):
        return self.entry.options.get("title") or TITLE

    @callback
    def sync(self):
        """Makes the kitchen fit to the entry. It can be called at any time, and what is right already stays as it is."""
        kitchen, wanted, now = self.kitchen, probes.listed(self.entry), time.time()
        kitchen.phones = {key: phone["name"] for key, phone in self.entry.options.get("phones", {}).items()}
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
                for add in self.adders:
                    add(key, one.subentry_id)
        names = {key: one.data["name"] for key, one in wanted.items()} | {self.entry.entry_id: self.title}
        for device in dr.async_entries_for_config_entry(registry := dr.async_get(self.hass), self.entry.entry_id):
            if name := next((names[key] for domain, key in device.identifiers if domain == DOMAIN and key in names), None):
                registry.async_update_device(device.id, name=name)
        if self.panel.base:
            self.entry.async_create_task(self.hass, self.panel.show(self.title, self.entry.options.get("sidebar", True)))

    @callback
    def synced(self):
        """After somebody changed the entry."""
        self.sync()
        self.store.soon(self.kitchen, now=True)
        self.greet()
        self.tell_seekers()
        self.changed()

    @callback
    def adds(self, make, async_add_entities):
        """A platform says how the entities of a probe are made: now for those that are there, later for one that is taken in."""
        def add(key, subentry_id):
            async_add_entities(make(self, key), config_subentry_id=subentry_id)
        self.adders.append(add)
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
        source, signal = voice.best(now)
        probe.facts.update(model=packet.model, protocol=packet.protocol, sensors=packet.sensors)
        for word in ("food", "chip"):
            if (value := getattr(packet, word)) is not None:
                probe.facts[word] = value
        if packet.kind == 1:
            probe.facts["missing"] = [i + 1 for i, tip in enumerate(packet.tips[:packet.sensors]) if tip is None]
        if probe.hear(now, packet.air, packet.tips, packet.battery, signal, source and self.radio.name(source)):
            self.tell({"type": "reading", "probe": probe.key, "row": probe.trail[-1]})
            self.store.soon(self.kitchen)
        self.seekers_soon()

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
            page.tell({"type": "menu", "foods": menu(), "phones": [{"key": key, "name": name} for key, name in chosen.items()], "mine": phones.mine(self.hass, chosen, page.user),
                       "units": "C" if self.kitchen.celsius else "F", "manage": page.user.is_admin, "version": self.version, "page": self.panel.path, "title": self.title,
                       "sidebar": self.entry.options.get("sidebar", True)})
            page.tell({"type": "past", "past": self.kitchen.past})
            for key in self.kitchen.probes:
                page.tell({"type": "trail", "probe": key, "rows": self.kitchen.trail(key)})
            page.tell(self.now(page.user))

    def now(self, user, view=None):
        """view: the same for every page, so it is made once. Only those who manage the thermometers see their addresses."""
        view = view or self.view()
        return {**view, "probes": [{**probe, "address": self.kitchen.probes[probe["key"]].address} for probe in view["probes"]]} if user.is_admin else view

    def view(self):
        view = {"type": "now", **self.kitchen.view(time.time())}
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
        if offset < self.offset - SET_BACK:
            self.kitchen.shift(offset - self.offset)
        self.offset = offset
        self.radio.tidy()
        if self.units():
            self.greet()
        try:
            due = self.kitchen.tick(now)
            self.fine("tick")
        except Exception:   # the page and the other cooks go on
            due = []
            self.log("tick", "Following the cooks failed")
        for cook, kind, title, message in due:
            for phone in cook["phones"]:
                self.send(phone, alerts.alert(cook["probe"], kind, title, message, f"/{self.panel.path}"))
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
        for cook in list(kitchen.cooks.values()):
            try:
                if not cook["asked"] or (now - cook["asked"] >= ASK_EVERY and self.hass.loop.time() >= self.rest_until):
                    cook["asked"] = now
                    if question := kitchen.question(cook):
                        answer = await self.calculate(forecast, question["rows"], question["target"])
                        # Nobody pressed anything in the meantime
                        if kitchen.cooks.get(cook["probe"]) is cook and not cook["out"] and cook["alert"] == question["target"]:
                            kitchen.answer(cook, answer, now, question["rows"][-1][0])
                            self.changed()
                    else:
                        kitchen.answer(cook, None, now, 0)
                if rows := kitchen.rest_question(cook):
                    kitchen.rest_answer(cook, await self.calculate(carryover, rows))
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
        key = action.removeprefix(alerts.OUT)
        if action.startswith(alerts.OUT) and key in self.kitchen.cooks:
            now = time.time()
            self.kitchen.press(key, now, lambda: self.kitchen.out(key, now))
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
