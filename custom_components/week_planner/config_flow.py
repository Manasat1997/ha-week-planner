"""Config flow: an admin creates a plan once, users edit it later in the card.

Only the name, the type and the value range are asked. A new plan is always
empty (no blocks, no default value), there is no initial value.
"""

from __future__ import annotations

from typing import Any

import probatio as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_DEVICE_CLASS,
    CONF_HOLIDAY_CALENDAR,
    CONF_MAX,
    CONF_MIN,
    CONF_OPTIONS,
    CONF_SCHEDULE_TYPE,
    CONF_STEP,
    CONF_UNIT,
    DOMAIN,
    NUMBER_DEVICE_CLASSES,
)
from .schedule_logic import SCHEDULE_TYPES, TYPE_NUMBER, TYPE_SELECT

# Upper limits that keep the card usable.
MAX_NUMBER_STEPS = 10_000
MAX_OPTIONS = 20
MAX_OPTION_LENGTH = 50

_NUMBER_BOX = NumberSelector(
    NumberSelectorConfig(mode=NumberSelectorMode.BOX, step="any")
)

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): TextSelector(),
        vol.Required(CONF_SCHEDULE_TYPE): SelectSelector(
            SelectSelectorConfig(
                options=list(SCHEDULE_TYPES),
                mode=SelectSelectorMode.LIST,
                translation_key=CONF_SCHEDULE_TYPE,
            )
        ),
    }
)

NUMBER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_MIN): _NUMBER_BOX,
        vol.Required(CONF_MAX): _NUMBER_BOX,
        vol.Required(CONF_STEP): _NUMBER_BOX,
        vol.Optional(CONF_UNIT): TextSelector(),
        vol.Optional(CONF_DEVICE_CLASS): SelectSelector(
            SelectSelectorConfig(
                options=list(NUMBER_DEVICE_CLASSES),
                mode=SelectSelectorMode.DROPDOWN,
                translation_key=CONF_DEVICE_CLASS,
            )
        ),
    }
)

SELECT_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_OPTIONS): SelectSelector(
            SelectSelectorConfig(options=[], multiple=True, custom_value=True)
        ),
    }
)


def validate_number_settings(user_input: dict[str, Any]) -> dict[str, str]:
    """Check the value range of a number plan, return form errors."""
    minimum = user_input[CONF_MIN]
    maximum = user_input[CONF_MAX]
    step = user_input[CONF_STEP]
    if minimum >= maximum:
        return {CONF_MAX: "max_not_above_min"}
    if step <= 0:
        return {CONF_STEP: "step_not_positive"}
    if (maximum - minimum) / step > MAX_NUMBER_STEPS:
        return {CONF_STEP: "too_many_steps"}
    return {}


def clean_options(raw_options: list[str]) -> list[str]:
    """Strip blanks and duplicates while keeping the order of the options."""
    options: list[str] = []
    for option in raw_options:
        text = str(option).strip()
        if text and text not in options:
            options.append(text)
    return options


def validate_options(options: list[str]) -> dict[str, str]:
    """Check the options of a selection plan, return form errors."""
    if len(options) < 2:
        return {CONF_OPTIONS: "too_few_options"}
    if len(options) > MAX_OPTIONS:
        return {CONF_OPTIONS: "too_many_options"}
    if any(len(option) > MAX_OPTION_LENGTH for option in options):
        return {CONF_OPTIONS: "option_too_long"}
    return {}


class WeekPlannerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create a new week plan."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> WeekPlannerOptionsFlow:
        """Settings that an admin may change later (holiday calendar)."""
        return WeekPlannerOptionsFlow()

    def __init__(self) -> None:
        self._name = ""
        self._schedule_type = ""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the name and the type of the plan."""
        if user_input is not None:
            self._name = user_input[CONF_NAME].strip()
            self._schedule_type = user_input[CONF_SCHEDULE_TYPE]
            if self._schedule_type == TYPE_NUMBER:
                return await self.async_step_number()
            if self._schedule_type == TYPE_SELECT:
                return await self.async_step_select()
            return self._create_entry({})

        return self.async_show_form(step_id="user", data_schema=USER_SCHEMA)

    async def async_step_number(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the value range of a number plan."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = validate_number_settings(user_input)
            if not errors:
                return self._create_entry(
                    {
                        CONF_MIN: float(user_input[CONF_MIN]),
                        CONF_MAX: float(user_input[CONF_MAX]),
                        CONF_STEP: float(user_input[CONF_STEP]),
                        CONF_UNIT: (user_input.get(CONF_UNIT) or "").strip(),
                        CONF_DEVICE_CLASS: user_input.get(CONF_DEVICE_CLASS),
                    }
                )

        return self.async_show_form(
            step_id="number",
            data_schema=self.add_suggested_values_to_schema(NUMBER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_select(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the options of a selection plan."""
        errors: dict[str, str] = {}
        if user_input is not None:
            options = clean_options(user_input[CONF_OPTIONS])
            errors = validate_options(options)
            if not errors:
                return self._create_entry({CONF_OPTIONS: options})

        return self.async_show_form(
            step_id="select",
            data_schema=self.add_suggested_values_to_schema(SELECT_SCHEMA, user_input),
            errors=errors,
        )

    def _create_entry(self, settings: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(
            title=self._name,
            data={CONF_SCHEDULE_TYPE: self._schedule_type, **settings},
        )


class WeekPlannerOptionsFlow(OptionsFlowWithReload):
    """Change the optional settings of a plan; the plan reloads afterwards."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose the calendar whose events mark holidays (or none)."""
        if user_input is not None:
            # An emptied field removes the holiday row again.
            calendar = user_input.get(CONF_HOLIDAY_CALENDAR)
            return self.async_create_entry(
                data={CONF_HOLIDAY_CALENDAR: calendar} if calendar else {}
            )

        schema = vol.Schema(
            {
                vol.Optional(CONF_HOLIDAY_CALENDAR): EntitySelector(
                    EntitySelectorConfig(domain="calendar")
                ),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                schema, self.config_entry.options
            ),
        )
