"""Config and options flow for the Solar Surplus Charging controller.

Three steps: choose the inverter and charger *types*, then map each — a known
preset auto-resolves its entities from one device pick, or ``custom`` maps them by
hand.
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

from . import inverters
from .chargers import (
    CHARGER_TYPES,
    charger_type_options,
)
from .chargers import (
    resolve_from_device as resolve_charger,
)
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
    CONF_INVERTER_DEVICE,
    CONF_INVERTER_FAULT,
    CONF_INVERTER_TYPE,
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    DOMAIN,
    INVERTER_TYPE_CUSTOM,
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


def _select(options: list[str], tkey: str) -> selector.SelectSelector:
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=options,
            translation_key=tkey,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


# ---- step 1: types ----
def _types_schema() -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_INVERTER_TYPE, default=next(iter(inverters.INVERTER_TYPES))
            ): _select(inverters.inverter_type_options(), "inverter_type"),
            vol.Required(CONF_CHARGER_TYPE, default=next(iter(CHARGER_TYPES))): _select(
                charger_type_options(), "charger_type"
            ),
        }
    )


# ---- step 2: inverter ----
def _inv_preset_schema(type_key: str) -> vol.Schema:
    # Device pick resolves the sensors; the optional phase sensor is for a
    # three-phase inverter (pick the phase the charger is wired to).
    return vol.Schema(
        {
            vol.Required(CONF_INVERTER_DEVICE): selector.DeviceSelector(
                selector.DeviceSelectorConfig(integration=type_key)
            ),
            vol.Optional(CONF_PHASE_POWER): _entity("sensor"),
            vol.Optional(CONF_INVERTER_FAULT): _entity(["sensor", "binary_sensor"]),
        }
    )


def _inv_custom_schema() -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_BATTERY_POWER): _entity("sensor"),
            vol.Required(
                CONF_BATTERY_POWER_SIGN, default=SIGN_DISCHARGE_POSITIVE
            ): _select(SIGNS, "battery_power_sign"),
            vol.Required(CONF_BATTERY_SOC): _entity("sensor"),
            vol.Required(CONF_PV_POWER): _entity("sensor"),
            vol.Optional(CONF_GRID): _entity("binary_sensor"),
            vol.Optional(CONF_PHASE_POWER): _entity("sensor"),
            vol.Optional(CONF_INVERTER_FAULT): _entity(["sensor", "binary_sensor"]),
        }
    )


def _finalize_inverter(
    type_key: str, hass: Any, user_input: dict[str, Any]
) -> dict[str, Any] | None:
    """Return the inverter part of entry data, or None if a preset can't resolve."""
    out: dict[str, Any] = {CONF_INVERTER_TYPE: type_key}
    if type_key != INVERTER_TYPE_CUSTOM:
        device_id = user_input[CONF_INVERTER_DEVICE]
        resolved = inverters.resolve_from_device(hass, device_id, type_key)
        # Battery power, SOC and PV are all mandatory for the control law; grid
        # and phase power stay optional. A preset that resolves only some of them
        # must not save a half-mapping (missing SOC skips the SOC gates, missing
        # PV leaves the controller stuck in WAITING_SUN).
        if not all(
            k in resolved for k in (CONF_BATTERY_POWER, CONF_BATTERY_SOC, CONF_PV_POWER)
        ):
            return None
        out[CONF_INVERTER_DEVICE] = device_id
        out.update(resolved)
        if user_input.get(CONF_PHASE_POWER):  # manual phase override (3-phase)
            out[CONF_PHASE_POWER] = user_input[CONF_PHASE_POWER]
        if user_input.get(CONF_INVERTER_FAULT):  # manual fault-sensor override
            out[CONF_INVERTER_FAULT] = user_input[CONF_INVERTER_FAULT]
    else:
        out.update(user_input)
    return out


# ---- step 3: charger ----
def _preset_schema(type_key: str) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_CHARGER_DEVICE): selector.DeviceSelector(
                selector.DeviceSelectorConfig(integration=type_key)
            )
        }
    )


def _custom_schema() -> vol.Schema:
    schema: dict[Any, Any] = {
        vol.Required(CONF_CHARGER_CURRENT): _entity("number"),
        vol.Required(CONF_CHARGER_STATE): _entity(["sensor", "binary_sensor"]),
        vol.Required(CONF_CHARGING_VALUE, default=CHARGING_STATE): str,
        vol.Optional(CONF_CHARGER_STOP): _entity("switch"),
    }
    for key, dom in _OPTIONAL_READOUTS:
        schema[vol.Optional(key)] = _entity(dom)
    return vol.Schema(schema)


