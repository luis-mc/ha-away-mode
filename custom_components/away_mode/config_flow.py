"""Setup screens: pick what Away Mode may move."""

from __future__ import annotations

import random
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_BLINDS,
    CONF_HOLIDAYS,
    CONF_LIGHTS,
    CONF_SEED,
    CONF_SWITCH_LIGHTS,
    DOMAIN,
)

HOLIDAYS = "12-25,01-01"


def _schema(current: dict[str, Any]) -> vol.Schema:
    def pick(domain: str) -> selector.EntitySelector:
        return selector.EntitySelector(
            selector.EntitySelectorConfig(domain=domain, multiple=True)
        )

    return vol.Schema(
        {
            vol.Optional(CONF_LIGHTS, default=current.get(CONF_LIGHTS, [])): pick("light"),
            vol.Optional(
                CONF_SWITCH_LIGHTS, default=current.get(CONF_SWITCH_LIGHTS, [])
            ): pick("switch"),
            vol.Optional(CONF_BLINDS, default=current.get(CONF_BLINDS, [])): pick("cover"),
            vol.Optional(CONF_HOLIDAYS, default=current.get(CONF_HOLIDAYS, HOLIDAYS)): str,
        }
    )


class AwayModeConfigFlow(ConfigFlow, domain=DOMAIN):
    """One Away Mode per Home Assistant."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title="Away Mode",
                data={CONF_SEED: random.randrange(1_000_000)},
                options=user_input,
            )
        return self.async_show_form(step_id="user", data_schema=_schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return AwayModeOptionsFlow()


class AwayModeOptionsFlow(OptionsFlow):
    """Change the devices later. Anything new stays out until picked."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init", data_schema=_schema(dict(self.config_entry.options))
        )
