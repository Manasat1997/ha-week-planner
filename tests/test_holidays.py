"""Holiday calendar: reading holidays and switching to the holiday row."""

from __future__ import annotations

from datetime import date
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError

from custom_components.week_planner.const import DOMAIN
from custom_components.week_planner.entity import holiday_dates

CALENDAR = "calendar.holidays"
ENTITY = "binary_sensor.heating"


@pytest.fixture(autouse=True)
def skip_card_registration():
    with patch("custom_components.week_planner._async_register_card"):
        yield


def test_holiday_dates_from_events() -> None:
    events = [
        # All-day events have an exclusive end date.
        {"start": "2026-12-25", "end": "2026-12-27", "summary": "Christmas"},
        # A timed event touches every day it covers, but not the day it ends at 00:00.
        {"start": "2026-12-31T20:00:00+01:00", "end": "2027-01-01T00:00:00+01:00"},
    ]
    assert holiday_dates(events) == {
        date(2026, 12, 25),
        date(2026, 12, 26),
        date(2026, 12, 31),
    }


async def test_holiday_row_applies(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """On a calendar day the holiday blocks replace the weekday."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    # Monday 2026-11-30, 07:00 in Berlin.
    freezer.move_to("2026-11-30T06:00:00+00:00")

    events: list[dict[str, Any]] = [{"start": "2026-11-30", "end": "2026-12-01", "summary": "Test"}]

    async def get_events(call: ServiceCall) -> dict[str, Any]:
        return {CALENDAR: {"events": events}}

    hass.services.async_register(
        "calendar", "get_events", get_events, supports_response=SupportsResponse.ONLY
    )
    hass.states.async_set(CALENDAR, "on")

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Heating",
        data={"schedule_type": "bool"},
        options={"holiday_calendar": CALENDAR},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        DOMAIN,
        "set_schedule",
        {
            "entity_id": ENTITY,
            "monday": [{"from": "06:00", "to": "08:00"}],
            "holiday": [{"from": "09:00", "to": "12:00"}],
        },
        blocking=True,
    )
    state = hass.states.get(ENTITY)
    # Monday would be on at 07:00, but today is a holiday.
    assert state.state == "off"
    assert state.attributes["holiday_today"] is True
    assert state.attributes["holiday_calendar"] == CALENDAR
    assert state.attributes["next_event"].hour == 9

    # The holiday disappears from the calendar: Monday applies again.
    events.clear()
    hass.states.async_set(CALENDAR, "off")
    await hass.async_block_till_done()
    state = hass.states.get(ENTITY)
    assert state.state == "on"
    assert state.attributes["holiday_today"] is False


async def test_unreadable_calendar_falls_back_to_weekdays(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """A missing calendar must not break the plan."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-11-30T06:00:00+00:00")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Heating",
        data={"schedule_type": "bool"},
        options={"holiday_calendar": "calendar.missing"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get(ENTITY)
    assert state.state == "off"
    assert state.attributes["holiday_today"] is False


async def test_options_flow_sets_and_clears_calendar(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, title="Heating", data={"schedule_type": "bool"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"holiday_calendar": CALENDAR}
    )
    assert entry.options == {"holiday_calendar": CALENDAR}

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert entry.options == {}


async def test_calendar_outage_is_logged_once(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """A calendar outage is logged once, and once more when it is back."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-11-30T06:00:00+00:00")
    readable = True

    async def get_events(call: ServiceCall) -> dict[str, Any]:
        if not readable:
            raise HomeAssistantError("calendar is unavailable")
        return {CALENDAR: {"events": []}}

    hass.services.async_register(
        "calendar", "get_events", get_events, supports_response=SupportsResponse.ONLY
    )
    hass.states.async_set(CALENDAR, "off")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Heating",
        data={"schedule_type": "bool"},
        options={"holiday_calendar": CALENDAR},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Every state change of the calendar triggers another read. While it
    # fails, only the first failure is logged.
    readable = False
    for state in ("unavailable", "off", "unavailable"):
        hass.states.async_set(CALENDAR, state)
        await hass.async_block_till_done()
    assert caplog.text.count("cannot be read") == 1
    assert hass.states.get(ENTITY).state == "off"

    readable = True
    for state in ("off", "on"):
        hass.states.async_set(CALENDAR, state)
        await hass.async_block_till_done()
    assert caplog.text.count("is readable again") == 1