def _finalize_charger(
    type_key: str, hass: Any, user_input: dict[str, Any]
) -> dict[str, Any] | None:
    out: dict[str, Any] = {CONF_CHARGER_TYPE: type_key}
    if type_key != CHARGER_TYPE_CUSTOM:
        device_id = user_input[CONF_CHARGER_DEVICE]
        resolved = resolve_charger(hass, device_id, type_key)
        if CONF_CHARGER_CURRENT not in resolved:
            return None
        out[CONF_CHARGER_DEVICE] = device_id
        out[CONF_CHARGING_VALUE] = CHARGER_TYPES[type_key].charging_value
        out.update(resolved)
    else:
        out.update(user_input)
    return out


class SurplusConfigFlow(ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    """Create one controller instance."""

    VERSION = 1

    def __init__(self) -> None:
        self._base: dict[str, Any] = {}
        self._inv: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._base = user_input
            return await self.async_step_inverter()
        schema = vol.Schema(
            {vol.Required(CONF_NAME, default=DEFAULT_NAME): str}
        ).extend(_types_schema().schema)
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_inverter(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        type_key = str(self._base.get(CONF_INVERTER_TYPE) or "")
        custom = type_key == INVERTER_TYPE_CUSTOM
        if user_input is not None:
            inv = _finalize_inverter(type_key, self.hass, user_input)
            if inv is None:
                return self.async_show_form(
                    step_id="inverter",
                    data_schema=_inv_preset_schema(type_key),
                    errors={"base": "inverter_not_resolved"},
                )
            self._inv = inv
            return await self.async_step_charger()
        schema = _inv_custom_schema() if custom else _inv_preset_schema(type_key)
        return self.async_show_form(step_id="inverter", data_schema=schema)

    async def async_step_charger(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        type_key = str(self._base.get(CONF_CHARGER_TYPE) or "")
        custom = type_key == CHARGER_TYPE_CUSTOM
        if user_input is not None:
            ch = _finalize_charger(type_key, self.hass, user_input)
            if ch is None:
                return self.async_show_form(
                    step_id="charger",
                    data_schema=_preset_schema(type_key),
                    errors={"base": "charger_not_resolved"},
                )
            name = self._base.get(CONF_NAME) or DEFAULT_NAME
            return self.async_create_entry(title=name, data={**self._inv, **ch})
        schema = _custom_schema() if custom else _preset_schema(type_key)
        return self.async_show_form(step_id="charger", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: object) -> OptionsFlow:
        return SurplusOptionsFlow()


class SurplusOptionsFlow(OptionsFlow):
    """Reconfigure the inverter and charger mapping."""

    def __init__(self) -> None:
        self._base: dict[str, Any] = {}
        self._inv: dict[str, Any] = {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._base = user_input
            return await self.async_step_inverter()
        # Entries created before the inverter adapter have no CONF_INVERTER_TYPE;
        # fall back to "custom" so they reopen on their manual sensor mapping
        # instead of the (default) preset device picker. Stored types win.
        suggested = {
            CONF_INVERTER_TYPE: INVERTER_TYPE_CUSTOM,
            **self.config_entry.data,
        }
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(_types_schema(), suggested),
        )

    async def async_step_inverter(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        type_key = str(self._base.get(CONF_INVERTER_TYPE) or "")
        custom = type_key == INVERTER_TYPE_CUSTOM
        if user_input is not None:
            inv = _finalize_inverter(type_key, self.hass, user_input)
            if inv is None:
                return self.async_show_form(
                    step_id="inverter",
                    data_schema=_inv_preset_schema(type_key),
                    errors={"base": "inverter_not_resolved"},
                )
            self._inv = inv
            return await self.async_step_charger()
        schema = _inv_custom_schema() if custom else _inv_preset_schema(type_key)
        return self.async_show_form(
            step_id="inverter",
            data_schema=self.add_suggested_values_to_schema(
                schema, self.config_entry.data
            ),
        )

    async def async_step_charger(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        type_key = str(self._base.get(CONF_CHARGER_TYPE) or "")
        custom = type_key == CHARGER_TYPE_CUSTOM
        if user_input is not None:
            ch = _finalize_charger(type_key, self.hass, user_input)
            if ch is None:
                return self.async_show_form(
                    step_id="charger",
                    data_schema=_preset_schema(type_key),
                    errors={"base": "charger_not_resolved"},
                )
            self.hass.config_entries.async_update_entry(
                self.config_entry, data={**self._inv, **ch}
            )
            return self.async_create_entry(title="", data={})
        schema = _custom_schema() if custom else _preset_schema(type_key)
        return self.async_show_form(
            step_id="charger",
            data_schema=self.add_suggested_values_to_schema(
                schema, self.config_entry.data
            ),
        )
