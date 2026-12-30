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
    # A reload runs unload -> setup: drop any stop stashed for a teardown release
    # so async_remove_entry doesn't release a switch for an entry that came back.
    hass.data.setdefault(DOMAIN, {}).pop(entry.entry_id, None)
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
    controller = entry.runtime_data
    # If we hold the charger paused, don't leave it stopped when the integration
    # goes away for good. A plain reload keeps the pause (it's restored on setup).
    # Disable is detectable here, so release now; a pending remove can't be told
    # from a reload here, so stash the switch for async_remove_entry to release.
    if controller.paused_stop is not None:
        if entry.disabled_by is not None:
            await controller.release_held_stop()
        else:
            hass.data.setdefault(DOMAIN, {})[entry.entry_id] = controller.paused_stop
    # Quiesce the controller before the platforms unload, so an in-flight tick
    # has finished resolving the pause state before the restore snapshot is taken.
    await controller.aclose()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: SurplusConfigEntry) -> None:
    """Release a held stop switch, then remove the card resource if last."""
    held = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if held is not None:
        # The integration is gone but the charger's stop switch remains; release
        # the one we had engaged so the car isn't left blocked.
        state = hass.states.get(held)
        if state is not None and str(state.state).lower() == "on":
            await hass.services.async_call(
                "switch", "turn_off", {"entity_id": held}, blocking=True
            )
    others = hass.config_entries.async_entries(DOMAIN)
    if not any(other.entry_id != entry.entry_id for other in others):
        await async_remove_resource(hass)
