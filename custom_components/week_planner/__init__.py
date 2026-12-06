"""Week Planner: week schedules that regular (non-admin) users can edit.

Each config entry is one plan. Depending on its type the plan is exposed as a
``binary_sensor`` (on/off) or a ``sensor`` (number or selection). The plan is
changed with the ``week_planner.set_schedule`` action, which only requires
the "control" permission on the entity, so non-admin users may call it from
the dashboard. The Lovelace card is shipped with the integration.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import probatio as vol

from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError, Unauthorized, UnknownUser
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_extract_entity_ids
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import (
    CARD_FILENAME,
    DATA_ENTITIES,
    DOMAIN,
    FRONTEND_URL_BASE,
    SERVICE_GET_SCHEDULE,
    SERVICE_SET_SCHEDULE,
    STORAGE_VERSION,
)
from .entity import WeekPlannerEntity
from .planner import Planner, WeekPlannerConfigEntry, storage_key
from .schedule_logic import (
    KEY_DEFAULT_VALUE,
    KEY_FROM,
    KEY_TO,
    KEY_VALUE,
    ALL_DAYS,
    ScheduleError,
    WeekSchedule,
)

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]

# Plans are only created in the UI.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# The detailed checks (time format, overlaps, value range) happen in
# schedule_logic so that errors can be reported in the user's language.
# The schema only makes sure the overall shape is right.
_VALUE = vol.Any(None, bool, int, float, str)
_BLOCK_SCHEMA = vol.Schema(
    {
        vol.Required(KEY_FROM): cv.string,
        vol.Required(KEY_TO): cv.string,
        vol.Optional(KEY_VALUE): _VALUE,
    }
)
SET_SCHEDULE_SCHEMA = cv.make_entity_service_schema(
    {
        vol.Optional(KEY_DEFAULT_VALUE): _VALUE,
        **{vol.Optional(day): vol.Any(None, [_BLOCK_SCHEMA]) for day in ALL_DAYS},
    }
)
GET_SCHEDULE_SCHEMA = cv.make_entity_service_schema({})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions and the Lovelace card once."""
    hass.data.setdefault(DATA_ENTITIES, {})
    await _async_register_card(hass)

    async def handle_set_schedule(call: ServiceCall) -> None:
        raw = {
            key: value
            for key, value in call.data.items()
            if key in ALL_DAYS or key == KEY_DEFAULT_VALUE
        }
        entities = await _async_get_target_entities(hass, call)

        # First check the new plan for every target, then save. So an error
        # in one plan never leaves the other targets half changed.
        validated: list[tuple[WeekPlannerEntity, WeekSchedule]] = []
        for entity in entities:
            try:
                validated.append((entity, entity.planner.validate(raw)))
            except ScheduleError as err:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key=err.translation_key,
                    translation_placeholders=err.placeholders,
                ) from err

        # Saving can still fail (disk full, no write access). That raises a
        # translated HomeAssistantError from Planner.async_save.
        for entity, schedule in validated:
            await entity.async_apply_schedule(schedule)

    async def handle_get_schedule(call: ServiceCall) -> ServiceResponse:
        return {
            entity.entity_id: entity.planner.as_dict()
            for entity in await _async_get_target_entities(hass, call)
        }

    hass.services.async_register(
        DOMAIN, SERVICE_SET_SCHEDULE, handle_set_schedule, SET_SCHEDULE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_SCHEDULE,
        handle_get_schedule,
        GET_SCHEDULE_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    return True


async def _async_register_card(hass: HomeAssistant) -> None:
    """Serve the card file and load it in every browser automatically."""
    integration = await async_get_integration(hass, DOMAIN)
    frontend_dir = Path(__file__).parent / "frontend"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(f"{FRONTEND_URL_BASE}/frontend", str(frontend_dir), True)]
    )
    # The version in the URL makes browsers fetch the new card after an update.
    add_extra_js_url(
        hass, f"{FRONTEND_URL_BASE}/frontend/{CARD_FILENAME}?v={integration.version}"
    )


async def _async_get_target_entities(
    hass: HomeAssistant, call: ServiceCall
) -> list[WeekPlannerEntity]:
    """Resolve the targets of an action and check the user's permissions.

    Only the "control" permission on each target entity is required, which
    regular users have by default. This is what makes the plans editable
    without admin rights.
    """
    registry = hass.data.get(DATA_ENTITIES, {})
    entity_ids = sorted(
        entity_id
        for entity_id in await async_extract_entity_ids(call)
        if entity_id in registry
    )
    if not entity_ids:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_target"
        )

    if call.context.user_id:
        user = await hass.auth.async_get_user(call.context.user_id)
        if user is None:
            raise UnknownUser(context=call.context)
        for entity_id in entity_ids:
            if not user.permissions.check_entity(entity_id, POLICY_CONTROL):
                raise Unauthorized(
                    context=call.context,
                    entity_id=entity_id,
                    permission=POLICY_CONTROL,
                )

    return [registry[entity_id] for entity_id in entity_ids]


async def async_setup_entry(hass: HomeAssistant, entry: WeekPlannerConfigEntry) -> bool:
    """Load one plan and create its entity."""
    planner = Planner(hass, entry)
    await planner.async_load()
    entry.runtime_data = planner
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WeekPlannerConfigEntry) -> bool:
    """Unload one plan."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: WeekPlannerConfigEntry) -> None:
    """Delete the saved plan when the plan itself is deleted."""
    store: Store[dict[str, Any]] = Store(
        hass, STORAGE_VERSION, storage_key(entry.entry_id)
    )
    await store.async_remove()
