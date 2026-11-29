"""Tests for creating plans in the UI."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.week_planner.const import DOMAIN


@pytest.fixture(autouse=True)
def skip_setup():
    """Only the flow is tested here, not the setup of the entry."""
    with (
        patch("custom_components.week_planner.async_setup", return_value=True),
        patch("custom_components.week_planner.async_setup_entry", return_value=True),
    ):
        yield


async def start(hass: HomeAssistant, name: str, schedule_type: str):
    """Fill in the first step."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": name, "schedule_type": schedule_type}
    )


async def test_bool_plan(hass: HomeAssistant) -> None:
    result = await start(hass, "Circulation pump", "bool")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Circulation pump"
    assert result["data"] == {"schedule_type": "bool"}


async def test_number_plan(hass: HomeAssistant) -> None:
    result = await start(hass, "Target temperature", "number")
    assert result["step_id"] == "number"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"min": 25, "max": 5, "step": 0.5}
    )
    assert result["errors"] == {"max": "max_not_above_min"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"min": 5, "max": 25, "step": 0.5, "unit_of_measurement": "°C", "device_class": "temperature"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["max"] == 25.0
    assert result["data"]["unit_of_measurement"] == "°C"


async def test_select_plan(hass: HomeAssistant) -> None:
    result = await start(hass, "Blinds", "select")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"options": ["open", " open "]}
    )
    assert result["errors"] == {"options": "too_few_options"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"options": ["open", "shade", "closed"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["options"] == ["open", "shade", "closed"]
