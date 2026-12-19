"""Pluggable charger adapters.

Each :class:`ChargerType` is a preset that knows the entity-id suffixes of a
known charger, so the config flow can auto-resolve its control/readout entities
from a single device pick. ``custom`` (not in the registry) means the user maps
the generic entities by hand. Adding support for another charger is just adding
another :class:`ChargerType` here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import (
    CHARGER_TYPE_CUSTOM,
    CONF_CHARGER_CONNECTED,
    CONF_CHARGER_CURRENT,
    CONF_CHARGER_CURRENT_READOUT,
    CONF_CHARGER_POWER,
    CONF_CHARGER_SESSION_ENERGY,
    CONF_CHARGER_SESSION_TIME,
    CONF_CHARGER_STATE,
    CONF_CHARGER_STOP,
)


@dataclass(frozen=True)
class ChargerType:
    """A known charger and how to find its entities on its HA device."""

    key: str  # registry key, also the source integration domain
    name: str  # human label in the config flow
    charging_value: str  # state value of `state` entity that means "charging"
    current: str  # number suffix — the control we set (required)
    state: str  # sensor/binary_sensor suffix — charging indicator
    stop: str | None = None  # switch suffix — pause/resume
    power: str | None = None  # sensor suffix — charging power readout
    current_readout: str | None = None  # sensor suffix — actual current readout
    session_energy: str | None = None
    session_time: str | None = None
    connected: str | None = None


EVEUS = ChargerType(
    key="eveus",
    name="Eveus",
    charging_value="charging",
    current="_charging_current",
    state="_state",
    stop="_stop_charging",
    power="_power",
    current_readout="_current",
    session_energy="_session_energy",
    session_time="_session_time",
    connected="_car_connected",
)

# Registry of known chargers. Add new presets here.
CHARGER_TYPES: dict[str, ChargerType] = {EVEUS.key: EVEUS}


def charger_type_options() -> list[str]:
    """Selector options: every preset key plus ``custom``."""
    return [*CHARGER_TYPES.keys(), CHARGER_TYPE_CUSTOM]


def _find(
    entries: list[Any], domain: str, suffix: str | None, exclude: str | None = None
) -> str | None:
    if not suffix:
        return None
    for ent in entries:
        eid = ent.entity_id
        if not eid.startswith(f"{domain}."):
            continue
        if exclude and eid.endswith(exclude):
            continue
        if eid.endswith(suffix):
            return eid
    return None


def resolve_from_device(
    hass: HomeAssistant, device_id: str, type_key: str
) -> dict[str, str]:
    """Resolve a preset's entities from ``device_id`` → {conf_key: entity_id}."""
    ctype = CHARGER_TYPES.get(type_key)
    if ctype is None:
        return {}
    reg = er.async_get(hass)
    entries = er.async_entries_for_device(
        reg, device_id, include_disabled_entities=False
    )
    out: dict[str, str] = {}

    def put(
        conf_key: str, domain: str, suffix: str | None, exclude: str | None = None
    ) -> None:
        eid = _find(entries, domain, suffix, exclude)
        if eid:
            out[conf_key] = eid

    put(CONF_CHARGER_CURRENT, "number", ctype.current)
    # the charging indicator may be a sensor or a binary_sensor
    state = _find(entries, "sensor", ctype.state) or _find(
        entries, "binary_sensor", ctype.state
    )
    if state:
        out[CONF_CHARGER_STATE] = state
    put(CONF_CHARGER_STOP, "switch", ctype.stop)
    put(CONF_CHARGER_POWER, "sensor", ctype.power)
    put(
        CONF_CHARGER_CURRENT_READOUT,
        "sensor",
        ctype.current_readout,
        exclude="_current_set",
    )
    put(CONF_CHARGER_SESSION_ENERGY, "sensor", ctype.session_energy)
    put(CONF_CHARGER_SESSION_TIME, "sensor", ctype.session_time)
    put(CONF_CHARGER_CONNECTED, "binary_sensor", ctype.connected)
    return out
