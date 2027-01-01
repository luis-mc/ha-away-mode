# Away Mode for Home Assistant

Makes an empty home look lived in: lights around sunset and bedtime, morning lights while it is
still dark, blinds that open and close. You pick the devices; anything new stays out until picked.

## State: early, plans only

Version 0.1 **moves nothing**. It adds a sensor, *Next planned switching*, whose `events`
attribute lists what it would do and why, so the plan can be checked first.

| Part | State |
|---|---|
| Pick lights, lamp switches and blinds | done |
| Plan: evenings, mornings, holidays, blinds | done |
| Per-device settings and household times | to do (defaults for now) |
| Switching on an Away switch | to do |
| Away page and settings card | to do |
| Dark days from a solar panel or light sensor | to do |
| Cameras, heating, phone alerts | to do |

## Install

HACS > three dots > Custom repositories > add `https://github.com/luis-mc/ha-away-mode` as
*Integration*, download, restart Home Assistant, then Settings > Devices & services >
Add integration > Away Mode.

## Tests

`python -m unittest discover tests`
