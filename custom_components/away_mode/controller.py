"""Plans the days and, while Away Mode is on, runs the house."""

from __future__ import annotations

import logging
import random
from collections.abc import Callable
from datetime import datetime, timedelta
from functools import partial

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event as HassEvent, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DARK_SENSOR,
    CONF_FORECAST,
    CONF_NOTIFY,
    CONF_OFF,
    CONF_PEOPLE,
    CONF_PRIVACY,
    CONF_SEED,
    SUBENTRY_BLIND,
    SUBENTRY_LIGHT,
)
from .darkness import Stretch, stretches
from .planner import Blind, Event, Light, plan_day
from .settings import defaults, to_darkness, to_settings

_LOGGER = logging.getLogger(__name__)
# cover.CoverEntityFeature.SET_POSITION
SET_POSITION = 4
GONE = (STATE_UNAVAILABLE, STATE_UNKNOWN)


class Controller:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.active = False
        self.since: datetime | None = None
        # What was on when leaving and its state then (a thermostat's mode), to put back on return.
        self.restore: dict[str, str] = {}
        self._late: list[CALLBACK_TYPE] = []  # blinds still to move after switching on
        self.dark: list[Stretch] = []
        self._samples: list[tuple[datetime, float]] = []
        self._done_until: datetime | None = None
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []

    def start(self) -> None:
        # Once a minute: simple, and a time missed by a moment is still run.
        self._unsubs.append(async_track_time_change(self.hass, self._tick, second=0))
        self._watch_people()

    async def async_changed(self) -> None:
        """A setting or a device changed: follow it without starting again."""
        self.stop()
        self.start()
        if self.active:
            await self.async_resume()
        else:
            self._changed()

    def _watch_people(self) -> None:
        if people := self.option(CONF_PEOPLE):
            self._unsubs.append(
                async_track_state_change_event(self.hass, people, self._person)
            )

    def stop(self) -> None:
        self._cancel_blinds()
        for unsub in self._unsubs:
            unsub()
        self._unsubs = []

    def option(self, key: str) -> list[str]:
        return list(self.entry.options.get(key, []))

    @callback
    def listen(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _changed(self) -> None:
        for listener in list(self._listeners):
            listener()

    def _devices(self, kind: str) -> list[dict]:
        return [
            dict(sub.data)
            for sub in self.entry.subentries.values()
            if sub.subentry_type == kind
        ]

    def entities(self) -> list[str]:
        """Everything Away Mode runs: cards lock these while it is on."""
        devices = self._devices(SUBENTRY_LIGHT) + self._devices(SUBENTRY_BLIND)
        return sorted(
            {d["entity_id"] for d in devices}
            | set(self.option(CONF_PRIVACY))
            | set(self.option(CONF_OFF))
        )

    def attributes(self) -> dict:
        """For the switch: what the cards show, and what must survive a restart."""
        return {
            "entities": self.entities(),
            "since": self.since.isoformat() if self.since else None,
            "restore": self.restore,
            "dark": [[s.entity_id, s.on.isoformat(), s.off.isoformat()] for s in self.dark],
            CONF_PRIVACY: self.option(CONF_PRIVACY),
            CONF_OFF: self.option(CONF_OFF),
            CONF_FORECAST: self.option(CONF_FORECAST),
            CONF_DARK_SENSOR: self.entry.options.get(CONF_DARK_SENSOR),
            CONF_PEOPLE: self.option(CONF_PEOPLE),
            CONF_NOTIFY: self.entry.options.get(CONF_NOTIFY),
            # What the page describes while Away Mode is off.
            "household": {
                key: value
                for key, value in (defaults() | dict(self.entry.options)).items()
                if key in defaults()
            },
            "lights": self._devices(SUBENTRY_LIGHT),
            "blinds": self._devices(SUBENTRY_BLIND),
        }

    def recall(self, attributes: dict, changed: datetime) -> None:
        """Take back what `attributes` saved before a restart."""
        since = attributes.get("since")
        self.since = dt_util.parse_datetime(since) if since else changed
        self.restore = dict(attributes.get("restore") or {})
        self.dark = [
            Stretch(entity_id, dt_util.parse_datetime(on), dt_util.parse_datetime(off))
            for entity_id, on, off in attributes.get("dark") or []
        ]

    def plan(self, now: datetime) -> list[Event]:
        """From yesterday (its evening may still run) to the day after tomorrow."""
        lights = [
            Light(**{k: v for k, v in data.items() if k != "dark_days"})
            for data in self._devices(SUBENTRY_LIGHT)
        ]
        blinds = [Blind(**data) for data in self._devices(SUBENTRY_BLIND)]
        settings = to_settings(self.entry.options)
        today = dt_util.as_local(now).date()
        events: list[Event] = []
        for offset in (-1, 0, 1, 2):
            day = today + timedelta(days=offset)
            sunrise = get_astral_event_date(self.hass, "sunrise", day)
            sunset = get_astral_event_date(self.hass, "sunset", day)
            if sunrise is None or sunset is None:  # polar day or night
                continue
            events += plan_day(
                day,
                dt_util.as_local(sunrise),
                dt_util.as_local(sunset),
                lights,
                blinds,
                settings,
                self.entry.data[CONF_SEED],
            )
        for stretch in self.dark:
            events.append(Event(stretch.on, stretch.entity_id, "on", "dark_sky"))
            if not stretch.held:
                events.append(Event(stretch.off, stretch.entity_id, "off", "dark_end"))
        return sorted(events)

    async def async_set_active(self, active: bool) -> None:
        """Switched by hand."""
        if active == self.active:
            return
        self.active = active
        if active:
            now = self.since = self._done_until = dt_util.now()
            self.restore = {}
            await self._house_off()
            # Lights that should be lit by now come on; nothing else is switched off.
            for event in self._latest(now, ("on", "off")).values():
                if event.action == "on":
                    await self._run(event)
            await self._blinds_now(now)
            await self._tell("Away mode on", "The house now looks lived in.")
        else:
            self.since = None
            self.dark = []
            self._cancel_blinds()
            for entity_id, before in self.restore.items():
                await self._put_back(entity_id, before)
            self.restore = {}
            await self._tell("Away mode off", "Welcome home.")
        self._changed()

    async def async_resume(self) -> None:
        """After a restart while on: put the house and every light where they belong. Blinds are left."""
        now = self._done_until = dt_util.now()
        await self._house_off()
        for event in self._latest(now, ("on", "off")).values():
            await self._run(event)
        self._changed()

    async def _house_off(self) -> None:
        for entity_id in [*self.option(CONF_PRIVACY), *self.option(CONF_OFF)]:
            data = {"entity_id": entity_id}
            state = self.hass.states.get(entity_id)
            if state and state.state not in ("off", *GONE):
                self.restore.setdefault(entity_id, state.state)
            # Not every water heater can be turned off, but most have an "off" mode.
            if entity_id.startswith("water_heater.") and state and "off" in state.attributes.get(
                "operation_list", []
            ):
                await self._call("water_heater", "set_operation_mode", data | {"operation_mode": "off"})
            else:
                await self._call("homeassistant", "turn_off", data)

    async def _put_back(self, entity_id: str, before: str) -> None:
        """As it was: turning a thermostat "on" could pick another mode."""
        data = {"entity_id": entity_id}
        if entity_id.startswith("climate."):
            await self._call("climate", "set_hvac_mode", data | {"hvac_mode": before})
        elif entity_id.startswith("water_heater.") and before != "on":
            await self._call("water_heater", "set_operation_mode", data | {"operation_mode": before})
        else:
            await self._call("homeassistant", "turn_on", data)

    def _latest(self, now: datetime, actions: tuple[str, str]) -> dict[str, Event]:
        """The last planned move of each device in the past day."""
        return {
            e.entity_id: e
            for e in self.plan(now)
            if e.action in actions and now - timedelta(days=1) < e.at <= now
        }

    async def _blinds_now(self, now: datetime) -> None:
        """Set each blind where the plan has it: the first now, the others one by one."""
        self._cancel_blinds()
        delay = 0
        for event in self._latest(now, ("open", "close")).values():
            if delay:
                self._late.append(async_call_later(self.hass, delay, partial(self._run_late, event)))
            else:
                await self._run(event)
            delay += random.randint(30, 90)

    async def _run_late(self, event: Event, _now: datetime) -> None:
        await self._run(event)

    def _cancel_blinds(self) -> None:
        while self._late:
            self._late.pop()()

    async def _tick(self, now: datetime) -> None:
        now = dt_util.as_local(now)
        self._sample(now)
        if self.active and self._done_until:
            self._darken(now)
            since, self._done_until = self._done_until, now
            for event in self.plan(now):
                if since < event.at <= now:
                    await self._run(event)
        self._changed()

    def _sample(self, now: datetime) -> None:
        sensor = self.entry.options.get(CONF_DARK_SENSOR)
        state = self.hass.states.get(sensor) if sensor else None
        try:
            self._samples.append((now, float(state.state)))
        except (AttributeError, ValueError):
            return
        self._samples = [s for s in self._samples if s[0] > now - timedelta(hours=2)]

    def _darken(self, now: datetime) -> None:
        self.dark = [s for s in self.dark if s.off > now - timedelta(days=2)]
        wanted = [d["entity_id"] for d in self._devices(SUBENTRY_LIGHT) if d.get("dark_days")]
        if not wanted:
            return
        evenings = [e for e in self.plan(now) if e.reason == "sunset" and e.at > now]
        lights = [
            (entity_id, next((e.at for e in evenings if e.entity_id == entity_id), None))
            for entity_id in wanted
            if (state := self.hass.states.get(entity_id)) and state.state == "off"
        ]
        self.dark += stretches(
            now,
            self._samples,
            to_darkness(self.entry.options),
            lights,
            self.dark,
            random.Random(),
        )

    async def _person(self, event: HassEvent) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        if not self.active or not new or new.state != STATE_ON or (old and old.state == STATE_ON):
            return
        extra: dict[str, str] = {}
        # A camera on the same device gives the picture.
        registry = er.async_get(self.hass)
        if (sensor := registry.async_get(new.entity_id)) and sensor.device_id:
            camera = next(
                (
                    e.entity_id
                    for e in er.async_entries_for_device(registry, sensor.device_id)
                    if e.domain == "camera"
                ),
                None,
            )
            if camera:
                extra["image"] = f"/api/camera_proxy/{camera}"
        await self._tell("Person seen while away", new.name, new.entity_id, extra)

    async def _tell(
        self, title: str, message: str, tag: str = "away_mode", extra: dict | None = None
    ) -> None:
        if not (target := self.entry.options.get(CONF_NOTIFY)):
            return
        await self._call(
            "notify",
            target.removeprefix("notify."),
            {
                "title": title,
                "message": message,
                "data": {"tag": tag, "group": "away", **(extra or {})},
            },
        )

    async def _run(self, event: Event) -> None:
        state = self.hass.states.get(event.entity_id)
        if state is None or state.state in GONE:
            return
        data: dict[str, object] = {"entity_id": event.entity_id}
        if event.action in ("on", "off"):
            domain, service = "homeassistant", f"turn_{event.action}"
        elif event.action == "close":
            domain, service = "cover", "close_cover"
        elif state.attributes.get("supported_features", 0) & SET_POSITION:
            domain, service = "cover", "set_cover_position"
            data["position"] = event.position
        else:
            domain, service = "cover", "open_cover"
        await self._call(domain, service, data)

    async def _call(self, domain: str, service: str, data: dict) -> None:
        try:
            await self.hass.services.async_call(domain, service, data, blocking=True)
        except Exception:  # one device failing must not stop the others
            _LOGGER.exception("Away Mode could not call %s.%s", domain, service)
