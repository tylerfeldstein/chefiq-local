"""Taking in thermometers and pairing base stations from Settings: the one that Home Assistant found by itself, one that is sought, and what can
be changed later."""

import asyncio

import probatio as vol

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState, ConfigFlow, ConfigSubentryData, ConfigSubentryFlow, FlowType, OptionsFlow
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.selector import (
    ColorRGBSelector, NumberSelector, NumberSelectorConfig, NumberSelectorMode, SelectOptionDict, SelectSelector, SelectSelectorConfig, SelectSelectorMode,
)
from homeassistant.util.unit_conversion import TemperatureConverter

from . import probes, station
from .const import DOMAIN, PROBE, STATION, TITLE
from .kitchen import Refused
from .radio import Radio

SEEK = 60       # seconds
GATHER = 10     # after the first one, for the others and for its number, which it says about every seven seconds
NUMBER = NumberSelector(NumberSelectorConfig(min=1, max=9, step=1, mode=NumberSelectorMode.BOX))


class Listens:
    """A dialog that hears the thermometers itself: it is there before the integration runs."""

    radio = None

    def listen(self):
        if not self.radio:
            self.radio = Radio(self.hass, lambda voice, packet: None)
            self.radio.start()
        return self.radio

    @callback
    def async_remove(self):
        if self.radio:
            self.radio.stop()

    def ask_number(self, voice, entry, user_input, take):
        """Its number is taken over from what it says. The form asks for it only if it did not say one, or if another thermometer has it.
        take(data) ends the dialog."""
        said, errors = voice.suggests(), {}
        free = said and said["number"] and probes.suggest(entry, said["number"]) == said["number"]
        if user_input is not None:
            given = user_input.get("number")
            try:
                return take(probes.new(entry, voice.address, given and int(given), said=said))
            except Refused as err:
                errors["base"] = err.code
        fields = {} if free and not errors else {vol.Required("number", default=probes.suggest(entry, said and said["number"])): NUMBER}
        return self.async_show_form(step_id="number", data_schema=vol.Schema(fields), errors=errors, description_placeholders={"name": _called(voice)})


def _called(voice):
    return voice.name or f"{voice.model} …{voice.address[-5:]}"


class CookFlow(Listens, ConfigFlow, domain=DOMAIN):
    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry):
        return {PROBE: ThermometerFlow, STATION: StationFlow}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return CookOptions()

    async def async_step_user(self, user_input=None):
        """Also without a thermometer in reach. The next dialog seeks one."""
        if probes.the_entry(self.hass):
            return self.async_abort(reason="already_there")
        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=vol.Schema({}))
        return await self._entry([])

    async def async_step_bluetooth(self, discovery_info):
        await self.async_set_unique_id(discovery_info.address.upper())
        self._abort_if_unique_id_configured()   # it was ignored
        entry = probes.the_entry(self.hass)
        if entry and any(one.unique_id == self.unique_id for one in entry.subentries.values()):
            return self.async_abort(reason="known")
        self.listen().hear(discovery_info)
        if not (voice := self.radio.voices.get(discovery_info.address)):   # the base station has the same maker, and so may things that nobody knows
            return self.async_abort(reason="not_a_thermometer")
        self._voice = voice
        return await self.async_step_number()

    async def async_step_number(self, user_input=None):
        self.context["title_placeholders"] = {"name": _called(self._voice)}
        entry, answer = probes.the_entry(self.hass), None

        @callback
        def take(one):
            nonlocal answer
            if entry:
                probes.add(self.hass, entry, one, self.flow_id)
                return self.async_abort(reason="added", description_placeholders={"name": one["name"]})
            answer = [ConfigSubentryData(data=one, subentry_type=PROBE, title=one["name"], unique_id=one["address"])]
            return None
        form = self.ask_number(self._voice, entry, user_input, take)
        return form if answer is None else await self._entry(answer)

    async def _entry(self, taken):
        """There is one entry for everything. Its unique id is not that of a thermometer, or this one could not be found again after it was removed."""
        await self.async_set_unique_id(DOMAIN, raise_on_progress=False)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=TITLE, data={}, options={}, subentries=taken)

    async def async_on_create_entry(self, result):
        if self.source == SOURCE_USER:
            seek = await self.hass.config_entries.subentries.async_init((result["result"].entry_id, PROBE), context={"source": SOURCE_USER})
            if seek["type"] is not FlowResultType.ABORT:   # without a receiver. The page says what to do about it
                result["next_flow"] = (FlowType.CONFIG_SUBENTRIES_FLOW, seek["flow_id"])
        return result


