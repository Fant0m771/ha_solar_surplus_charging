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
    CHARGING_STATE,
    CONF_BATTERY_POWER,
    CONF_BATTERY_POWER_SIGN,
    CONF_BATTERY_SOC,
    CONF_CHARGER_CONNECTED,
    CONF_CHARGER_CURRENT,
    CONF_CHARGER_CURRENT_READOUT,
    CONF_CHARGER_POWER,
    CONF_CHARGER_SESSION_ENERGY,
    CONF_CHARGER_SESSION_TIME,
    CONF_CHARGER_STATE,
    CONF_CHARGING_VALUE,
    CONF_GRID,
    CONF_INVERTER_FAULT,
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    SIGNAL_UPDATE,
    STATUSES,
)
from .coordinator import SurplusController
from .entity import SurplusEntity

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
    controller: SurplusController = entry.runtime_data  # type: ignore[attr-defined]
    async_add_entities([SurplusStatusSensor(controller, DESCRIPTION)])


class SurplusStatusSensor(SurplusEntity, SensorEntity):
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
            "inverter_fault_entity": conf(CONF_INVERTER_FAULT),
            "charger_current_entity": conf(CONF_CHARGER_CURRENT),
            "charger_state_entity": conf(CONF_CHARGER_STATE),
            "charging_value": conf(CONF_CHARGING_VALUE) or CHARGING_STATE,
            "charger_power_entity": conf(CONF_CHARGER_POWER),
            "charger_current_readout_entity": conf(CONF_CHARGER_CURRENT_READOUT),
            "charger_session_energy_entity": conf(CONF_CHARGER_SESSION_ENERGY),
            "charger_session_time_entity": conf(CONF_CHARGER_SESSION_TIME),
            "charger_connected_entity": conf(CONF_CHARGER_CONNECTED),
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
