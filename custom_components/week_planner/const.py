"""Constants for the Week Planner integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.util.hass_dict import HassKey

if TYPE_CHECKING:
    from .entity import WeekPlannerEntity

DOMAIN = "week_planner"

# Config entry data keys.
CONF_SCHEDULE_TYPE = "schedule_type"
CONF_UNIT = "unit_of_measurement"
CONF_DEVICE_CLASS = "device_class"
CONF_MIN = "min"
CONF_MAX = "max"
CONF_STEP = "step"
CONF_OPTIONS = "options"

# Options (changeable later by an admin).
CONF_HOLIDAY_CALENDAR = "holiday_calendar"

# How many days of holidays are read ahead. next_event looks at most 8 days
# ahead, one more covers the end of that range.
HOLIDAY_LOOKAHEAD_DAYS = 9

# Device classes offered for numeric schedules. Kept short on purpose,
# every one of them makes sense as a planned target value.
NUMBER_DEVICE_CLASSES = (
    "temperature",
    "humidity",
    "power",
    "illuminance",
)

# State attributes.
ATTR_NEXT_EVENT = "next_event"
ATTR_NEXT_VALUE = "next_value"
ATTR_SCHEDULE = "schedule"
ATTR_SCHEDULE_TYPE = "schedule_type"
ATTR_MIN = "min"
ATTR_MAX = "max"
ATTR_STEP = "step"
ATTR_HOLIDAY_CALENDAR = "holiday_calendar"
ATTR_HOLIDAY_TODAY = "holiday_today"
ATTR_HOLIDAYS = "holidays"

# Actions (services).
SERVICE_SET_SCHEDULE = "set_schedule"
SERVICE_GET_SCHEDULE = "get_schedule"

# Storage.
STORAGE_VERSION = 1

# Frontend: the card is shipped with the integration and served from here.
FRONTEND_URL_BASE = f"/{DOMAIN}"
CARD_FILENAME = "week-planner-card.js"

# Registry of all loaded Week Planner entities, keyed by entity_id.
# The actions use it to find their targets across both entity platforms.
DATA_ENTITIES: HassKey[dict[str, WeekPlannerEntity]] = HassKey(DOMAIN)
