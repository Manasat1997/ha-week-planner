"""Common base for the binary_sensor and sensor entities."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.event import async_track_point_in_utc_time
import homeassistant.util.dt as dt_util

from .const import (
    ATTR_MAX,
    ATTR_MIN,
    ATTR_NEXT_EVENT,
    ATTR_NEXT_VALUE,
    ATTR_SCHEDULE,
    ATTR_SCHEDULE_TYPE,
    ATTR_STEP,
    DATA_ENTITIES,
)
from .planner import Planner
from .schedule_logic import TYPE_BOOL, TYPE_NUMBER, current_value, next_change


class WeekPlannerEntity(Entity):
    """An entity whose state follows a week plan.

    Subclasses only decide how the current value is shown as a state
    (``on``/``off`` or a sensor value).
    """

    _attr_should_poll = False

    # The plan itself and the static value range are useful for the card but
    # would only bloat the recorder database.
    _unrecorded_attributes = frozenset(
        {ATTR_SCHEDULE, ATTR_SCHEDULE_TYPE, ATTR_MIN, ATTR_MAX, ATTR_STEP}
    )

    def __init__(self, planner: Planner) -> None:
        self.planner = planner
        self._attr_unique_id = planner.entry.entry_id
        self._attr_name = planner.entry.title
        self._value: Any = None
        self._unsub_timer: Callable[[], None] | None = None

    async def async_added_to_hass(self) -> None:
        """Register the entity for the actions and calculate the first state."""
        self.hass.data.setdefault(DATA_ENTITIES, {})[self.entity_id] = self
        self._refresh()

    async def async_will_remove_from_hass(self) -> None:
        """Stop the timer and unregister the entity."""
        self._cancel_timer()
        self.hass.data.get(DATA_ENTITIES, {}).pop(self.entity_id, None)

    async def async_set_schedule(self, raw: dict[str, Any]) -> None:
        """Change the plan (called by the ``set_schedule`` action)."""
        await self.planner.async_update(raw)
        self._refresh()

    def _cancel_timer(self) -> None:
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None

    @callback
    def _refresh(self, _now: datetime | None = None) -> None:
        """Recalculate the state and plan the next update.

        Called on start, after every change of the plan and by the timer at
        each value change.
        """
        self._cancel_timer()

        now = dt_util.now()
        planner = self.planner
        self._value = current_value(planner.schedule, planner.spec, now)
        next_event, next_value = next_change(planner.schedule, planner.spec, now)

        attributes: dict[str, Any] = {
            ATTR_NEXT_EVENT: next_event,
            ATTR_SCHEDULE_TYPE: planner.spec.schedule_type,
            ATTR_SCHEDULE: planner.as_dict(),
        }
        if planner.spec.schedule_type != TYPE_BOOL:
            attributes[ATTR_NEXT_VALUE] = next_value
        if planner.spec.schedule_type == TYPE_NUMBER:
            attributes[ATTR_MIN] = planner.spec.minimum
            attributes[ATTR_MAX] = planner.spec.maximum
            attributes[ATTR_STEP] = planner.spec.step
        self._attr_extra_state_attributes = attributes

        self.async_write_ha_state()

        if next_event is not None:
            self._unsub_timer = async_track_point_in_utc_time(
                self.hass, self._refresh, next_event
            )
