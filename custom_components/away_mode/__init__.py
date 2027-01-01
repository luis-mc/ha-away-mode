"""Away Mode: make an empty home look lived in."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import panel_custom
from homeassistant.components.frontend import add_extra_js_url, async_remove_panel
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from . import api
from .const import DOMAIN
from .controller import Controller

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PANEL = "away-mode"

PLATFORMS = [Platform.SENSOR, Platform.SWITCH]

type AwayModeEntry = ConfigEntry[Controller]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the cards and what the settings card talks to."""
    api.async_register(hass)
    version = (await async_get_integration(hass, DOMAIN)).version
    url = f"/away_mode_frontend/{version}"
    # Not cached: a HACS update of the cards shows on the next page load, without a restart.
    await hass.http.async_register_static_paths(
        [StaticPathConfig(url, str(Path(__file__).parent / "frontend"), False)]
    )
    add_extra_js_url(hass, f"{url}/away-mode.js")
    hass.data[DOMAIN] = f"{url}/away-mode.js"
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AwayModeEntry) -> bool:
    entry.runtime_data = controller = Controller(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    controller.start()
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL,
        webcomponent_name="away-mode-panel",
        module_url=hass.data[DOMAIN],
        sidebar_title="Away Mode",
        sidebar_icon="mdi:shield-home",
        require_admin=False,
    )
    entry.async_on_unload(controller.stop)
    entry.async_on_unload(entry.add_update_listener(_changed))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AwayModeEntry) -> bool:
    async_remove_panel(hass, PANEL)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _changed(hass: HomeAssistant, entry: AwayModeEntry) -> None:
    await entry.runtime_data.async_changed()
