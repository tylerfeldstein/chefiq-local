"""What can be put right with one press."""

import probatio as vol

from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow

from .probes import the_entry


class PhoneGone(RepairsFlow):
    """Takes the phone from the list."""

    async def async_step_init(self, user_input=None):
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is None:
            return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}), description_placeholders={"phone": self.data["name"]})
        if entry := the_entry(self.hass):
            left = {key: phone for key, phone in entry.options.get("phones", {}).items() if key != self.data["phone"]}
            self.hass.config_entries.async_update_entry(entry, options={**entry.options, "phones": left})
        return self.async_create_entry(data={})


async def async_create_fix_flow(hass, issue_id, data):
    return PhoneGone() if issue_id.startswith("phone_gone") else ConfirmRepairFlow()
