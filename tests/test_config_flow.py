"""Config flow and the adapter resolvers."""

from types import SimpleNamespace

from homeassistant.const import CONF_NAME
from homeassistant.data_entry_flow import FlowResultType

from custom_components.solar_surplus_charging import chargers, inverters
from custom_components.solar_surplus_charging.chargers import (
    charger_type_options,
    resolve_from_device,
)
from custom_components.solar_surplus_charging.config_flow import _finalize_inverter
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
    CONF_GRID,
    CONF_INVERTER_DEVICE,
    CONF_INVERTER_FAULT,
    CONF_INVERTER_TYPE,
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    DOMAIN,
    INVERTER_TYPE_CUSTOM,
    SIGN_DISCHARGE_POSITIVE,
)

from .conftest import set_sources


async def test_custom_flow_three_steps(hass):
    set_sources(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"

    # step 1: types
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_NAME: "Garage",
            CONF_INVERTER_TYPE: INVERTER_TYPE_CUSTOM,
            CONF_CHARGER_TYPE: CHARGER_TYPE_CUSTOM,
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "inverter"

    # step 2: inverter sensors (custom)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_BATTERY_POWER: "sensor.battery_power",
            CONF_BATTERY_POWER_SIGN: SIGN_DISCHARGE_POSITIVE,
            CONF_BATTERY_SOC: "sensor.battery_soc",
            CONF_PV_POWER: "sensor.pv_power",
            CONF_PHASE_POWER: "sensor.phase_power",
        },
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "charger"

    # step 3: charger entities (custom)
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
    assert result["data"][CONF_INVERTER_TYPE] == INVERTER_TYPE_CUSTOM
    assert CONF_NAME not in result["data"]


def test_charger_type_options_has_eveus_and_custom():
    opts = charger_type_options()
    assert "eveus" in opts
    assert opts[-1] == CHARGER_TYPE_CUSTOM


def test_inverter_type_options_has_solarman_and_custom():
    opts = inverters.inverter_type_options()
    assert "solarman" in opts
    assert opts[-1] == INVERTER_TYPE_CUSTOM


def test_resolve_solarman_single_phase(monkeypatch):
    entries = [
        SimpleNamespace(entity_id="sensor.deye_15k_battery_power"),
        SimpleNamespace(entity_id="sensor.deye_15k_battery"),
        SimpleNamespace(entity_id="sensor.deye_15k_pv_power"),
        SimpleNamespace(entity_id="binary_sensor.deye_15k_grid"),
        SimpleNamespace(entity_id="sensor.deye_15k_load_power"),
        SimpleNamespace(entity_id="sensor.deye_15k_device_fault"),
    ]
    monkeypatch.setattr(inverters.er, "async_get", lambda hass: object())
    monkeypatch.setattr(
        inverters.er, "async_entries_for_device", lambda reg, dev, **kw: entries
    )
    out = inverters.resolve_from_device(None, "dev", "solarman")
    assert out[CONF_BATTERY_POWER] == "sensor.deye_15k_battery_power"
    assert out[CONF_BATTERY_SOC] == "sensor.deye_15k_battery"
    assert out[CONF_PV_POWER] == "sensor.deye_15k_pv_power"
    assert out[CONF_GRID] == "binary_sensor.deye_15k_grid"
    assert out[CONF_BATTERY_POWER_SIGN] == SIGN_DISCHARGE_POSITIVE
    # single-phase: phase power auto-resolved to the load-power sensor
    assert out[CONF_PHASE_POWER] == "sensor.deye_15k_load_power"
    # optional inverter fault sensor auto-resolved too
    assert out[CONF_INVERTER_FAULT] == "sensor.deye_15k_device_fault"


def test_resolve_solarman_without_fault_sensor(monkeypatch):
    # No device_fault sensor on the device → the key is simply absent (optional).
    entries = [
        SimpleNamespace(entity_id="sensor.deye_15k_battery_power"),
        SimpleNamespace(entity_id="sensor.deye_15k_battery"),
        SimpleNamespace(entity_id="sensor.deye_15k_pv_power"),
    ]
    monkeypatch.setattr(inverters.er, "async_get", lambda hass: object())
    monkeypatch.setattr(
        inverters.er, "async_entries_for_device", lambda reg, dev, **kw: entries
    )
    out = inverters.resolve_from_device(None, "dev", "solarman")
    assert CONF_INVERTER_FAULT not in out


def test_preset_finalizer_keeps_manual_fault_override(monkeypatch):
    # A manual fault-sensor pick in the preset step overrides the auto-resolved one.
    monkeypatch.setattr(
        inverters,
        "resolve_from_device",
        lambda hass, dev, key: {
            CONF_BATTERY_POWER: "sensor.bp",
            CONF_BATTERY_SOC: "sensor.soc",
            CONF_PV_POWER: "sensor.pv",
            CONF_INVERTER_FAULT: "sensor.auto_fault",
            CONF_BATTERY_POWER_SIGN: SIGN_DISCHARGE_POSITIVE,
        },
    )
    out = _finalize_inverter(
        "solarman",
        None,
        {CONF_INVERTER_DEVICE: "dev", CONF_INVERTER_FAULT: "sensor.manual_fault"},
    )
    assert out is not None
    assert out[CONF_INVERTER_FAULT] == "sensor.manual_fault"


def test_resolve_solarman_three_phase_skips_phase(monkeypatch):
    entries = [
        SimpleNamespace(entity_id="sensor.deye_15k_battery_power"),
        SimpleNamespace(entity_id="sensor.deye_15k_battery"),
        SimpleNamespace(entity_id="sensor.deye_15k_pv_power"),
        SimpleNamespace(entity_id="binary_sensor.deye_15k_grid"),
        SimpleNamespace(entity_id="sensor.deye_15k_load_power"),
        SimpleNamespace(entity_id="sensor.deye_15k_load_ups_l2_power"),
    ]
    monkeypatch.setattr(inverters.er, "async_get", lambda hass: object())
    monkeypatch.setattr(
        inverters.er, "async_entries_for_device", lambda reg, dev, **kw: entries
    )
    out = inverters.resolve_from_device(None, "dev", "solarman")
    assert out[CONF_BATTERY_POWER] == "sensor.deye_15k_battery_power"
    # three-phase: phase power is left to the user, not auto-resolved
    assert CONF_PHASE_POWER not in out


def test_preset_finalizer_requires_mandatory_sensors(monkeypatch):
    # A preset that resolves battery power + PV but not SOC must not save a
    # half-mapping (missing SOC would silently skip the controller's SOC gates).
    monkeypatch.setattr(
        inverters,
        "resolve_from_device",
        lambda hass, dev, key: {
            CONF_BATTERY_POWER: "sensor.bp",
            CONF_PV_POWER: "sensor.pv",
            CONF_BATTERY_POWER_SIGN: SIGN_DISCHARGE_POSITIVE,
        },
    )
    assert _finalize_inverter("solarman", None, {CONF_INVERTER_DEVICE: "dev"}) is None

    # All three mandatory sensors present → accepted.
    monkeypatch.setattr(
        inverters,
        "resolve_from_device",
        lambda hass, dev, key: {
            CONF_BATTERY_POWER: "sensor.bp",
            CONF_BATTERY_SOC: "sensor.soc",
            CONF_PV_POWER: "sensor.pv",
            CONF_BATTERY_POWER_SIGN: SIGN_DISCHARGE_POSITIVE,
        },
    )
    out = _finalize_inverter("solarman", None, {CONF_INVERTER_DEVICE: "dev"})
    assert out is not None
    assert out[CONF_BATTERY_SOC] == "sensor.soc"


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
