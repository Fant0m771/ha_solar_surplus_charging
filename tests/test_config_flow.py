"""Config and options flow."""

from homeassistant.const import CONF_NAME
from homeassistant.data_entry_flow import FlowResultType

from custom_components.eveus_solar_surplus.const import (
    CONF_BATTERY_POWER,
    CONF_EVEUS_CURRENT,
    DOMAIN,
)

from .conftest import ENTRY_DATA, set_sources


async def test_user_flow_creates_entry(hass):
    set_sources(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "Garage", **ENTRY_DATA}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["title"] == "Garage"
    assert result["data"][CONF_BATTERY_POWER] == "sensor.battery_power"
    assert result["data"][CONF_EVEUS_CURRENT] == "number.eveus_current"
    assert CONF_NAME not in result["data"]
