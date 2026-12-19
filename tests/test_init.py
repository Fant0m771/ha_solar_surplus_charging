"""Setup, created entities, and an end-to-end controller tick."""

from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.solar_surplus_charging.const import DOMAIN, Status

from .conftest import ENTRY_DATA, set_sources

EXPECTED_KEYS = {
    "enabled",
    "mode",
    "status",
    "deadband",
    "min_soc",
    "soc_start",
    "max_current",
    "pv_threshold",
    "phase_limit",
    "step_max",
}


async def _setup(hass, **sources):
    set_sources(hass, **sources)
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, title="Test")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_entities_created_with_defaults(hass):
    entry = await _setup(hass)
    reg = er.async_get(hass)
    keys = {
        e.unique_id.removeprefix(f"{entry.entry_id}_")
        for e in er.async_entries_for_config_entry(reg, entry.entry_id)
    }
    assert EXPECTED_KEYS <= keys

    controller = entry.runtime_data
    assert controller.enabled is False
    assert controller.status == Status.DISABLED.value
    assert controller.values["deadband"] == 500.0
    assert controller.values["soc_start"] == 95.0


async def test_controller_reduces_current_on_discharge(hass):
    entry = await _setup(hass, battery_power="1500", current="16", battery_soc="90")
    calls = async_mock_service(hass, "number", "set_value")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "balance"

    await controller._run()

    assert calls, "expected a charging-current write"
    assert calls[0].data["value"] == 13  # 16 - min(3, ceil(1000/230))
    assert controller.status == Status.ACTIVE.value


async def test_unload(hass):
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
