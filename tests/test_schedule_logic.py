"""Tests for the pure schedule logic (no Home Assistant needed)."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from custom_components.week_planner.schedule_logic import (
    TYPE_BOOL,
    TYPE_NUMBER,
    TYPE_SELECT,
    ScheduleError,
    ValueSpec,
    current_value,
    load_schedule,
    next_change,
    parse_schedule,
    parse_time,
)

BERLIN = ZoneInfo("Europe/Berlin")
BOOL_SPEC = ValueSpec(TYPE_BOOL)
NUMBER_SPEC = ValueSpec(TYPE_NUMBER, minimum=5, maximum=30, step=0.5)
SELECT_SPEC = ValueSpec(TYPE_SELECT, options=("open", "shade", "closed"))


def local(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    """Create a local Berlin datetime."""
    return datetime(year, month, day, hour, minute, tzinfo=BERLIN)


# 2026-11-30 is a Monday.
MONDAY = (2026, 11, 30)


class TestParseTime:
    def test_valid_formats(self) -> None:
        assert parse_time("06:30", is_end=False) == 390
        assert parse_time("6:30", is_end=False) == 390
        assert parse_time("06:30:00", is_end=False) == 390
        assert parse_time("24:00", is_end=True) == 1440

    @pytest.mark.parametrize("value", ["24:00", "25:00", "06:60", "06:30:15", "abc", ""])
    def test_invalid_start(self, value: str) -> None:
        with pytest.raises(ScheduleError):
            parse_time(value, is_end=False)


class TestValidation:
    def test_overlap_is_rejected(self) -> None:
        raw = {"monday": [{"from": "06:00", "to": "09:00"}, {"from": "08:00", "to": "10:00"}]}
        with pytest.raises(ScheduleError) as err:
            parse_schedule(raw, BOOL_SPEC)
        assert err.value.translation_key == "blocks_overlap"

    def test_start_must_be_before_end(self) -> None:
        with pytest.raises(ScheduleError) as err:
            parse_schedule({"monday": [{"from": "09:00", "to": "09:00"}]}, BOOL_SPEC)
        assert err.value.translation_key == "start_not_before_end"

    def test_number_range_and_step(self) -> None:
        with pytest.raises(ScheduleError) as err:
            NUMBER_SPEC.validate(31)
        assert err.value.translation_key == "number_out_of_range"
        with pytest.raises(ScheduleError) as err:
            NUMBER_SPEC.validate(20.3)
        assert err.value.translation_key == "number_not_on_step"
        assert NUMBER_SPEC.validate("21.5") == 21.5

    def test_select_option(self) -> None:
        assert SELECT_SPEC.validate("shade") == "shade"
        with pytest.raises(ScheduleError):
            SELECT_SPEC.validate("party")

    def test_number_block_needs_value(self) -> None:
        with pytest.raises(ScheduleError) as err:
            parse_schedule({"monday": [{"from": "06:00", "to": "08:00"}]}, NUMBER_SPEC)
        assert err.value.translation_key == "missing_value"

    def test_bool_default_on_with_off_block(self) -> None:
        """An on/off plan can be 'on' by default and switch off in a block."""
        raw = {"default_value": "on", "monday": [{"from": "22:00", "to": "24:00", "value": "off"}]}
        schedule = parse_schedule(raw, BOOL_SPEC)
        assert current_value(schedule, BOOL_SPEC, local(*MONDAY, 12)) is True
        assert current_value(schedule, BOOL_SPEC, local(*MONDAY, 23)) is False
        assert next_change(schedule, BOOL_SPEC, local(*MONDAY, 12)) == (local(*MONDAY, 22), False)

    def test_bool_block_without_value_is_on(self) -> None:
        schedule = parse_schedule({"monday": [{"from": "06:00", "to": "08:00"}]}, BOOL_SPEC)
        assert schedule.days["monday"][0].value is True
        with pytest.raises(ScheduleError):
            BOOL_SPEC.validate("maybe")

    def test_missing_days_are_kept(self) -> None:
        first = parse_schedule({"monday": [{"from": "06:00", "to": "08:00"}]}, BOOL_SPEC)
        second = parse_schedule({"tuesday": [{"from": "07:00", "to": "09:00"}]}, BOOL_SPEC, first)
        assert len(second.days["monday"]) == 1
        assert len(second.days["tuesday"]) == 1

    def test_blocks_are_sorted(self) -> None:
        raw = {"monday": [{"from": "17:00", "to": "22:00"}, {"from": "06:00", "to": "08:00"}]}
        schedule = parse_schedule(raw, BOOL_SPEC)
        assert [block.start for block in schedule.days["monday"]] == [360, 1020]


class TestStateAndNextEvent:
    def test_empty_bool_schedule_is_off_forever(self) -> None:
        schedule = parse_schedule({}, BOOL_SPEC)
        assert current_value(schedule, BOOL_SPEC, local(*MONDAY, 12)) is False
        assert next_change(schedule, BOOL_SPEC, local(*MONDAY, 12)) == (None, None)

    def test_simple_block(self) -> None:
        schedule = parse_schedule({"monday": [{"from": "06:00", "to": "08:30"}]}, BOOL_SPEC)
        assert current_value(schedule, BOOL_SPEC, local(*MONDAY, 5, 59)) is False
        assert current_value(schedule, BOOL_SPEC, local(*MONDAY, 6, 0)) is True
        assert current_value(schedule, BOOL_SPEC, local(*MONDAY, 8, 30)) is False
        assert next_change(schedule, BOOL_SPEC, local(*MONDAY, 5)) == (local(*MONDAY, 6), True)
        assert next_change(schedule, BOOL_SPEC, local(*MONDAY, 7)) == (local(*MONDAY, 8, 30), False)

    def test_next_event_wraps_to_next_week(self) -> None:
        schedule = parse_schedule({"monday": [{"from": "06:00", "to": "08:00"}]}, BOOL_SPEC)
        moment, value = next_change(schedule, BOOL_SPEC, local(*MONDAY, 9))
        assert moment == local(2026, 12, 7, 6)
        assert value is True

    def test_no_fake_change_at_midnight(self) -> None:
        """Mo 22:00-24:00 plus Tu 00:00-06:00 is one continuous 'on' phase."""
        raw = {
            "monday": [{"from": "22:00", "to": "24:00"}],
            "tuesday": [{"from": "00:00", "to": "06:00"}],
        }
        schedule = parse_schedule(raw, BOOL_SPEC)
        assert next_change(schedule, BOOL_SPEC, local(*MONDAY, 23)) == (
            local(2026, 12, 1, 6),
            False,
        )

    def test_adjacent_blocks_with_same_value_are_merged(self) -> None:
        raw = {
            "monday": [
                {"from": "06:00", "to": "08:00", "value": 21},
                {"from": "08:00", "to": "10:00", "value": 21},
            ]
        }
        schedule = parse_schedule(raw, NUMBER_SPEC)
        assert next_change(schedule, NUMBER_SPEC, local(*MONDAY, 7)) == (local(*MONDAY, 10), None)

    def test_number_with_default(self) -> None:
        raw = {
            "default_value": 18,
            "monday": [
                {"from": "06:00", "to": "08:00", "value": 21},
                {"from": "08:00", "to": "10:00", "value": 19.5},
            ],
        }
        schedule = parse_schedule(raw, NUMBER_SPEC)
        assert current_value(schedule, NUMBER_SPEC, local(*MONDAY, 3)) == 18
        assert current_value(schedule, NUMBER_SPEC, local(*MONDAY, 7)) == 21
        assert next_change(schedule, NUMBER_SPEC, local(*MONDAY, 7)) == (local(*MONDAY, 8), 19.5)
        assert next_change(schedule, NUMBER_SPEC, local(*MONDAY, 9)) == (local(*MONDAY, 10), 18)

    def test_number_without_default_is_unknown_in_gaps(self) -> None:
        schedule = parse_schedule(
            {"monday": [{"from": "06:00", "to": "08:00", "value": 21}]}, NUMBER_SPEC
        )
        assert current_value(schedule, NUMBER_SPEC, local(*MONDAY, 3)) is None

    def test_daylight_saving_spring_forward(self) -> None:
        # 2027-03-28 (Sunday): clocks jump from 02:00 to 03:00 in Berlin.
        schedule = parse_schedule({"sunday": [{"from": "06:00", "to": "08:00"}]}, BOOL_SPEC)
        moment, _ = next_change(schedule, BOOL_SPEC, local(2027, 3, 28, 1))
        assert moment == local(2027, 3, 28, 6)
        assert moment.utcoffset().total_seconds() == 7200

    def test_daylight_saving_fall_back(self) -> None:
        # 2026-10-25 (Sunday): clocks go back from 03:00 to 02:00 in Berlin.
        schedule = parse_schedule({"sunday": [{"from": "06:00", "to": "08:00"}]}, BOOL_SPEC)
        moment, _ = next_change(schedule, BOOL_SPEC, local(2026, 10, 25, 1))
        assert moment == local(2026, 10, 25, 6)
        assert moment.utcoffset().total_seconds() == 3600


class TestLoadSchedule:
    def test_invalid_stored_day_is_dropped(self) -> None:
        stored = {
            "default_value": 18,
            "monday": [{"from": "06:00", "to": "08:00", "value": 40}],
            "tuesday": [{"from": "06:00", "to": "08:00", "value": 21}],
        }
        schedule, problems = load_schedule(stored, NUMBER_SPEC)
        assert schedule.days["monday"] == ()
        assert len(schedule.days["tuesday"]) == 1
        assert len(problems) == 1

    def test_round_trip(self) -> None:
        raw = {"default_value": "open", "friday": [{"from": "20:00", "to": "24:00", "value": "closed"}]}
        schedule = parse_schedule(raw, SELECT_SPEC)
        stored = schedule.as_dict(SELECT_SPEC)
        loaded, problems = load_schedule(stored, SELECT_SPEC)
        assert problems == []
        assert loaded == schedule


class TestHolidays:
    """The holiday row replaces the weekday on holidays."""

    RAW = {
        "default_value": "off",
        "monday": [{"from": "06:00", "to": "08:00"}],
        "holiday": [{"from": "08:00", "to": "12:00"}],
    }

    def test_holiday_replaces_weekday(self) -> None:
        schedule = parse_schedule(self.RAW, BOOL_SPEC)
        holidays = {local(*MONDAY).date()}
        # 07:00 would be on according to Monday, but it is a holiday.
        assert current_value(schedule, BOOL_SPEC, local(*MONDAY, 7), holidays) is False
        assert current_value(schedule, BOOL_SPEC, local(*MONDAY, 9), holidays) is True
        # Without the holiday the normal Monday applies.
        assert current_value(schedule, BOOL_SPEC, local(*MONDAY, 7)) is True

    def test_next_change_uses_holiday_blocks(self) -> None:
        schedule = parse_schedule(self.RAW, BOOL_SPEC)
        holidays = {local(*MONDAY).date()}
        assert next_change(schedule, BOOL_SPEC, local(*MONDAY, 5), holidays) == (
            local(*MONDAY, 8),
            True,
        )

    def test_holiday_next_week_only(self) -> None:
        """Only the dated Monday is a holiday, the following one is normal."""
        schedule = parse_schedule(self.RAW, BOOL_SPEC)
        holidays = {local(2026, 12, 7).date()}
        assert next_change(schedule, BOOL_SPEC, local(*MONDAY, 9), holidays) == (
            local(2026, 12, 7, 8),
            True,
        )

    def test_holiday_is_stored(self) -> None:
        schedule = parse_schedule(self.RAW, BOOL_SPEC)
        assert schedule.as_dict(BOOL_SPEC)["holiday"] == [
            {"from": "08:00", "to": "12:00", "value": True}
        ]
