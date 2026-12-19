"""Config and options flow for the Solar Surplus Charging controller.

Two steps: pick the inverter sensors and the charger *type*, then either pick the
charger's device (a known preset auto-resolves its entities) or map the generic
charger entities by hand (``custom``).
"""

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

from .chargers import CHARGER_TYPES, charger_type_options, resolve_from_device
from .const import (
    CHARGER_TYPE_CUSTOM,
    CHARGING_STATE,
    CONF_BATTERY_POWER,
    CONF_BATTERY_POWER_SIGN,
    CONF_BATTERY_SOC,
    CONF_CHARGER_CONNECTED,
    CONF_CHARGER_CURRENT,
    CONF_CHARGER_CURRENT_READOUT,
    CONF_CHARGER_DEVICE,
    CONF_CHARGER_POWER,
    CONF_CHARGER_SESSION_ENERGY,
    CONF_CHARGER_SESSION_TIME,
    CONF_CHARGER_STATE,
    CONF_CHARGER_STOP,
    CONF_CHARGER_TYPE,
    CONF_CHARGING_VALUE,
    CONF_GRID,
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    DOMAIN,
    SIGN_DISCHARGE_POSITIVE,
    SIGNS,
)

DEFAULT_NAME = "Solar Surplus Charging"

# Optional charger readout entities mapped by hand in "custom" mode.
_OPTIONAL_READOUTS = (
    (CONF_CHARGER_POWER, "sensor"),
    (CONF_CHARGER_CURRENT_READOUT, "sensor"),
    (CONF_CHARGER_SESSION_ENERGY, "sensor"),
    (CONF_CHARGER_SESSION_TIME, "sensor"),
    (CONF_CHARGER_CONNECTED, "binary_sensor"),
)


def _entity(domain: str | list[str]) -> selector.EntitySelector:
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=domain))


def _base_schema() -> vol.Schema:
    """Inverter sensors + charger-type choice (shared by config and options)."""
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
            vol.Required(
                CONF_CHARGER_TYPE, default=next(iter(CHARGER_TYPES))
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=charger_type_options(),
                    translation_key="charger_type",
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
        }
    )


def _preset_schema(type_key: str) -> vol.Schema:
    """A single device pick; the preset resolves the entities."""
    return vol.Schema(
        {
            vol.Required(CONF_CHARGER_DEVICE): selector.DeviceSelector(
                selector.DeviceSelectorConfig(integration=type_key)
            )
        }
    )


def _custom_schema() -> vol.Schema:
    """Map the generic charger entities by hand."""
    schema: dict[Any, Any] = {
        vol.Required(CONF_CHARGER_CURRENT): _entity("number"),
        vol.Required(CONF_CHARGER_STATE): _entity(["sensor", "binary_sensor"]),
        vol.Required(CONF_CHARGING_VALUE, default=CHARGING_STATE): str,
        vol.Optional(CONF_CHARGER_STOP): _entity("switch"),
    }
    for key, dom in _OPTIONAL_READOUTS:
        schema[vol.Optional(key)] = _entity(dom)
    return vol.Schema(schema)


def _finalize(
    data: dict[str, Any], hass: Any, user_input: dict[str, Any]
) -> dict[str, Any] | None:
    """Merge the charger step into ``data``; None if a preset can't resolve."""
    type_key = str(data.get(CONF_CHARGER_TYPE) or "")
    if type_key != CHARGER_TYPE_CUSTOM:
        device_id = user_input[CONF_CHARGER_DEVICE]
        resolved = resolve_from_device(hass, device_id, type_key)
        if CONF_CHARGER_CURRENT not in resolved:
            return None
        data[CONF_CHARGER_DEVICE] = device_id
        data[CONF_CHARGING_VALUE] = CHARGER_TYPES[type_key].charging_value
        data.update(resolved)
    else:
        data.update(user_input)
    return data


class SurplusConfigFlow(ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    """Create one controller instance."""

    VERSION = 1

    def __init__(self) -> None:
        self._base: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._base = user_input
            return await self.async_step_charger()
        schema = vol.Schema(
            {vol.Required(CONF_NAME, default=DEFAULT_NAME): str}
        ).extend(_base_schema().schema)
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_charger(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        type_key = str(self._base.get(CONF_CHARGER_TYPE) or "")
        custom = type_key == CHARGER_TYPE_CUSTOM
        if user_input is not None:
            data = dict(self._base)
            name = data.pop(CONF_NAME, None) or DEFAULT_NAME
            merged = _finalize(data, self.hass, user_input)
            if merged is None:
                return self.async_show_form(
                    step_id="charger",
                    data_schema=_preset_schema(type_key),
                    errors={"base": "charger_not_resolved"},
                )
            return self.async_create_entry(title=name, data=merged)
        schema = _custom_schema() if custom else _preset_schema(type_key)
        return self.async_show_form(step_id="charger", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: object) -> OptionsFlow:
        return SurplusOptionsFlow()


class SurplusOptionsFlow(OptionsFlow):
    """Reconfigure the inverter sensors and the charger mapping."""

    def __init__(self) -> None:
        self._base: dict[str, Any] = {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._base = user_input
            return await self.async_step_charger()
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _base_schema(), self.config_entry.data
            ),
        )

    async def async_step_charger(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        type_key = str(self._base.get(CONF_CHARGER_TYPE) or "")
        custom = type_key == CHARGER_TYPE_CUSTOM
        if user_input is not None:
            data = {k: v for k, v in self.config_entry.data.items() if k == CONF_NAME}
            data.update(self._base)
            merged = _finalize(data, self.hass, user_input)
            if merged is None:
                return self.async_show_form(
                    step_id="charger",
                    data_schema=_preset_schema(type_key),
                    errors={"base": "charger_not_resolved"},
                )
            self.hass.config_entries.async_update_entry(self.config_entry, data=merged)
            return self.async_create_entry(title="", data={})
        schema = _custom_schema() if custom else _preset_schema(type_key)
        return self.async_show_form(
            step_id="charger",
            data_schema=self.add_suggested_values_to_schema(
                schema, self.config_entry.data
            ),
        )
