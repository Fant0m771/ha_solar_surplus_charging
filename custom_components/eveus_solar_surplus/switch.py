"""The master enable switch for the surplus controller."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import SIGNAL_UPDATE
from .coordinator import EveusSurplusController
from .entity import EveusEntity

DESCRIPTION = SwitchEntityDescription(
    key="enabled",
    translation_key="enabled",
    icon="mdi:solar-power",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: object,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the enable switch."""
    controller: EveusSurplusController = entry.runtime_data  # type: ignore[attr-defined]
    async_add_entities([EveusEnableSwitch(controller, DESCRIPTION)])


class EveusEnableSwitch(EveusEntity, RestoreEntity, SwitchEntity):
    """Turns the surplus diversion on/off; the controller can turn it off itself."""

    @property
    def is_on(self) -> bool:
        return self.controller.enabled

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
