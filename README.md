# Away Mode for Home Assistant

Makes an empty home look lived in: lights around sunset and bedtime, morning lights while it is
still dark, blinds that open and close. You pick the devices; anything new stays out until picked.

## State: early

| Part | State |
|---|---|
| Pick lights, lamp switches and blinds | done |
| Settings for each light and blind (Settings > Devices & services > Away Mode) | done |
| Household times: bedtimes, getting up, holidays ("Configure") | done |
| `switch` Away: evenings, mornings, blinds while on | done, tested only in CI |
| `sensor` Next planned switching: the plan and why | done |
| Cards: Away page, settings, lock | done, not yet tried in a browser on a real install |
| Dark days from a solar panel or light sensor | done |
| Camera privacy, heating off, person alerts to the phone | done |
| Proven on a real install | not yet |

Nothing moves unless the Away switch is on. Switching it on also brings lights and blinds to where
the plan has them at that hour, the blinds one at a time.

## Cards

The integration loads them itself; add them to any dashboard.

```yaml
type: custom:away-mode-card          # everything; show: [now, next, button, timeline] picks pieces
type: custom:away-mode-status-card   # the button and the next move, for a home page
type: custom:away-mode-timeline-card # what was done and what comes next
type: custom:away-mode-settings-card # all settings in one card (administrators)
type: custom:away-mode-people-card   # who is home, and the last 24 hours (history: false hides the chart)
type: custom:away-mode-lock-card     # dims a card while Away Mode runs its device
card:
  type: tile
  entity: light.hall
```

## Install

HACS > three dots > Custom repositories > add `https://github.com/luis-mc/ha-away-mode` as
*Integration*, download, restart Home Assistant, then Settings > Devices & services >
Add integration > Away Mode.

The setup screen is filled in with what it finds: lamps, blinds (never gates or garage doors),
camera privacy switches, heating, person sensors, your phone and a solar or light sensor. Check the
lists and press Submit. An **Away Mode** page appears in the sidebar; nothing else to configure.

## Tests

`pip install pytest-homeassistant-custom-component && pytest` (Linux or macOS). The planner alone runs anywhere:
`python -m unittest discover -s tests -p test_planner.py`.
