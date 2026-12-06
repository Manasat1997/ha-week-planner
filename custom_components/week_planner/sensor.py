"""Number and selection week plans are exposed as sensors."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_DEVICE_CLASS, CONF_UNIT
from .entity import WeekPlannerEntity
from .planner import Planner, WeekPlannerConfigEntry
from .schedule_logic import TYPE_NUMBER, TYPE_SELECT


# The entities are never polled and only change on their own timer or after
# an action, so Home Assistant does not need to limit parallel updates.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WeekPlannerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the sensor of a number or selection plan."""
    planner = entry.runtime_data
    if planner.spec.schedule_type in (TYPE_NUMBER, TYPE_SELECT):
        async_add_entities([WeekPlannerSensor(planner)])


def _decimals(step: float | None) -> int:
    """Number of decimals needed to show values of the given step size."""
    if not step or float(step).is_integer():
        return 0
    return len(f"{step:g}".split(".")[1])


class WeekPlannerSensor(WeekPlannerEntity, SensorEntity):
    """Shows the planned value of the current time."""

    _attr_icon = "mdi:calendar-clock"

    def __init__(self, planner: Planner) -> None:
        super().__init__(planner)
        data = planner.entry.data
        spec = planner.spec

        if spec.schedule_type == TYPE_SELECT:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = list(spec.options)
        else:
            self._attr_native_unit_of_measurement = data.get(CONF_UNIT) or None
            if device_class := data.get(CONF_DEVICE_CLASS):
                self._attr_device_class = SensorDeviceClass(device_class)
            self._attr_suggested_display_precision = _decimals(spec.step)

    @property
    def native_value(self) -> Any:
        """Return the planned value, or None (unknown) when nothing is planned."""
        return self._value
