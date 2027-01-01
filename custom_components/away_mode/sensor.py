"""The plan, as a sensor: state is the next switching, the attributes list them all."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import AwayModeEntry
from .entity import device_info


async def async_setup_entry(
    hass: HomeAssistant, entry: AwayModeEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([PlanSensor(entry)])


class PlanSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "next_event"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_should_poll = False
    # The list is long and changes only with the plan: not worth keeping in the database.
    _unrecorded_attributes = frozenset({"events"})

    def __init__(self, entry: AwayModeEntry) -> None:
        self._controller = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_next_event"
        self._attr_device_info = device_info(entry.entry_id)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._controller.listen(self._changed))
        self._update()

    @callback
    def _changed(self) -> None:
        self._update()
        self.async_write_ha_state()

    def _update(self) -> None:
        now = dt_util.now()
        plan = self._controller.plan(now)
        self._attr_native_value = next((e.at for e in plan if e.at > now), None)
        events = [e for e in plan if e.at > now - timedelta(hours=12)]
        self._attr_extra_state_attributes = {
            "active": self._controller.active,
            "events": [
                {
                    "at": dt_util.as_local(e.at).isoformat(),
                    "entity_id": e.entity_id,
                    "action": e.action,
                    "reason": e.reason,
                    "position": e.position,
                }
                for e in events
            ],
        }
