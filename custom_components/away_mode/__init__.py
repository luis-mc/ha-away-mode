"""Away Mode: make an empty home look lived in."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .controller import Controller

PLATFORMS = [Platform.SENSOR, Platform.SWITCH]

type AwayModeEntry = ConfigEntry[Controller]


async def async_setup_entry(hass: HomeAssistant, entry: AwayModeEntry) -> bool:
    entry.runtime_data = controller = Controller(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    controller.start()
    entry.async_on_unload(controller.stop)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AwayModeEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _reload(hass: HomeAssistant, entry: AwayModeEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
