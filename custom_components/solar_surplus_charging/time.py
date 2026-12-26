"""Time tunables: the allowed-hours window for the surplus diversion."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity, TimeEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import DEFAULT_SCHEDULE_START, DEFAULT_SCHEDULE_STOP
from .coordinator import SurplusController
from .entity import SurplusEntity

TIMES: tuple[TimeEntityDescription, ...] = (
    TimeEntityDescription(
        key="schedule_start",
        translation_key="schedule_start",
        icon="mdi:clock-start",
        entity_category=EntityCategory.CONFIG,
    ),
    TimeEntityDescription(
        key="schedule_stop",
        translation_key="schedule_stop",
        icon="mdi:clock-end",
        entity_category=EntityCategory.CONFIG,
    ),
)

_DEFAULTS: dict[str, time] = {
    "schedule_start": DEFAULT_SCHEDULE_START,
    "schedule_stop": DEFAULT_SCHEDULE_STOP,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: object,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the schedule-window time entities."""
    controller: SurplusController = entry.runtime_data  # type: ignore[attr-defined]
    async_add_entities(SurplusTime(controller, desc) for desc in TIMES)


class SurplusTime(SurplusEntity, RestoreEntity, TimeEntity):
    """One edge (start/stop) of the allowed-hours window, restored across restarts."""

    entity_description: TimeEntityDescription

    @property
    def native_value(self) -> time:
        if self.entity_description.key == "schedule_start":
            return self.controller.schedule_start
        return self.controller.schedule_stop

    async def async_set_value(self, value: time) -> None:
        if self.entity_description.key == "schedule_start":
            self.controller.set_schedule_start(value)
        else:
            self.controller.set_schedule_stop(value)
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        value = _DEFAULTS[self.entity_description.key]
        if (last := await self.async_get_last_state()) is not None:
            parsed = dt_util.parse_time(last.state)
            if parsed is not None:
                value = parsed
        if self.entity_description.key == "schedule_start":
            self.controller.restore_schedule_start(value)
        else:
            self.controller.restore_schedule_stop(value)
