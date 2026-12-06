# Week Planner for Home Assistant

Week schedules that **every user can edit on the dashboard**, including users
without admin rights. Each day is a bar you can drag on your phone. A plan can
switch on/off, set a number (for example a target temperature) or pick one of
a few fixed options (for example a blind position).

> [!WARNING]
> **This integration is AI-generated ("vibe-coded").** The code was written
> mostly by an AI assistant (Claude) and reviewed and tested by a human only to
> a limited extent. Read the code before you rely on it, and test it with
> something harmless first.
>
> **Maintenance is irregular.** This is a personal hobby project. Issues and
> pull requests are welcome, but answers, fixes and updates may take a long
> time or may not happen at all. There is no support guarantee.

## Why

The built-in schedule helper of Home Assistant can only be edited by admins,
and its settings dialog also shows name, entity ID and area, which are easy to
break by accident. Week Planner keeps the setup (name, type, value range) with
the admin and lets everybody else change only the times and values.

## Features

- Three plan types:
  - **On/off**: a `binary_sensor`. Outside of the blocks it is `off`, or `on`
    if you set the default value to on. Each block switches on or off.
  - **Number**: a `sensor` with unit, minimum, maximum and step. Each block has
    its own value, a default value applies outside of the blocks.
  - **Selection**: a `sensor` with fixed options, one option per block plus a
    default.
- `next_event` attribute like the built-in schedule helper (time of the next
  change), plus `next_value` for number and selection plans. Adjacent blocks
  with the same value count as one, so `next_event` never reports a fake change
  at midnight.
- Action `week_planner.set_schedule` that only needs the *control* permission
  on the entity, so regular users can call it.
- Lovelace card with one draggable bar per weekday, made for touch screens.
  It is shipped with the integration and loaded automatically, no manual
  resource needed.
- English and German. Each user sees the language of their own profile.
- Plans are stored in `.storage` and are part of normal backups.

## Installation

### Marketplace (HACS)

1. Open the Marketplace (HACS), menu → *Custom repositories*.
2. Add `https://github.com/Manasat1997/ha-week-planner` with category
   *Integration*.
3. Install **Week Planner** and restart Home Assistant.

### Manual

Copy `custom_components/week_planner` into the `custom_components` folder of
your configuration and restart Home Assistant.

## Create a plan (admin, once)

*Settings → Devices & services → Helpers → Create helper → Week Planner*
(or *Add integration → Week Planner*).

1. Enter a name and choose the type. The type cannot be changed later.
2. For a number plan enter minimum, maximum, step and optionally a unit and a
   device class. For a selection plan enter the options.

A new plan is empty: on/off plans are `off`, number and selection plans are
`unknown` until a default value or a block is set.

### Holidays (optional)

A plan can get an extra row for holidays that applies instead of the
weekday. Open *Settings → Devices & services → Week Planner*, choose the plan
and *Configure*, then pick a **holiday calendar**. Every day with an event in
that calendar is a holiday. The built-in *Holiday* integration provides a
calendar with the public holidays of your country and region; any other
calendar (for example vacation days) works too. Leave the field empty to
remove the holiday row again.

## The card

```yaml
type: custom:week-planner-card
entity: sensor.living_room_target_temperature
title: Heating times   # optional, defaults to the entity name
step_minutes: 15       # optional, grid when dragging
colors:                # optional, on/off and selection plans
    "on": [76, 175, 80]    # on/off plans: keys "on" and "off"
    "off": "#455a64"
    # selection plans: one key per option, e.g. closed: [33, 33, 33]
```

On/off plans can show their states with own names, e.g. for heating:

```yaml
labels:
    "on": Comfort
    "off": Eco
```

Colors and names can also be set in the visual card editor. Number plans always use
a scale from blue (minimum) to red (maximum).

- Tap a free spot on a bar to add a one-hour block.
- Drag a block to move it. Tap it to select it: small round grips appear on
  its ends for changing start and end, and a panel opens over the other days
  with exact times, the value and *Delete*. The card keeps its size.
- Tap a day name (Mon, Tue, …) to copy the whole day to other days, to copy
  it to the clipboard or to clear it. While a day is in the clipboard, every
  card it fits into (same type, allowed values) shows a paste button next to
  each day, also on other dashboards.
- The default value (used outside of the blocks) is shown above the bars, tap
  it to change it.
- Number values can be typed (comma or dot) or changed with − and +.
- Every change is saved immediately.

## Actions

### `week_planner.set_schedule`

Days that are not given stay unchanged. An empty list clears a day. Times use
`HH:MM`, `24:00` is allowed as the end of a block. Blocks of one day must not
overlap.

```yaml
action: week_planner.set_schedule
target:
    entity_id: sensor.living_room_target_temperature
data:
    default_value: 18
    monday:
        - from: "06:00"
          to: "08:30"
          value: 21.5
        - from: "17:00"
          to: "22:00"
          value: 21
    tuesday: []
```

On/off plans use `on`/`off` (or `true`/`false`) as values. A block without
`value` is `on`, and without `default_value` the plan is `off` between blocks.

`holiday` works like a weekday and applies on holidays, see
[Holidays](#holidays-optional).

### `week_planner.get_schedule`

Returns the plan in the same format.

## Using a plan in automations and blueprints

The state and `next_event` look like the built-in schedule helper. To let a
blueprint accept both, extend the entity selector filter:

```yaml
selector:
    entity:
        filter:
            - domain: schedule
            - domain: binary_sensor
              integration: week_planner
```

## Permissions

The card and the action need the *control* permission on the entity. Regular
(non-admin) users have it by default. Creating, renaming or deleting a plan
stays an admin task.

## Removal

1. Delete the Week Planner cards from your dashboards.
2. *Settings → Devices & services → Week Planner*: delete each plan
   (⋮ → *Delete*). Its saved plan in `.storage` is deleted with it.
3. Uninstall **Week Planner** in the Marketplace (HACS), or delete
   `custom_components/week_planner` after a manual installation.
4. Restart Home Assistant. The card is no longer loaded in the browsers.

Automations and blueprints that use a plan entity need a different schedule
afterwards.

## Quality

The integration follows the "Bronze" level of the
[Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
plus some "Silver" rules. The status of every rule, including the ones that
do not apply to a local helper (no device, no login), is listed in
[`quality_scale.yaml`](custom_components/week_planner/quality_scale.yaml).

## Releases

Raise `version` in `custom_components/week_planner/manifest.json`, describe
the changes in a new section of [CHANGELOG.md](CHANGELOG.md) and merge both into
`main`. A workflow then creates the matching GitHub release (`v0.1.0`, …) with
that section as its text, which the Marketplace shows as "What's changed".
A check on every pull request fails if the changelog has no section for the
manifest version.

## Development

```bash
pip install pytest-homeassistant-custom-component
pytest
```

The time logic lives in `schedule_logic.py` without any Home Assistant
dependency and is tested separately (midnight, daylight saving time, merging).

## License

MIT, see [LICENSE](LICENSE).
