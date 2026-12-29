"""The master enable switch for the surplus controller."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import STATE_ON, EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity

from .const import SIGNAL_UPDATE
from .coordinator import SurplusController
from .entity import SurplusEntity

DESCRIPTION = SwitchEntityDescription(
    key="enabled",
    translation_key="enabled",
    icon="mdi:solar-power",
)
AUTO_START_DESCRIPTION = SwitchEntityDescription(
    key="auto_start",
    translation_key="auto_start",
    icon="mdi:battery-charging-high",
    entity_category=EntityCategory.CONFIG,
)
SCHEDULE_DESCRIPTION = SwitchEntityDescription(
    key="schedule",
    translation_key="schedule",
    icon="mdi:clock-outline",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: object,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the switches."""
    controller: SurplusController = entry.runtime_data  # type: ignore[attr-defined]
    async_add_entities(
        [
            SurplusEnableSwitch(controller, DESCRIPTION),
            SurplusAutoStartSwitch(controller, AUTO_START_DESCRIPTION),
            SurplusScheduleSwitch(controller, SCHEDULE_DESCRIPTION),
        ]
    )


@dataclass
class _EnableExtraData(ExtraStoredData):
    """Controller state that must survive a restart but isn't the switch state."""

    paused: bool
    paused_stop: str | None
    release_pending: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "paused": self.paused,
            "paused_stop": self.paused_stop,
            "release_pending": self.release_pending,
        }


class SurplusEnableSwitch(SurplusEntity, RestoreEntity, SwitchEntity):
    """Turns the surplus diversion on/off; the controller can turn it off itself."""

    @property
    def is_on(self) -> bool:
        return self.controller.enabled

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        """Persist the controller's pause flag alongside the switch state.

        This is RestoreEntity data: Home Assistant snapshots it periodically
        (every 15 minutes) and on a clean shutdown, not on every ownership
        change. An *unclean* crash in the window between a stop-switch toggle and
        the next snapshot can restore stale ownership, so SOC recovery could
        release a stop the user has since set (or, as before this feature, leave
        an engaged stop stuck). Guarding that window needs a durable awaited
        store on every acquire/release; it is a known limitation, not handled
        here.
        """
        return _EnableExtraData(
            paused=self.controller.paused,
            paused_stop=self.controller.paused_stop,
            release_pending=self.controller.release_pending,
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.controller.set_enabled(True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.controller.set_enabled(False)
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self.controller.restore_enabled(last.state == STATE_ON)
        if (extra := await self.async_get_last_extra_data()) is not None:
            data = extra.as_dict()
            self.controller.restore_paused(
                bool(data.get("paused")),
                data.get("paused_stop"),
                bool(data.get("release_pending")),
            )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{SIGNAL_UPDATE}_{self.controller.entry.entry_id}",
                self._updated,
            )
        )

    @callback
    def _updated(self) -> None:
        self.async_write_ha_state()


class SurplusAutoStartSwitch(SurplusEntity, RestoreEntity, SwitchEntity):
    """Optional: auto-turn-on the diversion once the PV battery reaches a SOC."""

    @property
    def is_on(self) -> bool:
        return self.controller.auto_start

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.controller.set_auto_start(True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.controller.set_auto_start(False)
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self.controller.restore_auto_start(last.state == STATE_ON)


class SurplusScheduleSwitch(SurplusEntity, RestoreEntity, SwitchEntity):
    """Optional: restrict the diversion to an allowed time window (off = 24/7)."""

    @property
    def is_on(self) -> bool:
        return self.controller.schedule_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.controller.set_schedule_enabled(True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.controller.set_schedule_enabled(False)
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self.controller.restore_schedule_enabled(last.state == STATE_ON)
