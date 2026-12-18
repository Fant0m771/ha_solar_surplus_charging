"""Constants for the Eveus Solar Surplus integration."""

from __future__ import annotations

from datetime import timedelta
from enum import StrEnum

DOMAIN = "eveus_solar_surplus"
MANUFACTURER = "Eveus Solar Surplus"
MODEL = "Solar surplus controller"

# How often the controller re-evaluates and adjusts the charging current.
SCAN_INTERVAL = timedelta(seconds=30)

DATA_CARD_URL = f"{DOMAIN}_card_url"

# Dispatcher signal (per entry) fired when the controller status changes.
SIGNAL_UPDATE = f"{DOMAIN}_update"

# --- Config entry keys (chosen by the user in the config flow) ---
CONF_BATTERY_POWER = "battery_power"
CONF_BATTERY_POWER_SIGN = "battery_power_sign"
CONF_BATTERY_SOC = "battery_soc"
CONF_PV_POWER = "pv_power"
CONF_GRID = "grid"
CONF_PHASE_POWER = "phase_power"
CONF_EVEUS_CURRENT = "eveus_current"
CONF_EVEUS_STATE = "eveus_state"
CONF_EVEUS_STOP = "eveus_stop"

# battery_power sign convention: which direction is a positive reading.
SIGN_DISCHARGE_POSITIVE = "discharge_positive"  # Deye: + means discharging
SIGN_CHARGE_POSITIVE = "charge_positive"
SIGNS = [SIGN_DISCHARGE_POSITIVE, SIGN_CHARGE_POSITIVE]

# The Eveus charger's "state" value that means it is charging (case-insensitive).
CHARGING_STATE = "charging"

# Hard fallbacks for the Eveus charging-current number when the entity does not
# expose its own min/max attributes.
FALLBACK_MIN_CURRENT = 6
FALLBACK_MAX_CURRENT = 32


class Mode(StrEnum):
    """Control mode of the surplus controller."""

    SOLAR_ONLY = "solar_only"  # like Deye: only surplus, never discharge the battery
    BALANCE = "balance"  # keep the battery near idle, allow discharge down to min_soc
    OFF = "off"  # do not touch the charging current


MODES = [m.value for m in Mode]
DEFAULT_MODE = Mode.SOLAR_ONLY.value
DEFAULT_ENABLED = False


class Status(StrEnum):
    """What the controller is doing right now (surfaced by the status sensor)."""

    ACTIVE = "active"  # adjusting the current
    BALANCED = "balanced"  # inside the dead-band, nothing to do
    WAITING_SUN = "waiting_sun"  # PV below the threshold
    NO_CAR = "no_car"  # charger not in the charging state
    PAUSED_SOC = "paused_soc"  # SOC floor/gate reached, charging paused
    PHASE_LIMITED = "phase_limited"  # reducing to protect the inverter phase
    DISABLED = "disabled"  # switch off or mode off


STATUSES = [s.value for s in Status]

# Tunable number helpers: key -> (min, max, step, default). Units/classes live in number.py.
NUMBER_DEFAULTS: dict[str, float] = {
    "deadband": 500.0,
    "min_soc": 80.0,
    "soc_start": 95.0,
    "max_current": 25.0,
    "pv_threshold": 300.0,
    "phase_limit": 4800.0,
    "step_max": 3.0,
}

# Hysteresis (percentage points) below soc_start before solar_only pauses, so it
# does not chatter right at the gate.
SOC_HYSTERESIS = 2.0
