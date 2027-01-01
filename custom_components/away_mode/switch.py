"""The Away Mode switch."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from . import AwayModeEntry
from .entity import device_info


async def async_setup_entry(
    hass: HomeAssistant, entry: AwayModeEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([AwaySwitch(entry)])


class AwaySwitch(SwitchEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_name = None  # the device's own switch: switch.away_mode
    _attr_should_poll = False

    def __init__(self, entry: AwayModeEntry) -> None:
        self._controller = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_away"
        self._attr_device_info = device_info(entry.entry_id)

    @property
    def is_on(self) -> bool:
        return self._controller.active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        since = self._controller.since
        return {
            "entities": self._controller.entities(),
            "since": since.isoformat() if since else None,
        }

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._controller.listen(self.async_write_ha_state))
        last = await self.async_get_last_state()
        if last and last.state == STATE_ON:
            self._controller.active = True
            since = last.attributes.get("since")
            self._controller.since = dt_util.parse_datetime(since) if since else last.last_changed

            # Devices may not be there yet while Home Assistant is still starting.
            async def resume(hass: HomeAssistant) -> None:
                await self._controller.async_resume()

            self.async_on_remove(async_at_started(self.hass, resume))

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._controller.async_set_active(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._controller.async_set_active(False)
