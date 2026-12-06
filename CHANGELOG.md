# Changelog

All notable changes of Week Planner. The section of a version is used as the
text of its GitHub release, which the Marketplace (HACS) shows as
"What's changed".

## [1.0.0] - 2026-12-06

**Week Planner is now 1.0.0.** From this version on, the actions
(`set_schedule`, `get_schedule`), the entity attributes (`next_event`,
`next_value`, `schedule`, …) and the card options are considered stable.
An incompatible change to any of them will only come with a new major
version (2.0.0). Existing plans, entity ids, automations and blueprints keep
working unchanged; there is nothing to do after the update.

This release brings the integration to the "Bronze" level of the Home
Assistant Integration Quality Scale plus the Silver rules for actions,
unavailability, logging, parallel updates, unloading and re-authentication.
The status of every rule is listed in
`custom_components/week_planner/quality_scale.yaml`.

### Changed

- **No half-changed plans anymore.** When `set_schedule` targets several
  plans at once, all of them are checked first and only then saved. If one
  plan is invalid (for example a block without value in a number plan),
  none of the plans is changed. Before, the plans in front of the invalid
  one were already saved.
- **Clear error when a plan cannot be saved.** If the plan file cannot be
  written (for example a full disk), the action now fails with a readable,
  translated message ("The plan … could not be saved") instead of an
  internal error. The old plan stays active.
- **Holiday calendar outages are logged once.** If the holiday calendar of
  a plan cannot be read, a warning appears once in the log, and an info
  message once it is readable again. Before, every attempt was only a debug
  message, so an outage went unnoticed. During Home Assistant's start, a
  calendar that is not loaded yet is still only a debug message. As before,
  the weekdays apply while the calendar is missing.
- **Clearer setup form.** Name, minimum and maximum got a short help text
  (English and German).
- Internal: entities use `has_entity_name` and both platforms set
  `PARALLEL_UPDATES`, as Home Assistant recommends. Names and entity ids do
  not change.

### Documentation

- README: new sections "Removal" (how to remove the integration completely)
  and "Quality".
- New `quality_scale.yaml` with the status of every Quality Scale rule and
  the reason for each rule that does not apply (no device, no login).

### Tests

- New tests for all form errors of the setup, multi-target actions, save
  errors, unloading and reloading, the entity name and the once-only
  logging of calendar outages. The setup flow is now fully covered.

## [0.4.0] - 2026-11-30

### New

- **Own names for "on" and "off".** On/off plans can show their two states
  with your own words, for example *Comfort* and *Eco* for a heating plan.
  The names belong to the card, so the same plan can be called differently
  on different dashboards. Set them in the visual card editor
  (*Name for "On"* / *Name for "Off"*) or in YAML:
  ```yaml
  labels:
      "on": Comfort
      "off": Eco
  ```
  The names are used everywhere in the card: status line, default value,
  blocks and the on/off buttons. The entity itself stays `on`/`off`, so
  automations and blueprints keep working.
- **Copy a day to the clipboard and paste it into another plan.** In the
  day panel (tap a day name) the new button *Copy to clipboard* keeps the
  day. Every Week Planner card that the day fits into then shows a paste
  button next to each day, also on other dashboards and in other browser
  tabs. A tap replaces that day with the copied one. A bar at the top shows
  what is copied; ✕ empties the clipboard.
  - A day only fits into a plan of the same type. For number plans every
    value must be within the plan's range and step, for selection plans
    every value must be one of its options. Otherwise the card says that the
    copied day does not fit, and no paste buttons appear.
  - The clipboard is stored in the browser (per device), not in Home
    Assistant.

## [0.3.1] - 2026-11-30

### Changed

- **Copying a day moved to the day name.** *Copy this day to …* used to sit
  in the panel of a single block, although it copies the whole day, and it
  was only reachable by tapping a block. Now a tap on a day name (Mo, Di, …,
  FT) opens a small panel for the whole day: pick the target days and tap
  *Copy*. The same panel has **Clear day**, which removes all blocks of that
  day at once. A second tap on the day name closes the panel. The day names
  are underlined with dots to show that they can be tapped.
- The block panel now only contains what belongs to the block: times,
  value and *Delete*.

- **The card editor explains where the holiday row is switched on.** It
  shows whether the plan has a holiday calendar and the way to the setting:
  *Settings → Devices & services → Helpers → (plan) → gear icon → Week
  Planner options*. The calendar belongs to the plan and not to the card, so
  automations see the holidays as well.

### Fixed

- **Typing a time no longer jumps ahead.** The *From* and *To* fields took
  over every typed digit right away, so typing "2" for 22:00 first set
  02:00 and collided with other blocks. The time is now only taken over when
  you press Enter or leave the field. Updates from Home Assistant also no
  longer overwrite a field while you are typing in it.

## [0.3.0] - 2026-11-29

