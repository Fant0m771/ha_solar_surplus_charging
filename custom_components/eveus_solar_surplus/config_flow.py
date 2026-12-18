"""Config and options flow for the Eveus Solar Surplus controller."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_BATTERY_POWER,
    CONF_BATTERY_POWER_SIGN,
    CONF_BATTERY_SOC,
    CONF_EVEUS_CURRENT,
    CONF_EVEUS_STATE,
    CONF_EVEUS_STOP,
    CONF_GRID,
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    DOMAIN,
    SIGN_DISCHARGE_POSITIVE,
    SIGNS,
)

DEFAULT_NAME = "Eveus Solar Surplus"


def _entity(domain: str) -> selector.EntitySelector:
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=domain))


def _entity_schema() -> vol.Schema:
    """The sensor/charger mapping, shared by the config and options flows."""
    return vol.Schema(
        {
            vol.Required(CONF_BATTERY_POWER): _entity("sensor"),
            vol.Required(
                CONF_BATTERY_POWER_SIGN, default=SIGN_DISCHARGE_POSITIVE
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=SIGNS,
                    translation_key="battery_power_sign",
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(CONF_BATTERY_SOC): _entity("sensor"),
            vol.Required(CONF_PV_POWER): _entity("sensor"),
            vol.Optional(CONF_GRID): _entity("binary_sensor"),
            vol.Optional(CONF_PHASE_POWER): _entity("sensor"),
            vol.Required(CONF_EVEUS_CURRENT): _entity("number"),
            vol.Required(CONF_EVEUS_STATE): _entity("sensor"),
            vol.Optional(CONF_EVEUS_STOP): _entity("switch"),
        }
    )


class EveusConfigFlow(ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    """Create one controller instance."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            name = user_input.pop(CONF_NAME, None) or DEFAULT_NAME
            return self.async_create_entry(title=name, data=user_input)
        schema = vol.Schema(
            {vol.Required(CONF_NAME, default=DEFAULT_NAME): str}
        ).extend(_entity_schema().schema)
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: object) -> OptionsFlow:
        return EveusOptionsFlow()


class EveusOptionsFlow(OptionsFlow):
    """Change the configured entities of an existing instance."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self.hass.config_entries.async_update_entry(
                self.config_entry,
                data={**self.config_entry.data, **user_input},
            )
            return self.async_create_entry(title="", data={})
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _entity_schema(), self.config_entry.data
            ),
        )