class ThermometerFlow(Listens, ConfigSubentryFlow):
    """Seeks a thermometer, or changes one."""

    _seeking = _voice = None

    async def async_step_user(self, user_input=None):
        radio = self.listen()
        if radio.problem() == "none":
            return self.async_abort(reason="no_receiver")
        if not self._seeking:
            self._seeking = self.hass.async_create_task(self._seek(), "chefiq_local seek")
        if not self._seeking.done():
            return self.async_show_progress(step_id="user", progress_action="seek", progress_task=self._seeking)
        self._seeking = None
        return self.async_show_progress_done(next_step_id="pick" if self._found() else "nothing")

    def _found(self):
        known = probes.listed(self._get_entry())
        return [f for f in self.radio.heard() if probes.key_of(f["address"]) not in known]

    async def _seek(self):
        began, first = self.hass.loop.time(), None
        while (passed := self.hass.loop.time() - began) < SEEK:
            if self._found():
                first = first or passed
                if passed - first >= GATHER:
                    return
            self.async_update_progress(passed / SEEK)
            await asyncio.sleep(1)

    async def async_step_nothing(self, user_input=None):
        if user_input is None:
            return self.async_show_form(step_id="nothing", data_schema=vol.Schema({}))
        return await self.async_step_user()

    async def async_step_pick(self, user_input=None):
        if user_input is not None:
            self._voice = self.radio.voices[user_input["thermometer"]]
            return await self.async_step_number({} if self._voice.name else None)
        if not (found := self._found()):   # it went away while the list was open
            return await self.async_step_nothing()
        choice = SelectSelector(SelectSelectorConfig(options=[SelectOptionDict(value=f["address"], label=self._label(f)) for f in found], mode=SelectSelectorMode.LIST))
        return self.async_show_form(step_id="pick", data_schema=vol.Schema({vol.Required("thermometer", default=found[0]["address"]): choice}))

    def _label(self, found):
        unit = self.hass.config.units.temperature_unit
        warm = min((t for t in found["tips"] if t is not None), default=None)
        return ", ".join(t for t in (_called(self.radio.voices[found["address"]]), warm is not None and f"{TemperatureConverter.convert(warm, '°F', unit):.0f} {unit}",
                                     found["signal"] and f"{found['signal']} dBm") if t)

    async def async_step_number(self, user_input=None):
        @callback
        def take(one):
            probes.settled(self.hass, one["address"])
            return self.async_create_entry(title=one["name"], data=one, unique_id=one["address"])
        return self.ask_number(self._voice, self._get_entry(), user_input, take)

    async def async_step_reconfigure(self, user_input=None):
        one, errors = self._get_reconfigure_subentry(), {}
        now = {"number": one.data["number"], "name": one.data["name"], "color": list(bytes.fromhex(one.data["color"][1:]))}
        if user_input is not None:
            try:
                probes.change(self.hass, self._get_entry(), probes.key_of(one.data["address"]), int(user_input["number"]), user_input.get("name", ""), f"#{bytes(user_input['color']).hex()}")
                return self.async_abort(reason="reconfigure_successful", translation_domain=HOMEASSISTANT_DOMAIN)
            except Refused as err:
                now, errors["base"] = user_input, err.code
        fields = {vol.Required("number"): NUMBER, vol.Optional("name"): vol.All(str, vol.Length(max=40)), vol.Required("color"): ColorRGBSelector()}
        return self.async_show_form(step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), now), errors=errors)


class StationFlow(ConfigSubentryFlow):
    """Pairs with a base station, or changes one."""

    _pairing = None

    async def async_step_user(self, user_input=None):
        entry = self._get_entry()
        if entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        if entry.runtime_data.radio.problem() == "none":
            return self.async_abort(reason="no_receiver")
        if user_input is None and not self._pairing:
            return self.async_show_form(step_id="user", data_schema=vol.Schema({}))
        if not self._pairing:
            self._pairing = self.hass.async_create_background_task(entry.runtime_data.pair(lambda step, **more: None), "chefiq_local pairing")
        if not self._pairing.done():
            return self.async_show_progress(step_id="user", progress_action="pair", progress_task=self._pairing)
        return self.async_show_progress_done(next_step_id="paired")

    async def async_step_paired(self, user_input=None):
        """The end, or what went wrong, and once more from the beginning."""
        if user_input is not None:
            self._pairing = None
            return await self.async_step_user(user_input)
        try:
            one, new = self._pairing.result()
        except Refused as err:
            return self.async_show_form(step_id="paired", data_schema=vol.Schema({}), errors={"base": err.code})
        if not new:
            return self.async_abort(reason="paired_again", description_placeholders={"name": one["name"]})
        return self.async_create_entry(title=one["name"], data=one, unique_id=one["address"])

    async def async_step_reconfigure(self, user_input=None):
        one = self._get_reconfigure_subentry()
        if user_input is not None:
            station.change(self.hass, self._get_entry(), probes.key_of(one.data["address"]), user_input["name"], user_input["use"])
            return self.async_abort(reason="reconfigure_successful", translation_domain=HOMEASSISTANT_DOMAIN)
        fields = {vol.Required("name", default=one.data["name"]): vol.All(str, vol.Length(1, 40)), vol.Required("use", default=one.data["use"]): bool}
        return self.async_show_form(step_id="reconfigure", data_schema=vol.Schema(fields))


class CookOptions(OptionsFlow):
    """The way back when the page is not in the side bar."""

    async def async_step_init(self, user_input=None):
        options = self.config_entry.options
        if user_input is not None:
            return self.async_create_entry(data={**options, "title": user_input["title"].strip() or TITLE, "sidebar": user_input["sidebar"]})
        fields = {vol.Required("title", default=options.get("title") or TITLE): vol.All(str, vol.Length(max=40)), vol.Required("sidebar", default=options.get("sidebar", True)): bool}
        return self.async_show_form(step_id="init", data_schema=vol.Schema(fields))
