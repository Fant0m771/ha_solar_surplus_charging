"""Solar Surplus Charging charging controller for Home Assistant."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .card import async_ensure_resource, async_register_card, async_remove_resource
from .const import DOMAIN
from .coordinator import _UNLOAD_DRAIN_TIMEOUT, SurplusController

_LOGGER = logging.getLogger(__name__)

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
    disabling = entry.disabled_by is not None
    # Quiesce before the platforms unload, so an in-flight tick has resolved the
    # pause state before the restore snapshot is taken. If we hold the charger
    # paused, don't leave it stopped when the integration goes away for good: on
    # disable, aclose releases the held stop under its drained lock (so it can't
    # race a tick mid turn_on).
    await controller.aclose(release_stop=disabling)
    # Stash the switch whenever a pause is still held after the drain — a reload,
    # a remove, or a disable whose bounded release timed out or failed. A
    # successful release clears the pause, so only an unreleased switch is
    # stashed; async_remove_entry releases it, and a re-enable (async_setup_entry)
    # drops the stash.
    if controller.paused_stop is not None:
        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = controller.paused_stop
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: SurplusConfigEntry) -> None:
    """Release a held stop switch, then remove the card resource if last."""
    held = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    try:
        if held is not None:
            # The integration is gone but the charger's stop switch remains;
            # release the one we had engaged so the car isn't left blocked.
            # Time-bound and best-effort: the entry is gone (no retry), so a
            # switch that never answers must not hang the hook or skip cleanup.
            state = hass.states.get(held)
            if state is not None and str(state.state).lower() == "on":
                try:
                    await asyncio.wait_for(
                        hass.services.async_call(
                            "switch", "turn_off", {"entity_id": held}, blocking=True
                        ),
                        _UNLOAD_DRAIN_TIMEOUT,
                    )
                    # blocking=True waits for the call, not for the switch to go
                    # off, so confirm the state like _release_pause() does.
                    after = hass.states.get(held)
                    if after is None or str(after.state).lower() != "off":
                        raise HomeAssistantError(f"{held} did not confirm off")
                except Exception:  # noqa: BLE001 - best-effort release on remove
                    # The entry is gone, so there is no tick to retry on: tell the
                    # user which switch is still engaged so they can release it.
                    _LOGGER.warning("Could not release stop switch %s on remove", held)
                    persistent_notification.async_create(
                        hass,
                        f"Could not release the charger pause/stop switch {held} "
                        "while removing Solar Surplus Charging. The car may stay "
                        "blocked — turn that switch off manually.",
                        title="Solar Surplus Charging",
                        notification_id=f"{DOMAIN}_{entry.entry_id}_remove_release",
                    )
    finally:
        # Always drop the card resource when the last instance goes, even if the
        # release raised (HA logs that error and won't retry the hook).
        others = hass.config_entries.async_entries(DOMAIN)
        if not any(other.entry_id != entry.entry_id for other in others):
            await async_remove_resource(hass)
