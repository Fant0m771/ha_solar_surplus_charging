"""Pluggable inverter adapters.

Mirror of :mod:`chargers`: each :class:`InverterType` preset knows the entity-id
suffixes of a known inverter integration so the config flow can auto-resolve the
battery-power/SOC/PV/grid sensors (and the battery-power sign) from one device
pick. ``custom`` (not in the registry) means the user maps the sensors by hand.

Phase power (for the inverter phase-protection) is special: on a **single-phase**
inverter it is the one load-power sensor and is auto-resolved; on a **three-phase**
inverter it depends on which phase the charger is wired to, so it is left to the
user (an optional field in the preset step).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_BATTERY_POWER,
    CONF_BATTERY_POWER_SIGN,
    CONF_BATTERY_SOC,
    CONF_GRID,
    CONF_INVERTER_FAULT,
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    INVERTER_TYPE_CUSTOM,
    SIGN_DISCHARGE_POSITIVE,
)

# A per-phase power sensor marks a three-phase inverter (e.g. `..._grid_l2_power`,
# `..._load_ups_l1_power`).
_PER_PHASE = re.compile(r"_l[123]_power$")


@dataclass(frozen=True)
class InverterType:
    """A known inverter integration and how to find its sensors on its device."""

    key: str  # registry key = the source integration domain
    name: str  # human label in the config flow
    sign: str  # battery_power sign convention this inverter reports
    battery_power: str  # sensor suffix — battery power (signed)
    battery_soc: str  # sensor suffix — battery charge %
    pv_power: str  # sensor suffix — PV/solar power
    grid: str | None = None  # binary_sensor suffix — grid connected
    load_power: str | None = None  # sensor suffix — single-phase load/phase power
    fault: str | None = None  # sensor suffix — inverter fault/error (optional)


SOLARMAN = InverterType(
    key="solarman",
    name="Deye (ha-solarman)",
    sign=SIGN_DISCHARGE_POSITIVE,
    battery_power="_battery_power",
    battery_soc="_battery",
    pv_power="_pv_power",
    grid="_grid",
    load_power="_load_power",
    fault="_device_fault",
)

# Registry of known inverters. Add new presets here.
INVERTER_TYPES: dict[str, InverterType] = {SOLARMAN.key: SOLARMAN}


def inverter_type_options() -> list[str]:
    """Selector options: every preset key plus ``custom``."""
    return [*INVERTER_TYPES.keys(), INVERTER_TYPE_CUSTOM]


def _find(entries: list[Any], domain: str, suffix: str | None) -> str | None:
    if not suffix:
        return None
    for ent in entries:
        eid = ent.entity_id
        if eid.startswith(f"{domain}.") and eid.endswith(suffix):
            return eid
    return None


def is_three_phase(hass: HomeAssistant, device_id: str) -> bool:
    """True when the device exposes per-phase power sensors (L1/L2/L3).

    Disabled entities count: phase count is a property of the hardware, so a
    disabled per-phase sensor must not make a three-phase inverter look
    single-phase (which would wrongly map its total load to the phase limit).
    """
    reg = er.async_get(hass)
    entries = er.async_entries_for_device(
        reg, device_id, include_disabled_entities=True
    )
    return any(
        e.entity_id.startswith("sensor.") and _PER_PHASE.search(e.entity_id)
        for e in entries
    )


def resolve_from_device(
    hass: HomeAssistant, device_id: str, type_key: str
) -> dict[str, str]:
    """Resolve a preset's sensors from ``device_id`` → {conf_key: value}.

    Phase power is included only for a single-phase inverter (its ``_load_power``);
    on three-phase the caller asks the user which phase to protect.
    """
    itype = INVERTER_TYPES.get(type_key)
    if itype is None:
        return {}
    reg = er.async_get(hass)
    entries = er.async_entries_for_device(
        reg, device_id, include_disabled_entities=False
    )
    out: dict[str, str] = {CONF_BATTERY_POWER_SIGN: itype.sign}

    def put(conf_key: str, domain: str, suffix: str | None) -> None:
        eid = _find(entries, domain, suffix)
        if eid:
            out[conf_key] = eid

    put(CONF_BATTERY_POWER, "sensor", itype.battery_power)
    put(CONF_BATTERY_SOC, "sensor", itype.battery_soc)
    put(CONF_PV_POWER, "sensor", itype.pv_power)
    put(CONF_GRID, "binary_sensor", itype.grid)
    put(CONF_INVERTER_FAULT, "sensor", itype.fault)
    if not is_three_phase(hass, device_id):
        # single-phase: the single load-power sensor is the phase to protect
        put(CONF_PHASE_POWER, "sensor", itype.load_power)
    return out
