"""Base entity: shared identity and device for one controller instance."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription
from homeassistant.loader import async_get_loaded_integration

from .const import DOMAIN, MANUFACTURER, MODEL
from .coordinator import EveusSurplusController


class EveusEntity(Entity):
    """All entities of one instance share a device and a stable unique_id."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        controller: EveusSurplusController,
        description: EntityDescription,
    ) -> None:
        super().__init__()
        self.controller = controller
        self.entity_description = description
        entry = controller.entry
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=str(
                async_get_loaded_integration(controller.hass, DOMAIN).version
            ),
        )
