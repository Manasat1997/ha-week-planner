"""Runtime data of one Week Planner: its value specification and saved plan."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    CONF_HOLIDAY_CALENDAR,
    CONF_MAX,
    CONF_MIN,
    CONF_OPTIONS,
    CONF_SCHEDULE_TYPE,
    CONF_STEP,
    DOMAIN,
    STORAGE_VERSION,
)
from .schedule_logic import (
    TYPE_NUMBER,
    TYPE_SELECT,
    ValueSpec,
    WeekSchedule,
    load_schedule,
    parse_schedule,
)

_LOGGER = logging.getLogger(__name__)

type WeekPlannerConfigEntry = ConfigEntry[Planner]


def storage_key(entry_id: str) -> str:
    """Return the file name below ``.storage`` for one planner."""
    return f"{DOMAIN}.{entry_id}"


def value_spec_from_entry(entry: ConfigEntry) -> ValueSpec:
    """Build the value specification from the config entry."""
    data = entry.data
    schedule_type = data[CONF_SCHEDULE_TYPE]
    if schedule_type == TYPE_NUMBER:
        return ValueSpec(
            schedule_type,
            minimum=data[CONF_MIN],
            maximum=data[CONF_MAX],
            step=data[CONF_STEP],
        )
    if schedule_type == TYPE_SELECT:
        return ValueSpec(schedule_type, options=tuple(data[CONF_OPTIONS]))
    return ValueSpec(schedule_type)


class Planner:
    """Holds and persists the week plan of one config entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.spec = value_spec_from_entry(entry)
        self.schedule = WeekSchedule()
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, storage_key(entry.entry_id)
        )

    async def async_load(self) -> None:
        """Load the saved plan. A missing file simply means an empty plan."""
        stored = await self._store.async_load()
        self.schedule, problems = load_schedule(stored, self.spec)
        for problem in problems:
            _LOGGER.warning(
                "Dropped invalid part of the stored plan of '%s': %s",
                self.entry.title,
                problem,
            )

    async def async_update(self, raw: dict[str, Any]) -> None:
        """Validate, apply and save a (partial) plan.

        Raises ``ScheduleError`` if the data is invalid; the old plan stays.
        """
        new_schedule = parse_schedule(raw, self.spec, self.schedule)
        await self._store.async_save(new_schedule.as_dict(self.spec))
        self.schedule = new_schedule

    @property
    def holiday_calendar(self) -> str | None:
        """Calendar whose events mark holidays, set by an admin (optional)."""
        return self.entry.options.get(CONF_HOLIDAY_CALENDAR) or None

    def as_dict(self) -> dict[str, Any]:
        """Return the plan in the format of the ``set_schedule`` action."""
        return self.schedule.as_dict(self.spec)
