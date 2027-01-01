"""Looks through a Home Assistant for what Away Mode can use, so setup starts filled in.

Only suggestions: the setup screen shows them and they can be changed. Gates, garages and doors
are never suggested.
"""

from __future__ import annotations

import re
from typing import Any

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_BLINDS,
    CONF_DARK_SENSOR,
    CONF_FORECAST,
    CONF_LIGHTS,
    CONF_NOTIFY,
    CONF_OFF,
    CONF_PEOPLE,
    CONF_PRIVACY,
    DOMAIN,
)

# Words in a few languages; names are the only hint for plain switches.
LAMP = re.compile(r"light|lamp|luz|candeeiro|lumi[eè]re|licht|lampe|l[aá]mpara|luce", re.I)
BLIND = re.compile(r"blind|shutter|curtain|shade|estore|persiana|cortina|volet|rollladen|rollo", re.I)
NOT_BLIND = re.compile(r"gate|garage|door|port[aã]o|porta|garagem|tor\b", re.I)
HEATING = re.compile(r"heating|boiler|thermostat|aquecimento|caldeira|chauffage|heizung", re.I)
PROTECTION = re.compile(r"alert|frost|protect|notify|alarm", re.I)
PRIVACY = re.compile(r"privacy|privacidade", re.I)
PERSON = re.compile(r"person|pessoa", re.I)
SOLAR = re.compile(r"solar|photovolt|\bpv\b|_pv_|inverter|painel", re.I)
BLIND_CLASSES = ("blind", "shutter", "shade", "curtain", "awning")


def detect(hass: HomeAssistant) -> dict[str, Any]:
    registry = er.async_get(hass)
    entries = {e.entity_id: e for e in registry.entities.values()}
    camera_devices = {
        e.device_id for e in entries.values() if e.domain == "camera" and e.device_id
    }

    def usable(state: State) -> bool:
        entry = entries.get(state.entity_id)
        # Hidden, diagnostic and configuration entities are not things people switch.
        return not entry or not (entry.hidden or entry.entity_category or entry.platform == DOMAIN)

    def on_camera(state: State) -> bool:
        entry = entries.get(state.entity_id)
        return bool(entry and entry.device_id in camera_devices)

    def text(state: State) -> str:
        return f"{state.entity_id} {state.name}"

    def found(domain: str) -> list[State]:
        return sorted(
            (s for s in hass.states.async_all(domain) if usable(s)), key=lambda s: s.entity_id
        )

    def device_class(state: State) -> str | None:
        return state.attributes.get("device_class")

    # A group lists its members in `entity_id`: taking both would switch a lamp twice.
    lights = [
        s.entity_id
        for s in found("light")
        if "entity_id" not in s.attributes and not on_camera(s)
    ]
    switches = found("switch")
    switch_lights = [
        s.entity_id for s in switches if LAMP.search(text(s)) and not on_camera(s)
    ]
    blinds = [
        s.entity_id
        for s in found("cover")
        if device_class(s) in BLIND_CLASSES
        or (device_class(s) is None and BLIND.search(text(s)) and not NOT_BLIND.search(text(s)))
    ]
    privacy = [s.entity_id for s in switches if PRIVACY.search(text(s))]
    # Thermostats cover cooling too.
    heating = [
        s.entity_id for domain in ("climate", "water_heater", "fan") for s in found(domain)
    ] + [
        s.entity_id
        for domain in ("switch", "automation")
        for s in found(domain)
        if HEATING.search(text(s))
        and not PROTECTION.search(text(s))
        and s.entity_id not in switch_lights
    ]
    seen = [s for s in found("binary_sensor") if PERSON.search(text(s))]
    # One kind only, or a visit alerts twice: the cameras' own sensors, else occupancy helpers.
    people = [s.entity_id for s in seen if on_camera(s)] or [
        s.entity_id for s in seen if device_class(s) == "occupancy"
    ]
    phones = sorted(
        name
        for name in hass.services.async_services_for_domain("notify")
        if name.startswith("mobile_app_")
    )
    sensors = found("sensor")
    solar = [s for s in sensors if device_class(s) == "power" and SOLAR.search(text(s))]
    light_level = [s for s in sensors if device_class(s) == "illuminance" and not on_camera(s)]
    sky = (solar or light_level)[:1]
    forecast = [
        s.entity_id for s in sensors if isinstance(s.attributes.get("watts"), dict)
    ] if solar else []

    out: dict[str, Any] = {
        CONF_LIGHTS: lights + switch_lights,
        CONF_BLINDS: blinds,
        CONF_PRIVACY: privacy,
        CONF_OFF: heating,
        CONF_PEOPLE: people,
        CONF_NOTIFY: f"notify.{phones[0]}" if phones else "",
        CONF_DARK_SENSOR: sky[0].entity_id if sky else "",
        CONF_FORECAST: forecast,
    }
    # Lux and watts are different scales.
    if sky and device_class(sky[0]) == "illuminance":
        out["dark_level"] = 1000
    return out
