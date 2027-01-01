"""Plans the days and, while Away Mode is on, does the switching."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.util import dt as dt_util

from .const import CONF_SEED, SUBENTRY_BLIND, SUBENTRY_LIGHT
from .planner import Blind, Event, Light, plan_day
from .settings import to_settings

_LOGGER = logging.getLogger(__name__)
# cover.CoverEntityFeature.SET_POSITION
SET_POSITION = 4


class Controller:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.active = False
        self.since: datetime | None = None
        self._done_until: datetime | None = None
        self._listeners: list[Callable[[], None]] = []
        self._unsub: CALLBACK_TYPE | None = None

    def start(self) -> None:
        # Once a minute: simple, and a time missed by a moment is still run.
        self._unsub = async_track_time_change(self.hass, self._tick, second=0)

    def stop(self) -> None:
        if self._unsub:
            self._unsub()

    @callback
    def listen(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _changed(self) -> None:
        for listener in list(self._listeners):
            listener()

    def entities(self) -> list[str]:
        """The devices Away Mode moves: cards lock these while it is on."""
        return sorted(sub.data["entity_id"] for sub in self.entry.subentries.values())

    def plan(self, now: datetime) -> list[Event]:
        """From yesterday (its evening may still run) to the day after tomorrow."""
        lights: list[Light] = []
        blinds: list[Blind] = []
        for sub in self.entry.subentries.values():
            if sub.subentry_type == SUBENTRY_LIGHT:
                lights.append(Light(**sub.data))
            elif sub.subentry_type == SUBENTRY_BLIND:
                blinds.append(Blind(**sub.data))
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
        return sorted(events)

    async def async_set_active(self, active: bool) -> None:
        """Switched by hand. Lights that should be lit by now come on; nothing is switched off."""
        self.active = active
        self.since = None
        if active:
            now = self.since = dt_util.now()
            self._done_until = now
            for event in self._lights_now(now).values():
                if event.action == "on":
                    await self._run(event)
        self._changed()

    async def async_resume(self) -> None:
        """After a restart while on: put every light where the plan has it. Blinds are left."""
        self.active = True
        now = dt_util.now()
        self._done_until = now
        for event in self._lights_now(now).values():
            await self._run(event)
        self._changed()

    def _lights_now(self, now: datetime) -> dict[str, Event]:
        """The last planned switching of each light in the past day."""
        return {
            e.entity_id: e
            for e in self.plan(now)
            if e.action in ("on", "off") and now - timedelta(days=1) < e.at <= now
        }

    async def _tick(self, now: datetime) -> None:
        now = dt_util.as_local(now)
        if self.active and self._done_until:
            since, self._done_until = self._done_until, now
            for event in self.plan(now):
                if since < event.at <= now:
                    await self._run(event)
        self._changed()

    async def _run(self, event: Event) -> None:
        state = self.hass.states.get(event.entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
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
        try:
            await self.hass.services.async_call(domain, service, data, blocking=True)
        except Exception:  # one device failing must not stop the others
            _LOGGER.exception("Could not %s %s", service, event.entity_id)
