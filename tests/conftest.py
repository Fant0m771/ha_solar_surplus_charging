"""Shared test fixtures."""

import pytest

from custom_components.eveus_solar_surplus.const import (
    CONF_BATTERY_POWER,
    CONF_BATTERY_POWER_SIGN,
    CONF_BATTERY_SOC,
    CONF_EVEUS_CURRENT,
    CONF_EVEUS_STATE,
    CONF_EVEUS_STOP,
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
    CONF_EVEUS_CURRENT: "number.eveus_current",
    CONF_EVEUS_STATE: "sensor.eveus_state",
    CONF_EVEUS_STOP: "switch.eveus_stop",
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
        "number.eveus_current", current, {"min": 6, "max": 32, "step": 1}
    )
    hass.states.async_set("sensor.eveus_state", state)
    hass.states.async_set("switch.eveus_stop", stop)