### New

- **Optional holiday row.** A plan can now have an eighth row, *Holiday*
  ("FT" for Feiertag in German), that applies instead of the weekday on
  holidays. State, `next_event` and `next_value` take holidays into account,
  so for example the heating starts later on a public holiday.
  - An admin switches it on per plan: *Settings → Devices & services → Week
    Planner → (plan) → Configure*, then choose a **holiday calendar**.
  - Every day with an event in that calendar counts as a holiday. The
    built-in **Holiday** integration of Home Assistant provides a calendar
    with the public holidays of your country and region. Your own calendar
    (for example vacation days) works as well.
  - Without a calendar nothing changes, the card shows the seven weekdays as
    before.
- The card highlights the holiday row instead of the weekday when today is a
  holiday, and *Copy this day to …* also offers the holiday row.
- Action `week_planner.set_schedule` accepts `holiday` like a weekday, and
  `get_schedule` returns it.
- New attributes when a calendar is set: `holiday_calendar`, `holiday_today`
  and `holidays` (the holidays of the next days).

### Notes

- Holidays are read for the next 9 days, again every night and whenever the
  calendar changes. If the calendar cannot be read, the weekdays apply.

## [0.2.1] - 2026-11-29

### Fixed

- **The editing panel opened in the wrong place.** On real dashboards the
  panel for a block could appear at the very top of the dashboard, on top of
  other cards, instead of inside the Week Planner card. It now always opens
  inside the card, over the other days (below early weekdays, above late
  ones).
- **Flickering when changing the default value.** Every save rebuilt the
  whole card frame, which made it flash. Now only the content is updated,
  and only when something visible changed.
- **"Clear" could undo itself.** Tapping a value and then "Clear" right
  after saved the value again a moment later. A pending value change is now
  dropped when the default value is cleared.

### Changed

- **On/off plans no longer show "Clear"** for the default value. Their
  default is simply *on* or *off*, an empty default was the same as *off*.
- For number and selection plans the button is now called
  **"No default value"** and a short text explains what the default value
  does.

### Upgrade notes

- After the update restart Home Assistant and reload the browser (or clear
  the app cache on phones) so the fixed card is loaded.

## [0.2.0] - 2026-11-29

### New

- **Default value for on/off plans.** An on/off plan can now be *on* outside
  of its blocks. Each block switches either on or off, so "always on, but off
  at night" is one block instead of many.
  - Action: `default_value: on` (or `off`), and `value: on`/`off` per block.
    A block without `value` is still `on`, so existing plans keep working.
- **Type numbers on the keyboard.** The value of a number plan can now be
  typed directly (comma or dot), next to the − and + buttons. It is rounded
  to the step and kept within minimum and maximum.
- **Own colors in the card.** In the visual card editor (or with `colors:` in
  YAML) you can pick a color for *on* and *off*, and for every option of a
  selection plan. The colors belong to the card, so two cards can show the
  same plan differently. Number plans keep the blue-to-red scale.
- **Brand icon.** The integration now shows its own icon in Home Assistant
  and in the Marketplace.

### Changed

- **The editing panel floats over the other days** instead of being added
  below the bars. For early weekdays it opens below the selected day, for
  late weekdays above it. The card keeps its size, so nothing jumps and no
  scrolling is needed. *Close* is now the ✕ in the top right corner.
- **Slimmer blocks.** Thinner outline, smaller corner radius, and small round
  grips centered on the ends of the selected block instead of large circles
  below it. The following days no longer move down when a block is selected.
  On very short blocks the grips sit fully outside, so the block itself can
  still be dragged.
- **"Outside of blocks" is now called "Default value"** ("Standardwert" in
  German). The free parts of the bars are lightly tinted with the default
  value, so a plan that is *on* by default no longer looks *off*.
- The default value row is shown for all plan types.

### Fixed

- **Readable error messages.** When saving failed (for example because the
  connection to Home Assistant dropped), the card showed
  "Could not save: [object Object]". It now shows the actual reason, such as
  "connection lost" or the validation message.

### Upgrade notes

- After the update restart Home Assistant and reload the browser (or clear
  the app cache on phones) so the new card is loaded.
- Existing plans and cards keep working without changes.

## [0.1.0] - 2026-11-29

First release.

- Week plans as helpers with three types: on/off (`binary_sensor`), number
  (`sensor` with unit, minimum, maximum and step) and selection (`sensor`
  with fixed options).
- `next_event` attribute like the built-in schedule helper, plus
  `next_value`. Adjacent blocks with the same value count as one.
- Actions `week_planner.set_schedule` and `week_planner.get_schedule`, usable
  by regular (non-admin) users with the *control* permission.
- Lovelace card `custom:week-planner-card` with one draggable bar per
  weekday, shipped with the integration and loaded automatically.
- English and German, following each user's profile language.
