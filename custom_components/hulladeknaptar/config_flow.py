"""Setup in the UI: the town, then the street and the district where they matter; the reminders are options."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TimeSelector,
)

from .const import (
    CONF_DISTRICT,
    CONF_EVENING,
    CONF_EVENING_TIME,
    CONF_MORNING,
    CONF_MORNING_TIME,
    CONF_STREET,
    CONF_TARGETS,
    CONF_TOWN,
    DEFAULT_OPTIONS,
    DOMAIN,
    PAGE,
)
from .schedule import Place, YearFile
from .source import async_get_source

REMINDERS = vol.Schema(
    {
        vol.Required(CONF_EVENING): BooleanSelector(),
        vol.Required(CONF_EVENING_TIME): TimeSelector(),
        vol.Required(CONF_MORNING): BooleanSelector(),
        vol.Required(CONF_MORNING_TIME): TimeSelector(),
        vol.Optional(CONF_TARGETS): EntitySelector(EntitySelectorConfig(domain="notify", multiple=True)),
    }
)


def _choice(field: str, options: list[str]) -> vol.Schema:
    """A short list or a search field.

    Not required for the form, because the frontend would choose the first one by itself, and the search field takes any
    text: the steps check the answer.
    """
    if len(options) < 5:
        config = SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST)
    else:
        config = SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN, custom_value=True)
    return vol.Schema({vol.Optional(field): SelectSelector(config)})


class HulladekConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a place."""

    VERSION = 1

    def __init__(self) -> None:
        """Start empty."""
        self._file: YearFile | None = None
        self._town = ""
        self._street: str | None = None
        self._district: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """The reminders."""
        return OptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The town."""
        if self._file is None:
            source = async_get_source(self.hass)
            await source.async_check()
            # The newest one: in December the town may be new in next year's, or only that one is there
            self._file = source.files[max(source.files)] if source.files else None
            if self._file is None:
                return self.async_abort(reason="cannot_connect")
        errors = {}
        if user_input is not None and user_input.get(CONF_TOWN) not in self._file.towns:
            errors[CONF_TOWN] = "not_in_list"
        elif user_input is not None:
            self._town = user_input[CONF_TOWN]
            return await (self.async_step_street() if self._file.streets(self._town) else self._to_reminders())
        return self.async_show_form(
            step_id="user",
            data_schema=_choice(CONF_TOWN, self._file.towns),
            errors=errors,
            description_placeholders={"page": PAGE},
        )

    async def async_step_street(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The street, in the towns with districts."""
        assert self._file
        streets = self._file.streets(self._town)
        errors = {}
        if user_input is not None and user_input.get(CONF_STREET) not in streets:
            errors[CONF_STREET] = "not_in_list"
        elif user_input is not None:
            self._street = user_input[CONF_STREET]
            several = len(self._file.districts(self._town, self._street)) > 1
            return await (self.async_step_district() if several else self._to_reminders())
        return self.async_show_form(
            step_id="street",
            data_schema=_choice(CONF_STREET, streets),
            errors=errors,
            description_placeholders={"town": self._town},
        )

    async def async_step_district(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The district, in the few streets with more than one."""
        assert self._file and self._street
        districts = self._file.districts(self._town, self._street)
        errors = {}
        if user_input is not None and user_input.get(CONF_DISTRICT) not in districts:
            errors[CONF_DISTRICT] = "not_in_list"
        elif user_input is not None:
            self._district = user_input[CONF_DISTRICT]
            return await self._to_reminders()
        return self.async_show_form(
            step_id="district",
            data_schema=_choice(CONF_DISTRICT, districts),
            errors=errors,
            description_placeholders={"street": self._street},
        )

    async def _to_reminders(self) -> ConfigFlowResult:
        await self.async_set_unique_id("|".join((self._town, self._street or "", self._district or "")))
        self._abort_if_unique_id_configured()
        return await self.async_step_reminders()

    async def async_step_reminders(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """When and where to remind."""
        if user_input is not None:
            data = {CONF_TOWN: self._town, CONF_STREET: self._street, CONF_DISTRICT: self._district}
            place = Place(self._town, self._street, self._district)
            return self.async_create_entry(title=place.name, data=data, options={**DEFAULT_OPTIONS, **user_input})
        return self.async_show_form(
            step_id="reminders", data_schema=self.add_suggested_values_to_schema(REMINDERS, DEFAULT_OPTIONS)
        )


class OptionsFlow(OptionsFlowWithReload):
    """Change the reminders."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """When and where to remind."""
        if user_input is not None:
            return self.async_create_entry(data={CONF_TARGETS: [], **user_input})
        current = {**DEFAULT_OPTIONS, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=self.add_suggested_values_to_schema(REMINDERS, current))
