"""Config flow and the charger-adapter resolver."""

from types import SimpleNamespace

from homeassistant.const import CONF_NAME
from homeassistant.data_entry_flow import FlowResultType

from custom_components.solar_surplus_charging import chargers
from custom_components.solar_surplus_charging.chargers import (
    charger_type_options,
    resolve_from_device,
)
from custom_components.solar_surplus_charging.const import (
    CHARGER_TYPE_CUSTOM,
    CONF_BATTERY_POWER,
    CONF_BATTERY_POWER_SIGN,
    CONF_BATTERY_SOC,
    CONF_CHARGER_CONNECTED,
    CONF_CHARGER_CURRENT,
    CONF_CHARGER_CURRENT_READOUT,
    CONF_CHARGER_STATE,
    CONF_CHARGER_STOP,
    CONF_CHARGER_TYPE,
    CONF_CHARGING_VALUE,
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    DOMAIN,
    SIGN_DISCHARGE_POSITIVE,
)

from .conftest import set_sources


async def test_custom_flow_two_steps(hass):
    set_sources(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_NAME: "Garage",
            CONF_BATTERY_POWER: "sensor.battery_power",
            CONF_BATTERY_POWER_SIGN: SIGN_DISCHARGE_POSITIVE,
            CONF_BATTERY_SOC: "sensor.battery_soc",
            CONF_PV_POWER: "sensor.pv_power",
            CONF_PHASE_POWER: "sensor.phase_power",
            CONF_CHARGER_TYPE: CHARGER_TYPE_CUSTOM,
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "charger"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_CHARGER_CURRENT: "number.charger_current",
            CONF_CHARGER_STATE: "sensor.charger_state",
            CONF_CHARGING_VALUE: "charging",
            CONF_CHARGER_STOP: "switch.charger_stop",
        },
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["title"] == "Garage"
    assert result["data"][CONF_BATTERY_POWER] == "sensor.battery_power"
    assert result["data"][CONF_CHARGER_CURRENT] == "number.charger_current"
    assert result["data"][CONF_CHARGER_TYPE] == CHARGER_TYPE_CUSTOM
    assert CONF_NAME not in result["data"]


def test_charger_type_options_has_eveus_and_custom():
    opts = charger_type_options()
    assert "eveus" in opts
    assert opts[-1] == CHARGER_TYPE_CUSTOM


def test_resolve_eveus_from_device(monkeypatch):
    entries = [
        SimpleNamespace(entity_id="number.eveus_ev_charger_charging_current"),
        SimpleNamespace(entity_id="sensor.eveus_ev_charger_state"),
        SimpleNamespace(entity_id="switch.eveus_ev_charger_stop_charging"),
        SimpleNamespace(entity_id="sensor.eveus_ev_charger_power"),
        SimpleNamespace(entity_id="sensor.eveus_ev_charger_current"),
        SimpleNamespace(entity_id="sensor.eveus_ev_charger_current_set"),
        SimpleNamespace(entity_id="sensor.eveus_ev_charger_session_energy"),
        SimpleNamespace(entity_id="sensor.eveus_ev_charger_session_time"),
        SimpleNamespace(entity_id="binary_sensor.eveus_ev_charger_car_connected"),
    ]
    monkeypatch.setattr(chargers.er, "async_get", lambda hass: object())
    monkeypatch.setattr(
        chargers.er, "async_entries_for_device", lambda reg, dev, **kw: entries
    )

    out = resolve_from_device(None, "dev123", "eveus")
    assert out[CONF_CHARGER_CURRENT] == "number.eveus_ev_charger_charging_current"
    assert out[CONF_CHARGER_STATE] == "sensor.eveus_ev_charger_state"
    assert out[CONF_CHARGER_STOP] == "switch.eveus_ev_charger_stop_charging"
    # actual-current readout excludes the "_current_set" entity
    assert out[CONF_CHARGER_CURRENT_READOUT] == "sensor.eveus_ev_charger_current"
    assert out[CONF_CHARGER_CONNECTED] == "binary_sensor.eveus_ev_charger_car_connected"
