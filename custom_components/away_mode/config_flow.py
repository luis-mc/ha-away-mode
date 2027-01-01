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
    CONF_LIGHTS,
    CONF_SEED,
    CONF_SWITCH_LIGHTS,
    DOMAIN,
    SUBENTRY_BLIND,
    SUBENTRY_LIGHT,
)
from .planner import Blind, Light
from .settings import NUMBERS, PAIRS, TIMES, defaults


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


# The settings of one device: name -> (lowest, highest, unit).
LIGHT_FIELDS = {
    "on_from": (-120, 240, "min"),
    "on_to": (-120, 240, "min"),
    "evening_skip": (0, 100, "%"),
    "off_from": (0, 120, "min"),
    "off_to": (0, 120, "min"),
    "morning_skip": (0, 100, "%"),
}
BLIND_FIELDS = {"max_position": (10, 100, "%")}
KINDS = {
    SUBENTRY_LIGHT: (Light, LIGHT_FIELDS, ["light", "switch"]),
    SUBENTRY_BLIND: (Blind, BLIND_FIELDS, "cover"),
}


def _name(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    return state.name if state else entity_id


def _device(hass: HomeAssistant, kind: str, entity_id: str) -> ConfigSubentryData:
    """A device with the default settings."""
    model, fields, _ = KINDS[kind]
    item = model(entity_id)
    return ConfigSubentryData(
        data={"entity_id": entity_id} | {key: getattr(item, key) for key in fields},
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
            lights = [*user_input[CONF_SWITCH_LIGHTS], *user_input[CONF_LIGHTS]]
            return self.async_create_entry(
                title="Away Mode",
                data={CONF_SEED: random.randrange(1_000_000)},
                options=defaults(),
                subentries=[_device(self.hass, SUBENTRY_LIGHT, e) for e in lights]
                + [_device(self.hass, SUBENTRY_BLIND, e) for e in user_input[CONF_BLINDS]],
            )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_LIGHTS, default=[]): _pick("light", True),
                    vol.Optional(CONF_SWITCH_LIGHTS, default=[]): _pick("switch", True),
                    vol.Optional(CONF_BLINDS, default=[]): _pick("cover", True),
                }
            ),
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
            schema[vol.Required(key, default=current[key])] = _number(*limits)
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
        item = model("")
        return self.async_show_form(
            step_id="user",
            data_schema=self._schema({k: getattr(item, k) for k in fields}, True),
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
    """Bedtimes, getting up, holidays and the margins."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = defaults() | dict(self.config_entry.options)
        schema: dict[Any, Any] = {
            vol.Required(key, default=current[key]): selector.TimeSelector() for key in TIMES
        }
        for key in (*PAIRS, *NUMBERS):
            schema[vol.Required(key, default=current[key])] = _number(0, 120, "min")
        schema[vol.Optional("holidays", default=current["holidays"])] = str
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema))
