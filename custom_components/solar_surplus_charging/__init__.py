"""Solar Surplus Charging charging controller for Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .card import async_ensure_resource, async_register_card, async_remove_resource
from .const import DOMAIN
from .coordinator import SurplusController

PLATFORMS = [
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.TIME,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type SurplusConfigEntry = ConfigEntry[SurplusController]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard card so it appears in the card picker."""
    if getattr(hass, "http", None) is None or "frontend" not in hass.config.components:
        return True
    await async_register_card(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SurplusConfigEntry) -> bool:
    """Set up one controller instance."""
    # Again after the integration was removed and added back without a restart.
    await async_ensure_resource(hass)
    controller = SurplusController(hass, entry)
    entry.runtime_data = controller
    # Platforms first: their RestoreEntity hooks populate the controller's
    # tunable values before it starts ticking.
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    controller.start()
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: SurplusConfigEntry) -> None:
    """Reload after the options flow changes the configured entities."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: SurplusConfigEntry) -> bool:
    """Unload one controller instance."""
    # Quiesce the controller before the platforms unload, so an in-flight tick
    # has finished resolving the pause state before the restore snapshot is taken.
    await entry.runtime_data.aclose()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: SurplusConfigEntry) -> None:
    """Remove the card resource once the last instance is gone."""
    others = hass.config_entries.async_entries(DOMAIN)
    if not any(other.entry_id != entry.entry_id for other in others):
        await async_remove_resource(hass)
