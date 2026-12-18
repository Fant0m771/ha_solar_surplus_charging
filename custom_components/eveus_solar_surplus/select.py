"""Mode selector: solar_only / balance / off."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import MODES
from .coordinator import EveusSurplusController
from .entity import EveusEntity

DESCRIPTION = SelectEntityDescription(
    key="mode",
    translation_key="mode",
    icon="mdi:tune-variant",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: object,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the mode selector."""
    controller: EveusSurplusController = entry.runtime_data  # type: ignore[attr-defined]
    async_add_entities([EveusModeSelect(controller, DESCRIPTION)])


class EveusModeSelect(EveusEntity, RestoreEntity, SelectEntity):
    """Chooses how the controller uses surplus."""

    _attr_options = MODES

    @property
    def current_option(self) -> str:
        return self.controller.mode

    async def async_select_option(self, option: str) -> None:
        self.controller.set_mode(option)
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None and (
            last.state in MODES
        ):
            self.controller.mode = last.state
