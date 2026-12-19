"""Shared test fixtures."""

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
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    SIGN_DISCHARGE_POSITIVE,
)

ENTRY_DATA = {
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
