"""What the settings card reads and writes. Administrators only."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

from .config_flow import KINDS
from .const import CONF_DARK_SENSOR, DOMAIN
from .settings import DARK_NUMBERS, DARK_TIMES, NUMBERS, PAIRS, TIMES, defaults

TIME = vol.Match(r"^([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?$")
MINUTES = vol.All(int, vol.Range(min=0, max=120))
HOUSEHOLD = vol.Schema(
    {vol.Optional(key): TIME for key in TIMES}
    | {vol.Optional(key): vol.All(int, vol.Range(min=-120, max=120)) for key in PAIRS}
    | {vol.Optional(key): MINUTES for key in NUMBERS}
    | {vol.Optional("holidays"): str}
    | {vol.Optional(key): TIME for key in DARK_TIMES}
    | {
        vol.Optional(key): vol.All(int, vol.Range(min=low, max=high))
        for key, (_, low, high) in DARK_NUMBERS.items()
    }
)


@callback
def async_register(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_get)
    websocket_api.async_register_command(hass, ws_update)


def _entry(hass: HomeAssistant) -> ConfigEntry | None:
    return next(iter(hass.config_entries.async_entries(DOMAIN)), None)


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "away_mode/get"})
@callback
def ws_get(hass: HomeAssistant, connection, msg: dict[str, Any]) -> None:
    if not (entry := _entry(hass)):
        connection.send_error(msg["id"], "not_found", "Away Mode is not set up")
        return
    connection.send_result(
        msg["id"],
        {
            "household": {k: v for k, v in (defaults() | dict(entry.options)).items() if k in defaults()},
            "unit": (state.attributes.get("unit_of_measurement") if (state := hass.states.get(entry.options.get(CONF_DARK_SENSOR) or "")) else None),
            "devices": [
                {
                    "id": sub.subentry_id,
                    "kind": sub.subentry_type,
                    "name": sub.title,
                    "entity_id": sub.data["entity_id"],
                    "values": {k: v for k, v in sub.data.items() if k != "entity_id"},
                    "limits": KINDS[sub.subentry_type][1],
                }
                for sub in entry.subentries.values()
            ],
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "away_mode/update",
        # Without a device the values are the household times.
        vol.Optional("device"): str,
        vol.Required("values"): dict,
    }
)
@callback
def ws_update(hass: HomeAssistant, connection, msg: dict[str, Any]) -> None:
    if not (entry := _entry(hass)):
        connection.send_error(msg["id"], "not_found", "Away Mode is not set up")
        return
    try:
        if "device" in msg:
            sub = entry.subentries[msg["device"]]
            limits = KINDS[sub.subentry_type][1]
            schema = vol.Schema(
                {
                    vol.Optional(key): bool
                    if limit is None
                    else vol.All(int, vol.Range(min=limit[0], max=limit[1]))
                    for key, limit in limits.items()
                }
            )
            values = schema(msg["values"])
            hass.config_entries.async_update_subentry(entry, sub, data={**sub.data, **values})
        else:
            values = HOUSEHOLD(msg["values"])
            hass.config_entries.async_update_entry(entry, options={**entry.options, **values})
    except (KeyError, vol.Invalid) as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    connection.send_result(msg["id"])
