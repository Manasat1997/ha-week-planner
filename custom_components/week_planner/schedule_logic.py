"""Pure week schedule logic.

This module has no Home Assistant dependency on purpose, so the time
calculations (midnight, daylight saving time, merging of blocks) can be
tested in isolation.

Terms used throughout the integration:

* A *block* is one time range on one weekday with one value.
* The *default value* applies to every minute that is not covered by a block.
* Times are stored as minutes since midnight (0 ... 1440, where 1440 = 24:00).
* The optional *holiday* day replaces the weekday on every date that is a
  holiday. Which dates are holidays is passed in by the caller.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
import math
from typing import Any

WEEKDAYS: tuple[str, ...] = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)

# Extra "day" that applies on holidays instead of the weekday.
HOLIDAY = "holiday"
ALL_DAYS: tuple[str, ...] = (*WEEKDAYS, HOLIDAY)

MINUTES_PER_DAY = 24 * 60

TYPE_BOOL = "bool"
TYPE_NUMBER = "number"
TYPE_SELECT = "select"
SCHEDULE_TYPES: tuple[str, ...] = (TYPE_BOOL, TYPE_NUMBER, TYPE_SELECT)

KEY_FROM = "from"
KEY_TO = "to"
KEY_VALUE = "value"
KEY_DEFAULT_VALUE = "default_value"

# Tolerance for floating point comparisons of numeric values.
_FLOAT_TOLERANCE = 1e-6


class ScheduleError(ValueError):
    """A schedule could not be validated.

    ``translation_key`` matches an entry in the ``exceptions`` section of the
    translation files, ``placeholders`` fills the variables of that message.
    """

    def __init__(self, translation_key: str, **placeholders: Any) -> None:
        self.translation_key = translation_key
        self.placeholders = {key: str(value) for key, value in placeholders.items()}
        super().__init__(f"{translation_key} {self.placeholders}")


# --------------------------------------------------------------------------
# Value specification (what a block value may look like)
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ValueSpec:
    """Describes which values a schedule accepts."""

    schedule_type: str
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    options: tuple[str, ...] = ()

    @property
    def gap_value(self) -> Any:
        """Value outside of all blocks when no default value is set."""
        return False if self.schedule_type == TYPE_BOOL else None

    def validate(self, value: Any) -> Any:
        """Validate and normalise one block value or default value."""
        if self.schedule_type == TYPE_BOOL:
            return self._validate_bool(value)
        if self.schedule_type == TYPE_NUMBER:
            return self._validate_number(value)
        return self._validate_select(value)

    @staticmethod
    def _validate_bool(value: Any) -> bool:
        # A block without a value means "on", which keeps simple plans simple.
        # Accept the obvious spellings so automations may pass either form.
        if value is None or value is True or str(value).lower() in ("on", "true"):
            return True
        if value is False or str(value).lower() in ("off", "false"):
            return False
        raise ScheduleError("invalid_bool_value", value=value)

    def _validate_number(self, value: Any) -> float:
        if isinstance(value, bool):
            raise ScheduleError("invalid_number", value=value)
        try:
            number = float(value)
        except (TypeError, ValueError) as err:
            raise ScheduleError("invalid_number", value=value) from err
        if not math.isfinite(number):
            raise ScheduleError("invalid_number", value=value)

        minimum = self.minimum if self.minimum is not None else -math.inf
        maximum = self.maximum if self.maximum is not None else math.inf
        if number < minimum - _FLOAT_TOLERANCE or number > maximum + _FLOAT_TOLERANCE:
            raise ScheduleError(
                "number_out_of_range",
                value=value,
                min=format_number(self.minimum),
                max=format_number(self.maximum),
            )

        if self.step:
            base = self.minimum if self.minimum is not None else 0.0
            steps = (number - base) / self.step
            if abs(steps - round(steps)) > _FLOAT_TOLERANCE:
                raise ScheduleError(
                    "number_not_on_step", value=value, step=format_number(self.step)
                )
            # Snap to the exact grid to get rid of floating point noise.
            number = base + round(steps) * self.step

        return round(number, 6)

    def _validate_select(self, value: Any) -> str:
        text = str(value) if value is not None else ""
        if text not in self.options:
            raise ScheduleError(
                "invalid_option", value=value, options=", ".join(self.options)
            )
        return text


def format_number(value: float | None) -> str:
    """Format a number without a useless trailing ``.0``."""
    if value is None:
        return "-"
    if float(value).is_integer():
        return str(int(value))
    return f"{value:g}"


# --------------------------------------------------------------------------
# Time parsing
# --------------------------------------------------------------------------


def parse_time(value: Any, *, is_end: bool) -> int:
    """Convert ``HH:MM`` (or ``HH:MM:SS`` with zero seconds) to minutes.

    ``24:00`` is only allowed as the end of a block.
    """
    if isinstance(value, time):
        if value.second or value.microsecond:
            raise ScheduleError("invalid_time", value=value)
        return value.hour * 60 + value.minute

    text = str(value).strip()
    parts = text.split(":")
    if len(parts) not in (2, 3) or not all(part.isdigit() for part in parts):
        raise ScheduleError("invalid_time", value=value)

    hours, minutes = int(parts[0]), int(parts[1])
    seconds = int(parts[2]) if len(parts) == 3 else 0
    if seconds != 0 or minutes > 59:
        raise ScheduleError("invalid_time", value=value)

    total = hours * 60 + minutes
    if total > MINUTES_PER_DAY or (total == MINUTES_PER_DAY and not is_end):
        raise ScheduleError("invalid_time", value=value)
    return total


def format_time(minutes: int) -> str:
    """Convert minutes since midnight to ``HH:MM``."""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


# --------------------------------------------------------------------------
# Schedule model
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Block:
    """One time range on one weekday."""

    start: int
    end: int
    value: Any


@dataclass(frozen=True, slots=True)
class WeekSchedule:
    """A complete week plan."""

    days: Mapping[str, tuple[Block, ...]] = field(
        default_factory=lambda: {day: () for day in ALL_DAYS}
    )
    default_value: Any = None

    def value_at(self, day: str, minute: int, spec: ValueSpec) -> Any:
        """Return the value on a day ("monday" ... "holiday") at a minute."""
        for block in self.days.get(day, ()):
            if block.start <= minute < block.end:
                return block.value
        if self.default_value is None:
            return spec.gap_value
        return self.default_value

    def as_dict(self, spec: ValueSpec) -> dict[str, Any]:
        """Serialise to the same format the ``set_schedule`` action accepts."""
        result: dict[str, Any] = {KEY_DEFAULT_VALUE: self.default_value}
        for day in ALL_DAYS:
            result[day] = [
                _block_as_dict(block, spec) for block in self.days.get(day, ())
            ]
        return result


def _block_as_dict(block: Block, spec: ValueSpec) -> dict[str, Any]:
    return {
        KEY_FROM: format_time(block.start),
        KEY_TO: format_time(block.end),
        KEY_VALUE: block.value,
    }


def parse_day(raw_blocks: Iterable[Mapping[str, Any]], spec: ValueSpec) -> tuple[Block, ...]:
    """Validate the blocks of one day and return them sorted by start time."""
    blocks: list[Block] = []
    for raw in raw_blocks:
        if KEY_FROM not in raw or KEY_TO not in raw:
            raise ScheduleError("missing_time")
        start = parse_time(raw[KEY_FROM], is_end=False)
        end = parse_time(raw[KEY_TO], is_end=True)
        if start >= end:
            raise ScheduleError(
                "start_not_before_end", start=format_time(start), end=format_time(end)
            )
        if spec.schedule_type != TYPE_BOOL and raw.get(KEY_VALUE) is None:
            raise ScheduleError("missing_value", start=format_time(start))
        blocks.append(Block(start, end, spec.validate(raw.get(KEY_VALUE))))

    blocks.sort(key=lambda block: block.start)
    for previous, current in zip(blocks, blocks[1:]):
        if current.start < previous.end:
            raise ScheduleError(
                "blocks_overlap",
                first=f"{format_time(previous.start)}-{format_time(previous.end)}",
                second=f"{format_time(current.start)}-{format_time(current.end)}",
            )
    return tuple(blocks)


def parse_schedule(
    raw: Mapping[str, Any],
    spec: ValueSpec,
    base: WeekSchedule | None = None,
) -> WeekSchedule:
    """Build a new schedule from raw data.

    Days and the default value that are missing in ``raw`` are taken from
    ``base``, so a caller can change a single day without resending the rest.
    """
    base = base or WeekSchedule()
    days = dict(base.days)
    for day in ALL_DAYS:
        if day in raw:
            days[day] = parse_day(raw[day] or [], spec)

    default_value = base.default_value
    if KEY_DEFAULT_VALUE in raw:
        # None clears the default value again.
        raw_default = raw[KEY_DEFAULT_VALUE]
        default_value = None if raw_default is None else spec.validate(raw_default)

    return WeekSchedule(days=days, default_value=default_value)


def load_schedule(raw: Mapping[str, Any] | None, spec: ValueSpec) -> tuple[WeekSchedule, list[str]]:
    """Load a stored schedule leniently.

    Stored data can become invalid when the admin changes the value range
    later on. Invalid days are dropped instead of failing the whole entity.
    Returns the schedule and a list of problems for logging.
    """
    if not raw:
        return WeekSchedule(), []

    problems: list[str] = []
    days: dict[str, tuple[Block, ...]] = {}
    for day in ALL_DAYS:
        try:
            days[day] = parse_day(raw.get(day) or [], spec)
        except ScheduleError as err:
            problems.append(f"{day}: {err}")
            days[day] = ()

    default_value = None
    if raw.get(KEY_DEFAULT_VALUE) is not None:
        try:
            default_value = spec.validate(raw[KEY_DEFAULT_VALUE])
        except ScheduleError as err:
            problems.append(f"{KEY_DEFAULT_VALUE}: {err}")

    return WeekSchedule(days=days, default_value=default_value), problems


# --------------------------------------------------------------------------
# State calculation
# --------------------------------------------------------------------------


def _minute_of_day(moment: datetime) -> int:
    return moment.hour * 60 + moment.minute


def day_key(day: date, holidays: Collection[date] = ()) -> str:
    """Return which part of the plan applies on a date.

    On a holiday the holiday blocks replace those of the weekday.
    """
    if day in holidays:
        return HOLIDAY
    return WEEKDAYS[day.weekday()]


def current_value(
    schedule: WeekSchedule,
    spec: ValueSpec,
    now: datetime,
    holidays: Collection[date] = (),
) -> Any:
    """Return the value that applies at ``now`` (local, timezone aware)."""
    return schedule.value_at(day_key(now.date(), holidays), _minute_of_day(now), spec)


def next_change(
    schedule: WeekSchedule,
    spec: ValueSpec,
    now: datetime,
    holidays: Collection[date] = (),
) -> tuple[datetime | None, Any]:
    """Return the moment of the next *real* value change and the new value.

    Unlike the native schedule helper this skips boundaries where the value
    stays the same, for example a block ending at 24:00 that is followed by a
    block starting at 00:00 with the same value. Returns ``(None, None)`` if
    the value never changes.

    ``now`` must be a timezone aware local datetime. Candidate moments are
    built from the local wall clock, like the native helper does, so daylight
    saving time is handled by the time zone. ``holidays`` are the local dates
    on which the holiday blocks apply instead of the weekday.
    """
    value_now = current_value(schedule, spec, now, holidays)

    # Searching 8 days covers the same weekday of next week as well.
    for day_offset in range(8):
        day = now.date() + timedelta(days=day_offset)

        # Every block edge is a candidate, midnight is always one as well.
        candidates = {0}
        for block in schedule.days.get(day_key(day, holidays), ()):
            candidates.add(block.start)
            candidates.add(block.end)

        for minute in sorted(candidates):
            if minute == MINUTES_PER_DAY:
                # 24:00 is midnight of the following day.
                moment = datetime.combine(
                    day + timedelta(days=1), time(), tzinfo=now.tzinfo
                )
            else:
                moment = datetime.combine(
                    day, time(minute // 60, minute % 60), tzinfo=now.tzinfo
                )
            if moment <= now:
                continue
            value_then = current_value(schedule, spec, moment, holidays)
            if value_then != value_now:
                return moment, value_then

    return None, None
