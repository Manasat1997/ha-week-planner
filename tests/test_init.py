"""Integration tests: entities, actions, permissions and persistence."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from homeassistant.auth.models import User
from homeassistant.core import Context, HomeAssistant
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)
import homeassistant.util.dt as dt_util

from custom_components.week_planner.const import DOMAIN

BOOL_ENTITY = "binary_sensor.heating_living_room"
NUMBER_ENTITY = "sensor.target_temperature"
SELECT_ENTITY = "sensor.blinds"


@pytest.fixture(autouse=True)
def skip_card_registration():
    """The card needs the real frontend, which is not part of these tests."""
    with patch("custom_components.week_planner._async_register_card"):
        yield


@pytest.fixture
async def berlin(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Monday 2026-11-30, 07:00 in Berlin."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-11-30T06:00:00+00:00")


async def add_entry(hass: HomeAssistant, title: str, data: dict[str, Any]) -> MockConfigEntry:
    """Create and load one plan."""
    entry = MockConfigEntry(domain=DOMAIN, title=title, data=data)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def set_schedule(
    hass: HomeAssistant, entity_id: str | list[str], data: dict[str, Any], user: User | None = None
) -> None:
    """Call the set_schedule action, optionally as a given user."""
    await hass.services.async_call(
        DOMAIN,
        "set_schedule",
        {"entity_id": entity_id, **data},
        blocking=True,
        context=Context(user_id=user.id) if user else None,
    )


def local(hour: int, minute: int = 0, day: int = 30) -> datetime:
    """A Berlin datetime in the test week (November 2026)."""
    return datetime(2026, 11, day, hour, minute, tzinfo=dt_util.get_default_time_zone())


async def test_bool_plan(hass: HomeAssistant, berlin: None, freezer: FrozenDateTimeFactory) -> None:
    """An on/off plan behaves like the native schedule helper."""
    await add_entry(hass, "Heating living room", {"schedule_type": "bool"})

    # A new plan is empty and therefore off, without a next event.
    state = hass.states.get(BOOL_ENTITY)
    assert state.state == "off"
    assert state.attributes["next_event"] is None

    await set_schedule(hass, BOOL_ENTITY, {"monday": [{"from": "06:00", "to": "08:30"}]})
    state = hass.states.get(BOOL_ENTITY)
    assert state.state == "on"
    assert state.attributes["next_event"] == local(8, 30)
    assert state.attributes["schedule"]["monday"] == [
        {"from": "06:00", "to": "08:30", "value": True}
    ]

    # The entity switches by itself when the next event is reached.
    freezer.move_to(local(8, 30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    state = hass.states.get(BOOL_ENTITY)
    assert state.state == "off"
    assert state.attributes["next_event"] == local(6, 0, day=7).replace(month=12)


async def test_non_admin_user_may_edit(
    hass: HomeAssistant, berlin: None, hass_admin_user: User
) -> None:
    """A regular user (no admin) can change the plan: the core requirement."""
    await add_entry(hass, "Heating living room", {"schedule_type": "bool"})
    regular_user = await hass.auth.async_create_user("Parent", group_ids=["system-users"])
    assert not regular_user.is_admin

    await set_schedule(
        hass, BOOL_ENTITY, {"monday": [{"from": "06:00", "to": "08:00"}]}, regular_user
    )
    assert hass.states.get(BOOL_ENTITY).state == "on"


async def test_read_only_user_may_not_edit(
    hass: HomeAssistant, berlin: None, hass_read_only_user: User
) -> None:
    """A user without the control permission is rejected."""
    await add_entry(hass, "Heating living room", {"schedule_type": "bool"})
    with pytest.raises(Unauthorized):
        await set_schedule(
            hass, BOOL_ENTITY, {"monday": [{"from": "06:00", "to": "08:00"}]}, hass_read_only_user
        )
    assert hass.states.get(BOOL_ENTITY).state == "off"


async def test_number_plan(hass: HomeAssistant, berlin: None) -> None:
    """A number plan has a value per block and a default value."""
    await add_entry(
        hass,
        "Target temperature",
        {
            "schedule_type": "number",
            "min": 5.0,
            "max": 30.0,
            "step": 0.5,
            "unit_of_measurement": "°C",
            "device_class": "temperature",
        },
    )

    # Nothing planned yet: unknown, not some made-up initial value.
    assert hass.states.get(NUMBER_ENTITY).state == "unknown"

    await set_schedule(
        hass,
        NUMBER_ENTITY,
        {
            "default_value": 18,
            "monday": [{"from": "06:00", "to": "08:00", "value": 21.5}],
        },
    )
    state = hass.states.get(NUMBER_ENTITY)
    assert float(state.state) == 21.5
    assert state.attributes["unit_of_measurement"] == "°C"
    assert state.attributes["next_event"] == local(8, 0)
    assert state.attributes["next_value"] == 18
    assert state.attributes["min"] == 5.0

    # Invalid values are rejected with a readable error, the plan stays.
    with pytest.raises(ServiceValidationError) as err:
        await set_schedule(
            hass, NUMBER_ENTITY, {"monday": [{"from": "06:00", "to": "08:00", "value": 35}]}
        )
    assert err.value.translation_key == "number_out_of_range"
    assert float(hass.states.get(NUMBER_ENTITY).state) == 21.5


async def test_select_plan(hass: HomeAssistant, berlin: None) -> None:
    """A selection plan only accepts its options."""
    await add_entry(
        hass, "Blinds", {"schedule_type": "select", "options": ["open", "shade", "closed"]}
    )
    await set_schedule(
        hass,
        SELECT_ENTITY,
        {"default_value": "closed", "monday": [{"from": "06:30", "to": "21:00", "value": "open"}]},
    )
    state = hass.states.get(SELECT_ENTITY)
    assert state.state == "open"
    assert state.attributes["options"] == ["open", "shade", "closed"]

    with pytest.raises(ServiceValidationError):
        await set_schedule(
            hass, SELECT_ENTITY, {"monday": [{"from": "06:30", "to": "21:00", "value": "party"}]}
        )


async def test_plan_survives_restart(
    hass: HomeAssistant, berlin: None, hass_storage: dict[str, Any]
) -> None:
    """The plan is saved and loaded again after a reload."""
    entry = await add_entry(hass, "Heating living room", {"schedule_type": "bool"})
    await set_schedule(hass, BOOL_ENTITY, {"monday": [{"from": "06:00", "to": "08:00"}]})

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(BOOL_ENTITY).state == "on"

    # Deleting the plan also deletes its file.
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert f"{DOMAIN}.{entry.entry_id}" not in hass_storage


async def test_get_schedule(hass: HomeAssistant, berlin: None) -> None:
    """get_schedule returns the plan in the set_schedule format."""
    await add_entry(hass, "Heating living room", {"schedule_type": "bool"})
    await set_schedule(hass, BOOL_ENTITY, {"friday": [{"from": "17:00", "to": "24:00"}]})

    response = await hass.services.async_call(
        DOMAIN,
        "get_schedule",
        {"entity_id": BOOL_ENTITY},
        blocking=True,
        return_response=True,
    )
    assert response[BOOL_ENTITY]["friday"] == [{"from": "17:00", "to": "24:00", "value": True}]
    assert response[BOOL_ENTITY]["default_value"] is None
    assert response[BOOL_ENTITY]["monday"] == []


async def test_entity_name(hass: HomeAssistant, berlin: None) -> None:
    """The plan's title stays the friendly name (has_entity_name, no device)."""
    await add_entry(hass, "Heating living room", {"schedule_type": "bool"})
    assert hass.states.get(BOOL_ENTITY).attributes["friendly_name"] == "Heating living room"


