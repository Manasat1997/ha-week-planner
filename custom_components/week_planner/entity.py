"""Common base for the binary_sensor and sensor entities."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time, timedelta
import logging
from typing import Any

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import Event, EventStateChangedData, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_time_change,
)
import homeassistant.util.dt as dt_util

from .const import (
    ATTR_HOLIDAY_CALENDAR,
    ATTR_HOLIDAY_TODAY,
    ATTR_HOLIDAYS,
    ATTR_MAX,
    ATTR_MIN,
    ATTR_NEXT_EVENT,
    ATTR_NEXT_VALUE,
    ATTR_SCHEDULE,
    ATTR_SCHEDULE_TYPE,
    ATTR_STEP,
    DATA_ENTITIES,
    HOLIDAY_LOOKAHEAD_DAYS,
)
from .planner import Planner
from .schedule_logic import (
    TYPE_BOOL,
    TYPE_NUMBER,
    WeekSchedule,
    current_value,
    next_change,
)

_LOGGER = logging.getLogger(__name__)


def holiday_dates(events: list[dict[str, Any]]) -> set[date]:
    """Return the local dates covered by calendar events.

    All-day events come as dates with an exclusive end, other events as
    datetimes. Every date an event touches counts as a holiday.
    """
    dates: set[date] = set()
    for event in events:
        start = _as_local_datetime(event.get("start"))
        end = _as_local_datetime(event.get("end"))
        if start is None:
            continue
        if end is None or end <= start:
            end = start + timedelta(days=1)
        day = start.date()
        # The end is exclusive: an event ending at 00:00 does not touch that day.
        last = (end - timedelta(microseconds=1)).date()
        while day <= last:
            dates.add(day)
            day += timedelta(days=1)
    return dates


def _as_local_datetime(value: Any) -> datetime | None:
    """Parse a calendar event time (date or datetime) as local datetime."""
    if value is None:
        return None
    text = str(value)
    if len(text) == 10:
        parsed_date = dt_util.parse_date(text)
        if parsed_date is None:
            return None
        return datetime.combine(parsed_date, time(), tzinfo=dt_util.get_default_time_zone())
    parsed = dt_util.parse_datetime(text)
    return dt_util.as_local(parsed) if parsed else None


class WeekPlannerEntity(Entity):
    """An entity whose state follows a week plan.

    Subclasses only decide how the current value is shown as a state
    (``on``/``off`` or a sensor value).
    """

    _attr_should_poll = False

    # The name is the plan's title. There is no device, so the friendly name
    # stays exactly the title (has_entity_name only adds a device prefix).
    _attr_has_entity_name = True

    # The plan itself and the static value range are useful for the card but
    # would only bloat the recorder database.
    _unrecorded_attributes = frozenset(
        {
            ATTR_SCHEDULE,
            ATTR_SCHEDULE_TYPE,
            ATTR_MIN,
            ATTR_MAX,
            ATTR_STEP,
            ATTR_HOLIDAY_CALENDAR,
            ATTR_HOLIDAYS,
        }
    )

    def __init__(self, planner: Planner) -> None:
        self.planner = planner
        self._attr_unique_id = planner.entry.entry_id
        self._attr_name = planner.entry.title
        self._value: Any = None
        self._unsub_timer: Callable[[], None] | None = None
        # Upcoming holidays (local dates) from the holiday calendar, if any.
        self._holidays: set[date] = set()
        # True while the holiday calendar cannot be read, so that a failure
        # and the recovery are each logged only once.
        self._calendar_unreadable = False

    async def async_added_to_hass(self) -> None:
        """Register the entity for the actions and calculate the first state."""
        self.hass.data.setdefault(DATA_ENTITIES, {})[self.entity_id] = self
        calendar = self.planner.holiday_calendar
        if calendar:
            # Read the holidays again every night and whenever the calendar
            # changes (it also changes its state when a holiday starts).
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, [calendar], self._async_calendar_changed
                )
            )
            self.async_on_remove(
                async_track_time_change(
                    self.hass, self._async_new_day, hour=0, minute=0, second=5
                )
            )
            await self._async_update_holidays()
        self._refresh()

    async def async_will_remove_from_hass(self) -> None:
        """Stop the timer and unregister the entity."""
        self._cancel_timer()
        self.hass.data.get(DATA_ENTITIES, {}).pop(self.entity_id, None)

    async def _async_update_holidays(self) -> None:
        """Read the holidays of the next days from the holiday calendar.

        If the calendar is not available (yet), the weekdays apply. The
        calendar changes its state once it is loaded, which triggers another
        attempt.
        """
        calendar = self.planner.holiday_calendar
        today = dt_util.start_of_local_day()
        try:
            response = await self.hass.services.async_call(
                "calendar",
                "get_events",
                {
                    "start_date_time": today,
                    "end_date_time": today + timedelta(days=HOLIDAY_LOOKAHEAD_DAYS),
                },
                target={ATTR_ENTITY_ID: calendar},
                blocking=True,
                return_response=True,
            )
        except HomeAssistantError as err:
            self._holidays = set()
            self._log_calendar_unreadable(calendar, err)
            return
        events = (response or {}).get(calendar, {}).get("events", [])
        self._holidays = holiday_dates(events)
        if self._calendar_unreadable:
            self._calendar_unreadable = False
            _LOGGER.info(
                "Holiday calendar %s of '%s' is readable again, holidays apply again",
                calendar,
                self.planner.entry.title,
            )

    def _log_calendar_unreadable(self, calendar: str, err: HomeAssistantError) -> None:
        """Log once that the holiday calendar cannot be read.

        While Home Assistant is still starting, the calendar is usually just
        not loaded yet; that is only a debug message. The calendar changes its
        state once it is loaded, which triggers another attempt.
        """
        if not self.hass.is_running:
            _LOGGER.debug("Holiday calendar %s not loaded yet: %s", calendar, err)
            return
        if self._calendar_unreadable:
            return
        self._calendar_unreadable = True
        _LOGGER.warning(
            "Holiday calendar %s of '%s' cannot be read, the weekdays apply "
            "until it is back: %s",
            calendar,
            self.planner.entry.title,
            err,
        )

    async def _async_calendar_changed(self, _event: Event[EventStateChangedData]) -> None:
        await self._async_update_holidays()
        self._refresh()

    async def _async_new_day(self, _now: datetime) -> None:
        await self._async_update_holidays()
        self._refresh()

    async def async_apply_schedule(self, schedule: WeekSchedule) -> None:
        """Save a validated plan and update the state.

        Called by the ``set_schedule`` action after all targets were checked.
        """
        await self.planner.async_save(schedule)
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
        holidays = self._holidays
        self._value = current_value(planner.schedule, planner.spec, now, holidays)
        next_event, next_value = next_change(planner.schedule, planner.spec, now, holidays)

        attributes: dict[str, Any] = {
            ATTR_NEXT_EVENT: next_event,
            ATTR_SCHEDULE_TYPE: planner.spec.schedule_type,
            ATTR_SCHEDULE: planner.as_dict(),
        }
        if planner.spec.schedule_type != TYPE_BOOL:
            attributes[ATTR_NEXT_VALUE] = next_value
        if planner.holiday_calendar:
            # The card shows the holiday row only when a calendar is set.
            attributes[ATTR_HOLIDAY_CALENDAR] = planner.holiday_calendar
            attributes[ATTR_HOLIDAY_TODAY] = now.date() in holidays
            attributes[ATTR_HOLIDAYS] = sorted(day.isoformat() for day in holidays)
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
