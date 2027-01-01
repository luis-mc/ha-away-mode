"""Setup screens: the devices Away Mode may move, each with its own settings, and the household."""

from __future__ import annotations

import random
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryData,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    CONF_BLINDS,
    CONF_DARK_LIGHTS,
    CONF_DARK_SENSOR,
    CONF_FORECAST,
    CONF_LIGHTS,
    CONF_NOTIFY,
    CONF_OFF,
    CONF_PEOPLE,
    CONF_PRIVACY,
    CONF_SEED,
    CONF_SWITCH_LIGHTS,
    DOMAIN,
    SUBENTRY_BLIND,
    SUBENTRY_LIGHT,
)
from .detect import detect
from .planner import Blind, Light
from .settings import DARK_NUMBERS, DARK_TIMES, NUMBERS, PAIRS, TIMES, defaults


def _pick(domain: str | list[str], multiple: bool = False) -> selector.EntitySelector:
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain=domain, multiple=multiple)
    )


def _number(low: int, high: int, unit: str) -> vol.All:
    return vol.All(
        selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=low,
                max=high,
                step=1,
                unit_of_measurement=unit,
                mode=selector.NumberSelectorMode.BOX,
            )
        ),
        vol.Coerce(int),
    )


# The settings of one device: name -> (lowest, highest, unit), or None for yes or no.
LIGHT_FIELDS = {
    "on_from": (-120, 240, "min"),
    "on_to": (-120, 240, "min"),
    "evening_skip": (0, 100, "%"),
    "off_from": (0, 120, "min"),
    "off_to": (0, 120, "min"),
    "morning_skip": (0, 100, "%"),
    "dark_days": None,
}
BLIND_FIELDS = {"max_position": (10, 100, "%")}
KINDS = {
    SUBENTRY_LIGHT: (Light, LIGHT_FIELDS, ["light", "switch"]),
    SUBENTRY_BLIND: (Blind, BLIND_FIELDS, "cover"),
}


