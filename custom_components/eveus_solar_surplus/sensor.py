"""Status sensor reflecting what the controller is doing."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_BATTERY_POWER,
    CONF_BATTERY_POWER_SIGN,
    CONF_BATTERY_SOC,
    CONF_EVEUS_CURRENT,
    CONF_EVEUS_STATE,
    CONF_GRID,
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    SIGNAL_UPDATE,
    STATUSES,
)
from .coordinator import EveusSurplusController
from .entity import EveusEntity

DESCRIPTION = SensorEntityDescription(
    key="status",
    translation_key="status",
    device_class=SensorDeviceClass.ENUM,
    icon="mdi:information-outline",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: object,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the status sensor."""
    controller: EveusSurplusController = entry.runtime_data  # type: ignore[attr-defined]
    async_add_entities([EveusStatusSensor(controller, DESCRIPTION)])


class EveusStatusSensor(EveusEntity, SensorEntity):
    """Enum sensor: active / balanced / waiting_sun / no_car / paused_soc / …."""

    _attr_options = STATUSES

    @property
    def native_value(self) -> str:
        return self.controller.status

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Expose the configured source entities so the card can display them."""
        conf = self.controller.conf
        return {
            "battery_power_entity": conf(CONF_BATTERY_POWER),
            "battery_power_sign": conf(CONF_BATTERY_POWER_SIGN),
            "battery_soc_entity": conf(CONF_BATTERY_SOC),
            "pv_power_entity": conf(CONF_PV_POWER),
            "phase_power_entity": conf(CONF_PHASE_POWER),
            "grid_entity": conf(CONF_GRID),
            "eveus_current_entity": conf(CONF_EVEUS_CURRENT),
            "eveus_state_entity": conf(CONF_EVEUS_STATE),
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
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