async def test_set_schedule_changes_all_targets_or_none(
    hass: HomeAssistant, berlin: None
) -> None:
    """An invalid plan for one target leaves every target unchanged."""
    await add_entry(hass, "Heating living room", {"schedule_type": "bool"})
    await add_entry(
        hass,
        "Target temperature",
        {"schedule_type": "number", "min": 5.0, "max": 30.0, "step": 0.5},
    )

    # Without a value the block is valid for the on/off plan, but the number
    # plan needs one. So nothing may be saved at all.
    with pytest.raises(ServiceValidationError) as err:
        await set_schedule(
            hass,
            [BOOL_ENTITY, NUMBER_ENTITY],
            {"monday": [{"from": "06:00", "to": "08:00"}]},
        )
    assert err.value.translation_key == "missing_value"
    assert hass.states.get(BOOL_ENTITY).state == "off"
    assert hass.states.get(BOOL_ENTITY).attributes["schedule"]["monday"] == []


async def test_save_error_raises(hass: HomeAssistant, berlin: None) -> None:
    """A failed save is reported as a translated error, the old plan stays."""
    await add_entry(hass, "Heating living room", {"schedule_type": "bool"})
    with (
        patch(
            "homeassistant.helpers.storage.Store.async_save",
            side_effect=OSError("disk full"),
        ),
        pytest.raises(HomeAssistantError) as err,
    ):
        await set_schedule(hass, BOOL_ENTITY, {"monday": [{"from": "06:00", "to": "08:00"}]})
    assert err.value.translation_key == "save_failed"
    assert hass.states.get(BOOL_ENTITY).state == "off"


async def test_unload_and_reload(hass: HomeAssistant, berlin: None) -> None:
    """A plan can be unloaded and loaded again without a restart."""
    entry = await add_entry(hass, "Heating living room", {"schedule_type": "bool"})

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get(BOOL_ENTITY).state == "unavailable"

    # Unloaded plans are no longer a target of the actions.
    with pytest.raises(ServiceValidationError):
        await set_schedule(hass, BOOL_ENTITY, {"monday": []})

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(BOOL_ENTITY).state == "off"
