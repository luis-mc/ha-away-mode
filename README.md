# Away Mode for Home Assistant

**Leave home. Your house keeps living.**

An empty house gives itself away: dark windows, blinds that never move, or lamps on a timer that
click on at the same second every night. Away Mode makes yours look like someone is there. Flip one
switch when you go, flip it back when you return.

## Why you will like it

- **Looks like people, not a timer.** Lights and blinds follow sunset and sunrise with a random
  delay, each on its own, with later bedtimes on Fridays, Saturdays and before holidays.
- **Set up in minutes.** It finds your lamps, blinds, cameras, heating and phone. Check the lists
  and press Submit. No YAML.
- **Guards while you are out.** Cameras start seeing, and your phone gets an alert when one sees a
  person.
- **Saves energy.** Heating, water heater and fans go off, and come back as they were.
- **Handles dull days.** With a solar panel or light sensor, lights come on when it turns dark.
- **Shows its plan.** See what happens next and why, on its own page in the sidebar.
- **Stays under your control.** Only the devices you pick are touched. Gates and garage doors are
  never suggested. Nothing moves while the switch is off.

## Install

Two steps. Both buttons need [HACS](https://hacs.xyz).

**1. Download.** Press the button, download **Away Mode**. Restart Home Assistant only if it asks.

[![Open your Home Assistant and add Away Mode to HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=luis-mc&repository=ha-away-mode&category=integration)

**2. Set up.** Press the button and check the lists.

[![Open your Home Assistant and set up Away Mode](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=away_mode)

An **Away Mode** page appears in the sidebar. There is nothing else to configure.

By hand: HACS > three dots > Custom repositories > add `https://github.com/luis-mc/ha-away-mode`
as *Integration*, then Settings > Devices & services > Add integration > Away Mode.

---

# Technical details

## What the setup screen fills in

Lamps, blinds, camera privacy switches, heating, person sensors, your phone and a solar or light
sensor. Settings for each light and blind are under Settings > Devices & services > Away Mode;
household times and holidays under "Configure".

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
| Proven on a real install | just started |

Nothing moves unless the Away switch is on. Switching it on also brings lights and blinds to where
the plan has them at that hour, the blinds one at a time.

## Cards

The integration loads them itself; add them to any dashboard.

```yaml
type: custom:away-mode-card          # everything; show: [button, now, next, timeline] picks pieces
type: custom:away-mode-status-card   # the button and the next move, for a home page
type: custom:away-mode-timeline-card # what was done and what comes next
type: custom:away-mode-settings-card # all settings in one card (administrators)
type: custom:away-mode-people-card   # who is home, and the last 24 hours (history: false hides the chart)
type: custom:away-mode-lock-card     # dims a card while Away Mode runs its device
card:
  type: tile
  entity: light.hall
```

## Tests

`pip install pytest-homeassistant-custom-component && pytest` (Linux or macOS). The planner alone runs anywhere:
`python -m unittest discover -s tests -p test_planner.py`.
