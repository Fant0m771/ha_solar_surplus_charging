"""Tunable number helpers for the surplus controller."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntityDescription,
    NumberMode,
    RestoreNumber,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import NUMBER_DEFAULTS
from .coordinator import EveusSurplusController
from .entity import EveusEntity

_POWER = {
    "device_class": NumberDeviceClass.POWER,
    "native_unit_of_measurement": UnitOfPower.WATT,
    "mode": NumberMode.BOX,
}
_SOC = {
    "device_class": NumberDeviceClass.BATTERY,
    "native_unit_of_measurement": PERCENTAGE,
    "native_min_value": 10,
    "native_max_value": 100,
    "native_step": 1,
    "mode": NumberMode.SLIDER,
}
_CURRENT = {
    "device_class": NumberDeviceClass.CURRENT,
    "native_unit_of_measurement": UnitOfElectricCurrent.AMPERE,
    "mode": NumberMode.SLIDER,
}

NUMBERS: tuple[NumberEntityDescription, ...] = (
    NumberEntityDescription(
        key="deadband",
        translation_key="deadband",
        native_min_value=0,
        native_max_value=2000,
        native_step=50,
        **_POWER,
    ),
    NumberEntityDescription(key="min_soc", translation_key="min_soc", **_SOC),
    NumberEntityDescription(key="soc_start", translation_key="soc_start", **_SOC),
    NumberEntityDescription(
        key="max_current",
        translation_key="max_current",
        native_min_value=6,
        native_max_value=32,
        native_step=1,
        **_CURRENT,
    ),
    NumberEntityDescription(
        key="pv_threshold",
        translation_key="pv_threshold",
        native_min_value=0,
        native_max_value=3000,
        native_step=50,
        **_POWER,
    ),
    NumberEntityDescription(
        key="phase_limit",
        translation_key="phase_limit",
        native_min_value=3000,
        native_max_value=6000,
        native_step=100,
        **_POWER,
    ),
    NumberEntityDescription(
        key="step_max",
        translation_key="step_max",
        native_min_value=1,
        native_max_value=5,
        native_step=1,
        **_CURRENT,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: object,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the tunable numbers."""
    controller: EveusSurplusController = entry.runtime_data  # type: ignore[attr-defined]
    async_add_entities(EveusNumber(controller, desc) for desc in NUMBERS)


class EveusNumber(EveusEntity, RestoreNumber):
    """A tunable kept on the controller and persisted across restarts."""

    _attr_entity_category = EntityCategory.CONFIG
    entity_description: NumberEntityDescription

    @property
    def native_value(self) -> float:
        return self.controller.values[self.entity_description.key]

    async def async_set_native_value(self, value: float) -> None:
        self.controller.set_value(self.entity_description.key, value)
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        data = await self.async_get_last_number_data()
        if data is not None and data.native_value is not None:
            self.controller.values[self.entity_description.key] = data.native_value
        else:
            self.controller.values[self.entity_description.key] = NUMBER_DEFAULTS[
                self.entity_description.key
            ]
