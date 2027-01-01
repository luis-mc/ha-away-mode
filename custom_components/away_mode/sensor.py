"""The plan, as a sensor: state is the next switching, the attributes list them all."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.util import dt as dt_util

from .const import CONF_BLINDS, CONF_HOLIDAYS, CONF_LIGHTS, CONF_SEED, CONF_SWITCH_LIGHTS
from .planner import Blind, Event, Light, Settings, plan_day


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([PlanSensor(entry)])


class PlanSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "next_event"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_should_poll = False
    # The list is long and changes only with the plan: not worth keeping in the database.
    _unrecorded_attributes = frozenset({"events"})

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_next_event"

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_track_time_change(self.hass, self._refresh, minute=range(0, 60, 5), second=0)
        )
        self._refresh()

    @callback
    def _refresh(self, now: datetime | None = None) -> None:
        now = now or dt_util.now()
        events = [e for e in self._plan(now) if e.at > now]
        self._attr_native_value = events[0].at if events else None
        self._attr_extra_state_attributes = {
            "events": [
                {
                    "at": dt_util.as_local(e.at).isoformat(),
                    "entity_id": e.entity_id,
                    "action": e.action,
                    "reason": e.reason,
                    "position": e.position,
                }
                for e in events
            ]
        }
        self.async_write_ha_state()

    def _plan(self, now: datetime) -> list[Event]:
        """Yesterday (its evening may still run), today and tomorrow."""
        options = self._entry.options
        lights = [
            Light(entity_id)
            for entity_id in [*options.get(CONF_SWITCH_LIGHTS, []), *options.get(CONF_LIGHTS, [])]
        ]
        blind_list = [Blind(entity_id) for entity_id in options.get(CONF_BLINDS, [])]
        settings = Settings(
            holidays=frozenset(
                part.strip() for part in options.get(CONF_HOLIDAYS, "").split(",") if part.strip()
            )
        )
        events: list[Event] = []
        for offset in (-1, 0, 1):
            day = dt_util.as_local(now).date() + timedelta(days=offset)
            sunrise = get_astral_event_date(self.hass, "sunrise", day)
            sunset = get_astral_event_date(self.hass, "sunset", day)
            if sunrise is None or sunset is None:  # polar day or night
                continue
            events += plan_day(
                day,
                dt_util.as_local(sunrise),
                dt_util.as_local(sunset),
                lights,
                blind_list,
                settings,
                self._entry.data[CONF_SEED],
            )
        return sorted(events)
