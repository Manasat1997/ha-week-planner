"""On/off week plans are exposed as binary sensors."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import WeekPlannerEntity
from .planner import WeekPlannerConfigEntry
from .schedule_logic import TYPE_BOOL


# The entities are never polled and only change on their own timer or after
# an action, so Home Assistant does not need to limit parallel updates.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WeekPlannerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the binary sensor of an on/off plan."""
    planner = entry.runtime_data
    if planner.spec.schedule_type == TYPE_BOOL:
        async_add_entities([WeekPlannerBinarySensor(planner)])


class WeekPlannerBinarySensor(WeekPlannerEntity, BinarySensorEntity):
    """On inside a block, off outside (like the native schedule helper)."""

    _attr_icon = "mdi:calendar-clock"

    @property
    def is_on(self) -> bool:
        """Return True while a block is active."""
        return bool(self._value)
