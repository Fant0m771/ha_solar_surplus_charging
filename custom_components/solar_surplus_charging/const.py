"""Constants for the Solar Surplus Charging integration."""

from __future__ import annotations

from datetime import time, timedelta
from enum import StrEnum

DOMAIN = "solar_surplus_charging"
MANUFACTURER = "Solar Surplus Charging"
MODEL = "Solar surplus controller"

# How often the controller re-evaluates and adjusts the charging current.
SCAN_INTERVAL = timedelta(seconds=30)

DATA_CARD_URL = f"{DOMAIN}_card_url"

# Dispatcher signal (per entry) fired when the controller status changes.
SIGNAL_UPDATE = f"{DOMAIN}_update"

# --- inverter (pluggable adapter) ---
CONF_INVERTER_TYPE = "inverter_type"  # a key from inverters.INVERTER_TYPES, or "custom"
CONF_INVERTER_DEVICE = "inverter_device"  # device_id, for a preset's auto-resolve

# --- Config entry keys (inverter sensors; a preset fills these, or set by hand) ---
CONF_BATTERY_POWER = "battery_power"
CONF_BATTERY_POWER_SIGN = "battery_power_sign"
CONF_BATTERY_SOC = "battery_soc"
CONF_PV_POWER = "pv_power"
CONF_GRID = "grid"
CONF_PHASE_POWER = "phase_power"
CONF_INVERTER_FAULT = (
    "inverter_fault"  # sensor/binary_sensor: fault indicator (optional)
)

INVERTER_TYPE_CUSTOM = "custom"

# --- charger (pluggable adapter) ---
CONF_CHARGER_TYPE = "charger_type"  # a key from chargers.CHARGER_TYPES, or "custom"
CONF_CHARGER_DEVICE = "charger_device"  # device_id, for a preset's auto-resolve
CONF_CHARGER_CURRENT = "charger_current"  # number we set to control the amps
CONF_CHARGER_STATE = "charger_state"  # sensor/binary_sensor: charging indicator
CONF_CHARGER_STOP = "charger_stop"  # switch to pause/resume (optional)
CONF_CHARGING_VALUE = "charging_value"  # the state value that means "charging"
# optional readout entities, shown by the card
CONF_CHARGER_POWER = "charger_power"
CONF_CHARGER_CURRENT_READOUT = "charger_current_readout"
CONF_CHARGER_SESSION_ENERGY = "charger_session_energy"
CONF_CHARGER_SESSION_TIME = "charger_session_time"
CONF_CHARGER_CONNECTED = "charger_connected"

CHARGER_TYPE_CUSTOM = "custom"

# battery_power sign convention: which direction is a positive reading.
SIGN_DISCHARGE_POSITIVE = "discharge_positive"  # Deye: + means discharging
SIGN_CHARGE_POSITIVE = "charge_positive"
SIGNS = [SIGN_DISCHARGE_POSITIVE, SIGN_CHARGE_POSITIVE]

# Default charger "state" value that means it is charging (case-insensitive).
CHARGING_STATE = "charging"

# Hard fallbacks for the charging-current number when the entity does not
# expose its own min/max attributes.
FALLBACK_MIN_CURRENT = 6
FALLBACK_MAX_CURRENT = 32


class Mode(StrEnum):
    """Control mode of the surplus controller."""

    SOLAR_ONLY = "solar_only"  # like Deye: only surplus, never discharge the battery
    BALANCE = "balance"  # keep the battery near idle, allow discharge down to min_soc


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
    SCHEDULED_OFF = "scheduled_off"  # outside the allowed time window, hands-off
    DISABLED = "disabled"  # switch off or mode off


STATUSES = [s.value for s in Status]

# Tunable number helpers: key -> (min, max, step, default). Units/classes live in number.py.
NUMBER_DEFAULTS: dict[str, float] = {
    "deadband": 500.0,
    "min_soc": 80.0,
    "auto_start_soc": 90.0,
    "soc_start": 95.0,
    "max_current": 25.0,
    "pv_threshold": 300.0,
    "phase_limit": 4800.0,
    "step_max": 3.0,
}

# Hysteresis (percentage points) below soc_start before solar_only pauses, so it
# does not chatter right at the gate.
SOC_HYSTERESIS = 2.0

# Optional allowed-hours window for the diversion. Off by default (works 24/7);
# when on, outside [start, stop) the controller is fully hands-off.
DEFAULT_SCHEDULE_ENABLED = False
DEFAULT_SCHEDULE_START = time(7, 0)
DEFAULT_SCHEDULE_STOP = time(23, 0)
