"""Shared test fixtures."""

import importlib

import pytest

from custom_components.solar_surplus_charging.const import (
    CHARGER_TYPE_CUSTOM,
    CONF_BATTERY_POWER,
    CONF_BATTERY_POWER_SIGN,
    CONF_BATTERY_SOC,
    CONF_CHARGER_CURRENT,
    CONF_CHARGER_STATE,
    CONF_CHARGER_STOP,
    CONF_CHARGER_TYPE,
    CONF_CHARGING_VALUE,
    CONF_INVERTER_TYPE,
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    INVERTER_TYPE_CUSTOM,
    SIGN_DISCHARGE_POSITIVE,
)


def _noop_recover(*_args: object, **_kwargs: object) -> None:
    """No-op stand-in for a removed habluetooth recovery helper."""
    return None


# pytest-homeassistant-custom-component's autouse ``mock_bluetooth_adapters``
# fixture patches ``habluetooth.util.recover_adapter`` (and the
# ``bluetooth_auto_recovery`` one). Current habluetooth no longer exposes that
# attribute, so the patch errors at setup for every test. We don't use
# bluetooth; define the targets so the patch resolves.
for _mod_name in ("habluetooth.util", "bluetooth_auto_recovery"):
    try:
        _mod = importlib.import_module(_mod_name)
    except ImportError:
        continue
    if not hasattr(_mod, "recover_adapter"):
        _mod.recover_adapter = _noop_recover  # type: ignore[attr-defined]

ENTRY_DATA = {
    CONF_INVERTER_TYPE: INVERTER_TYPE_CUSTOM,
    CONF_BATTERY_POWER: "sensor.battery_power",
    CONF_BATTERY_POWER_SIGN: SIGN_DISCHARGE_POSITIVE,
    CONF_BATTERY_SOC: "sensor.battery_soc",
    CONF_PV_POWER: "sensor.pv_power",
    CONF_PHASE_POWER: "sensor.phase_power",
    CONF_CHARGER_TYPE: CHARGER_TYPE_CUSTOM,
    CONF_CHARGER_CURRENT: "number.charger_current",
    CONF_CHARGER_STATE: "sensor.charger_state",
    CONF_CHARGER_STOP: "switch.charger_stop",
    CONF_CHARGING_VALUE: "charging",
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow loading the integration from this repository."""
    yield


def set_sources(
    hass,
    *,
    battery_power="0",
    battery_soc="90",
    pv="1000",
    phase="3000",
    current="16",
    state="Charging",
    stop="off",
):
    """Put the source entities into known states for controller tests."""
    hass.states.async_set("sensor.battery_power", battery_power)
    hass.states.async_set("sensor.battery_soc", battery_soc)
    hass.states.async_set("sensor.pv_power", pv)
    hass.states.async_set("sensor.phase_power", phase)
    hass.states.async_set(
        "number.charger_current", current, {"min": 6, "max": 32, "step": 1}
    )
    hass.states.async_set("sensor.charger_state", state)
    hass.states.async_set("switch.charger_stop", stop)