def _name(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    return state.name if state else entity_id


def _house_schema(hass: HomeAssistant, current: dict[str, Any]) -> dict[Any, Any]:
    """Cameras, heating, phone. Suggested rather than default, so that they can be emptied."""
    notify = [f"notify.{name}" for name in hass.services.async_services_for_domain("notify")]
    return {
        _optional(current, CONF_PRIVACY): _pick(["switch", "input_boolean"], True),
        _optional(current, CONF_OFF): _pick(
            ["switch", "input_boolean", "climate", "automation"], True
        ),
        _optional(current, CONF_PEOPLE): _pick("binary_sensor", True),
        _optional(current, CONF_NOTIFY): selector.SelectSelector(
            selector.SelectSelectorConfig(options=sorted(notify), custom_value=True)
        ),
    }


def _optional(current: dict[str, Any], key: str) -> vol.Optional:
    return vol.Optional(key, description={"suggested_value": current.get(key)})


def _initial(model: type, fields: dict) -> dict[str, Any]:
    item = model("")
    return {key: False if limits is None else getattr(item, key) for key, limits in fields.items()}


def _device(
    hass: HomeAssistant, kind: str, entity_id: str, **changed: Any
) -> ConfigSubentryData:
    """A device with the default settings."""
    model, fields, _ = KINDS[kind]
    return ConfigSubentryData(
        data={"entity_id": entity_id} | _initial(model, fields) | changed,
        subentry_type=kind,
        title=_name(hass, entity_id),
        unique_id=entity_id,
    )


class AwayModeConfigFlow(ConfigFlow, domain=DOMAIN):
    """One Away Mode per Home Assistant."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self._create(user_input)
        # Filled in with what this Home Assistant has.
        found = detect(self.hass)
        schema: dict[Any, Any] = {
            _optional(found, CONF_LIGHTS): _pick("light", True),
            _optional(found, CONF_SWITCH_LIGHTS): _pick("switch", True),
            _optional(found, CONF_BLINDS): _pick("cover", True),
            **_house_schema(self.hass, found),
            _optional(found, CONF_DARK_SENSOR): _pick("sensor"),
            vol.Optional(CONF_DARK_LIGHTS, default=bool(found[CONF_DARK_SENSOR])): (
                selector.BooleanSelector()
            ),
        }
        return self.async_show_form(step_id="user", data_schema=vol.Schema(schema))

    def _create(self, user_input: dict[str, Any]) -> ConfigFlowResult:
        found = detect(self.hass)
        sensor = user_input.get(CONF_DARK_SENSOR, "")
        options = defaults() | {
            key: user_input.get(key, []) for key in (CONF_PRIVACY, CONF_OFF, CONF_PEOPLE)
        }
        options |= {CONF_NOTIFY: user_input.get(CONF_NOTIFY, ""), CONF_DARK_SENSOR: sensor}
        # The forecast and the scale of the level belong to the sensor that was found.
        if sensor and sensor == found[CONF_DARK_SENSOR]:
            options[CONF_FORECAST] = found[CONF_FORECAST]
            options["dark_level"] = found.get("dark_level", options["dark_level"])
        dark = bool(sensor) and user_input.get(CONF_DARK_LIGHTS, False)
        lights = [
            *user_input.get(CONF_SWITCH_LIGHTS, []),
            *user_input.get(CONF_LIGHTS, []),
        ]
        return self.async_create_entry(
            title="Away Mode",
            data={CONF_SEED: random.randrange(1_000_000)},
            options=options,
            subentries=[
                _device(self.hass, SUBENTRY_LIGHT, e, dark_days=dark) for e in lights
            ]
            + [_device(self.hass, SUBENTRY_BLIND, e) for e in user_input.get(CONF_BLINDS, [])],
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_LIGHT: LightFlow, SUBENTRY_BLIND: BlindFlow}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return HouseholdFlow()


class DeviceFlow(ConfigSubentryFlow):
    """Add one device, or change its settings."""

    kind: str

    def _schema(self, current: dict[str, Any], with_entity: bool) -> vol.Schema:
        _, fields, domain = KINDS[self.kind]
        schema: dict[Any, Any] = {}
        if with_entity:
            schema[vol.Required("entity_id")] = _pick(domain)
        for key, limits in fields.items():
            schema[vol.Required(key, default=current.get(key, False))] = (
                selector.BooleanSelector() if limits is None else _number(*limits)
            )
        return vol.Schema(schema)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        if user_input is not None:
            entity_id = user_input["entity_id"]
            if any(s.unique_id == entity_id for s in self._get_entry().subentries.values()):
                return self.async_abort(reason="already_configured")
            return self.async_create_entry(
                title=_name(self.hass, entity_id), data=user_input, unique_id=entity_id
            )
        model, fields, _ = KINDS[self.kind]
        return self.async_show_form(
            step_id="user", data_schema=self._schema(_initial(model, fields), True)
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            return self.async_update_and_abort(
                self._get_entry(), subentry, data={**subentry.data, **user_input}
            )
        return self.async_show_form(
            step_id="reconfigure", data_schema=self._schema(dict(subentry.data), False)
        )


class LightFlow(DeviceFlow):
    kind = SUBENTRY_LIGHT


class BlindFlow(DeviceFlow):
    kind = SUBENTRY_BLIND


class HouseholdFlow(OptionsFlow):
    """"Configure": household times, the rest of the house, dark days."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(step_id="init", menu_options=["household", "house", "dark"])

    def _current(self) -> dict[str, Any]:
        return defaults() | dict(self.config_entry.options)

    def _save(self, values: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(data={**self.config_entry.options, **values})

    async def async_step_household(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self._save(user_input)
        current = self._current()
        schema: dict[Any, Any] = {
            vol.Required(key, default=current[key]): selector.TimeSelector() for key in TIMES
        }
        for key in (*PAIRS, *NUMBERS):
            schema[vol.Required(key, default=current[key])] = _number(0, 120, "min")
        schema[vol.Optional("holidays", default=current["holidays"])] = str
        return self.async_show_form(step_id="household", data_schema=vol.Schema(schema))

    async def async_step_house(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            empty: dict[str, Any] = {key: [] for key in (CONF_PRIVACY, CONF_OFF, CONF_PEOPLE)}
            return self._save(empty | {CONF_NOTIFY: ""} | user_input)
        return self.async_show_form(
            step_id="house", data_schema=vol.Schema(_house_schema(self.hass, self._current()))
        )

    async def async_step_dark(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self._save({CONF_DARK_SENSOR: "", CONF_FORECAST: []} | user_input)
        current = self._current()
        schema: dict[Any, Any] = {
            _optional(current, CONF_DARK_SENSOR): _pick("sensor"),
            _optional(current, CONF_FORECAST): _pick("sensor", True),
        }
        for key in DARK_TIMES:
            schema[vol.Required(key, default=current[key])] = selector.TimeSelector()
        for key, (_, low, high) in DARK_NUMBERS.items():
            unit = "" if key == "dark_level" else "min"
            schema[vol.Required(key, default=current[key])] = _number(low, high, unit)
        return self.async_show_form(step_id="dark", data_schema=vol.Schema(schema))
