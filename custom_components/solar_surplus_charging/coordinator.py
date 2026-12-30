"""The surplus-charging controller — the integration's logic.

The decision is a pure function (:func:`decide`) so it can be unit-tested without
Home Assistant; the controller only reads states, calls it, and performs the
resulting side effects (set the charging current, pause/resume, disable, notify).
"""

from __future__ import annotations

import asyncio
import logging
import math
from dataclasses import dataclass
from datetime import time

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .const import (
    CHARGING_STATE,
    CONF_BATTERY_POWER,
    CONF_BATTERY_POWER_SIGN,
    CONF_BATTERY_SOC,
    CONF_CHARGER_CURRENT,
    CONF_CHARGER_STATE,
    CONF_CHARGER_STOP,
    CONF_CHARGING_VALUE,
    CONF_PHASE_POWER,
    CONF_PV_POWER,
    DEFAULT_ENABLED,
    DEFAULT_MODE,
    DEFAULT_SCHEDULE_ENABLED,
    DEFAULT_SCHEDULE_START,
    DEFAULT_SCHEDULE_STOP,
    DOMAIN,
    FALLBACK_MAX_CURRENT,
    FALLBACK_MIN_CURRENT,
    NUMBER_DEFAULTS,
    SCAN_INTERVAL,
    SIGN_CHARGE_POSITIVE,
    SIGNAL_UPDATE,
    SOC_HYSTERESIS,
    Mode,
    Status,
)

_LOGGER = logging.getLogger(__name__)

# Phase voltage used to convert a power error (W) into a current step (A).
VOLTAGE = 230.0

# How long aclose() waits to drain an in-flight tick before letting unload
# proceed anyway, so a hanging stop service can't block reload/unload forever.
_UNLOAD_DRAIN_TIMEOUT = 10.0


@dataclass
class Decision:
    """What the controller should do this tick."""

    status: str
    current: int | None = None  # new charging current, None = leave as is
    pause: bool | None = None  # True = stop on, False = stop off, None = unchanged
    disable: bool = False  # turn the master switch off
    notify: bool = False  # send a one-time notification


def within_window(now: time, start: time, stop: time) -> bool:
    """Whether ``now`` falls inside the [start, stop) window (local time).

    ``start == stop`` means always-on (no restriction, never a zero-width lockout).
    ``start > stop`` is a window that crosses midnight (e.g. 22:00 -> 06:00).
    """
    if start == stop:
        return True
    if start < stop:
        return start <= now < stop
    return now >= start or now < stop


def decide(
    *,
    mode: str,
    enabled: bool,
    soc: float | None,
    bp: float,
    pv: float | None,
    charging: bool,
    cur: int | None,
    lo: int,
    hard_max: int,
    phase: float | None,
    deadband: float,
    min_soc: float,
    soc_start: float,
    step_max: int,
    pv_threshold: float,
    phase_limit: float,
    paused: bool,
    scheduled_off: bool = False,
    voltage: float = VOLTAGE,
) -> Decision:
    """Pure control law. ``bp`` is normalized so discharging is positive."""
    # A NaN SOC is unknown (as in auto_start_tick): normalize it so both modes
    # take the unknown-SOC path instead of silently passing the floor and the
    # hysteresis checks. -inf is kept — it fails the floor and pauses as intended.
    if soc is not None and math.isnan(soc):
        soc = None
    if not enabled:
        return Decision(Status.DISABLED.value)

    # --- time-window gate, above everything: outside the allowed hours we are
    # fully hands-off. Release any pause we set so the charger can run on its own
    # schedule; leave the current and the master switch untouched.
    if scheduled_off:
        return Decision(Status.SCHEDULED_OFF.value, pause=False if paused else None)

    # --- SOC gate (per mode), highest priority ---
    if mode == Mode.BALANCE.value:
        # Floor: never drain the house battery below N; pause and self-disable.
        if soc is not None and soc < min_soc:
            return Decision(
                Status.PAUSED_SOC.value, pause=True, disable=True, notify=True
            )
        # Hold a pause carried over from another mode while the level is unknown
        # (as solar_only does), rather than releasing it blind.
        if paused and soc is None:
            return Decision(Status.PAUSED_SOC.value)
        # At or above the floor: release a pause set in solar_only so switching
        # to balance doesn't leave the stop switch engaged.
        pause_out: bool | None = False if paused else None
    else:  # solar_only — like Deye: divert only true surplus, keep battery full
        if soc is not None and soc < soc_start - SOC_HYSTERESIS:
            return Decision(Status.PAUSED_SOC.value, pause=True)
        if paused and (soc is None or soc < soc_start):
            return Decision(Status.PAUSED_SOC.value)  # hold inside the hysteresis band
        # Recovered (soc >= soc_start) while paused → lift the pause this tick.
        pause_out = False if paused else None

    # --- common gating ---
    if pv is None or pv <= pv_threshold:
        return Decision(Status.WAITING_SUN.value, pause=pause_out)
    if not charging or cur is None:
        return Decision(Status.NO_CAR.value, pause=pause_out)

    # --- inverter phase protection (works with or without the grid) ---
    if phase is not None and phase > phase_limit and cur > lo:
        reduce = max(1, math.ceil((phase - phase_limit) / voltage))
        return Decision(
            Status.PHASE_LIMITED.value, current=max(lo, cur - reduce), pause=pause_out
        )

    # --- hard cap ---
    if cur > hard_max:
        return Decision(Status.ACTIVE.value, current=hard_max, pause=pause_out)

    # --- track the battery toward idle (dead-band around 0) ---
    if bp > deadband:  # discharging → reduce the car's draw
        step = min(step_max, max(1, math.ceil((bp - deadband) / voltage)))
        return Decision(
            Status.ACTIVE.value, current=max(lo, cur - step), pause=pause_out
        )
    if bp < -deadband:  # surplus → use more of it
        step = min(step_max, max(1, math.ceil((-bp - deadband) / voltage)))
        return Decision(
            Status.ACTIVE.value, current=min(hard_max, cur + step), pause=pause_out
        )
    return Decision(Status.BALANCED.value, pause=pause_out)


def auto_start_tick(
    *,
    auto_start: bool,
    enabled: bool,
    armed: bool,
    soc: float | None,
    threshold: float,
) -> tuple[bool, bool]:
    """Edge-triggered auto-start.

    Returns ``(enable, armed_next)``. ``enable`` is True only on an upward
    crossing of the PV-SOC threshold while armed, so a manual off made at or
    above the threshold is respected instead of being switched straight back
    on. The flag re-arms whenever the battery is below the threshold (e.g.
    after a balance-floor self-disable), so the diversion starts again once the
    battery recovers, and is consumed once the diversion runs above the
    threshold.
    """
    if soc is None or not math.isfinite(soc):
        return False, armed  # unknown or non-finite (NaN) → never enable, keep arm
    if soc < threshold:
        return False, True  # below the level → (re)arm, never enable
    if enabled:
        return False, False  # running above the level → crossing consumed
    if auto_start and armed:
        return True, False  # fresh upward crossing → fire once
    return False, armed


class SurplusController:
    """Reads states on a schedule, decides, and acts on the charger."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.enabled: bool = DEFAULT_ENABLED
        self.auto_start: bool = False
        self._auto_armed: bool = False
        self.mode: str = DEFAULT_MODE
        self.values: dict[str, float] = dict(NUMBER_DEFAULTS)
        self.schedule_enabled: bool = DEFAULT_SCHEDULE_ENABLED
        self.schedule_start: time = DEFAULT_SCHEDULE_START
        self.schedule_stop: time = DEFAULT_SCHEDULE_STOP
        self.status: str = Status.DISABLED.value
        self._paused = False
        # The exact stop switch we turned on, so we always release that one even
        # if the charger mapping changes before we release it. ``None`` means the
        # pause rests on a stop the user already had on — we don't own it and
        # must not turn it off.
        self._paused_stop: str | None = None
        # A release that is wanted but not yet confirmed done (manual off, or a
        # release whose service call failed). Retried every tick, even while
        # disabled, until it succeeds. Kept apart from the balance-floor hold,
        # which intentionally keeps the charger paused while disabled.
        self._release_pending = False
        self._notified = False
        self._lock = asyncio.Lock()
        self._unsubs: list = []
        # Set at unload so a tick already queued when we tear down does nothing.
        self._closed = False

    # ---- configuration access (entry.data with options overriding) ----
    def conf(self, key: str) -> str | None:
        return self.entry.options.get(key, self.entry.data.get(key))

    # ---- lifecycle ----
    @callback
    def start(self) -> None:
        """Begin ticking and watching the source sensors."""
        self._unsubs.append(
            async_track_time_interval(self.hass, self._tick, SCAN_INTERVAL)
        )
        watched = [
            e
            for k in (
                CONF_BATTERY_POWER,
                CONF_BATTERY_SOC,
                CONF_PV_POWER,
                CONF_CHARGER_STATE,
                CONF_PHASE_POWER,
            )
            if (e := self.conf(k))
        ]
        if watched:
            self._unsubs.append(
                async_track_state_change_event(self.hass, watched, self._state_event)
            )

    @callback
    def stop(self) -> None:
        while self._unsubs:
            self._unsubs.pop()()

    async def aclose(self, *, release_stop: bool = False) -> None:
        """Quiesce before the entry unloads.

        Stop scheduling, then wait for any in-flight ``_run`` so the pause state
        is fully resolved before the platforms unload and capture the restore
        snapshot. Call this before ``async_unload_platforms``, not from a
        sync unload callback (which runs after the snapshot).

        The drain is bounded: if a stop service call is hanging, let unload
        proceed rather than block reload/shutdown indefinitely. The in-flight
        tick keeps its claimed ownership, so it is not cancelled mid-acquisition.

        ``release_stop`` (disable/remove) releases a pause we hold, but only once
        the lock is drained, so it can't race a tick's in-flight ``turn_on`` and
        leave an unowned stop on. It is itself time-bounded, so a stop switch
        that never answers can't block unload; on timeout we keep ownership (a
        re-enable re-arms the release) rather than clear it beside a call that is
        still running.
        """
        self._closed = True
        self.stop()
        try:
            await asyncio.wait_for(self._lock.acquire(), _UNLOAD_DRAIN_TIMEOUT)
        except TimeoutError:
            return
        try:
            if release_stop:
                await asyncio.wait_for(self.release_held_stop(), _UNLOAD_DRAIN_TIMEOUT)
        except TimeoutError:
            _LOGGER.warning(
                "Timed out releasing stop switch %s on teardown", self._paused_stop
            )
        finally:
            self._lock.release()

    async def release_held_stop(self) -> None:
        """Let go of a pause we hold, for a teardown (disable or remove).

        ``aclose()`` only stops the ticks; on disable or remove there is no
        next tick, so a stop switch we turned on would stay on and leave the
        car blocked. Best-effort: a failed release is logged and swallowed (no
        tick to retry on; a re-enable re-arms it). Only ever releases the switch
        we engaged (``_paused_stop``), never a stop the user set.
        """
        if self._paused_stop is None:
            return
        try:
            await self._release_pause()
        except Exception:  # noqa: BLE001 - teardown is best-effort; keep ownership
            _LOGGER.warning(
                "Could not release stop switch %s on teardown", self._paused_stop
            )

    # ---- entity callbacks ----
    @callback
    def set_enabled(self, value: bool) -> None:
        self.enabled = value
        if value:
            self._notified = False
            # A re-enable also clears any pause we still hold.
            if self._paused:
                self._release_pending = True
        else:
            # A manual off also cancels a pending auto-start arm, so a crossing
            # the user turned off is not switched back on by the next tick. The
            # balance self-disable path writes self.enabled directly (see
            # _apply), so its re-arm is preserved.
            self._auto_armed = False
            # Let go of the charger: release any pause we set, so the car can
            # charge on its own while the diversion is off. decide() returns
            # DISABLED with no pause change, so the tick-level release retry does
            # it (and retries if the service call fails).
            if self._paused:
                self._release_pending = True
        self.request_tick()

    @callback
    def restore_enabled(self, value: bool) -> None:
        """Set the flag at startup without side effects."""
        self.enabled = value

    @property
    def paused(self) -> bool:
        """Whether the controller currently holds the charger paused."""
        return self._paused

    @property
    def paused_stop(self) -> str | None:
        """The stop switch the controller turned on while paused, if any."""
        return self._paused_stop

    @property
    def release_pending(self) -> bool:
        """Whether a wanted pause release is still outstanding."""
        return self._release_pending

    @callback
    def restore_paused(
        self, value: bool, stop: str | None = None, release_pending: bool = False
    ) -> None:
        """Set the pause flag at startup without side effects.

        The flag lives only in memory otherwise, so after a restart or reload a
        pause we set (stop switch on) would be forgotten: decide() would run
        with paused=False and never release it. Restoring it lets the next tick
        lift the pause once the battery has recovered. ``stop`` is the switch we
        actually engaged, so the release targets it even if the charger mapping
        has since changed. ``release_pending`` carries over a release that was
        wanted but not yet confirmed (e.g. a manual off whose call had failed).
        """
        self._paused = value
        self._paused_stop = stop if value else None
        self._release_pending = release_pending if value else False

    @callback
    def set_auto_start(self, value: bool) -> None:
        self.auto_start = value
        self.request_tick()

    @callback
    def restore_auto_start(self, value: bool) -> None:
        self.auto_start = value

    @callback
    def set_mode(self, value: str) -> None:
        self.mode = value
        self.request_tick()

    @callback
    def set_value(self, key: str, value: float) -> None:
        self.values[key] = value
        self.request_tick()

    @callback
    def set_schedule_enabled(self, value: bool) -> None:
        self.schedule_enabled = value
        self.request_tick()

    @callback
    def restore_schedule_enabled(self, value: bool) -> None:
        self.schedule_enabled = value

    @callback
    def set_schedule_start(self, value: time) -> None:
        self.schedule_start = value
        self.request_tick()

    @callback
    def restore_schedule_start(self, value: time) -> None:
        self.schedule_start = value

    @callback
    def set_schedule_stop(self, value: time) -> None:
        self.schedule_stop = value
        self.request_tick()

    @callback
    def restore_schedule_stop(self, value: time) -> None:
        self.schedule_stop = value

    # ---- ticking ----
    @callback
    def request_tick(self) -> None:
        self.hass.async_create_task(self._run())

    @callback
    def _state_event(self, _event: Event) -> None:
        self.request_tick()

    async def _tick(self, _now: object = None) -> None:
        await self._run()

    # ---- reads ----
    def _num(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if state is None or state.state in ("unknown", "unavailable", ""):
            return None
        try:
            return float(state.state)
        except (ValueError, TypeError):
            return None

    def charger_max(self) -> float:
        """The charger's own maximum charging current (A)."""
        state = self.hass.states.get(self.conf(CONF_CHARGER_CURRENT) or "")
        if state is not None:
            try:
                return float(state.attributes.get("max", FALLBACK_MAX_CURRENT))
            except (ValueError, TypeError):
                pass
        return float(FALLBACK_MAX_CURRENT)

    def charger_min(self) -> float:
        """The charger's own minimum charging current (A)."""
        state = self.hass.states.get(self.conf(CONF_CHARGER_CURRENT) or "")
        if state is not None:
            try:
                return float(state.attributes.get("min", FALLBACK_MIN_CURRENT))
            except (ValueError, TypeError):
                pass
        return float(FALLBACK_MIN_CURRENT)

    def _current_bounds(self, entity_id: str | None) -> tuple[int, int]:
        lo, hi = FALLBACK_MIN_CURRENT, FALLBACK_MAX_CURRENT
        if entity_id and (state := self.hass.states.get(entity_id)) is not None:
            try:
                lo = int(float(state.attributes.get("min", lo)))
                hi = int(float(state.attributes.get("max", hi)))
            except (ValueError, TypeError):
                pass
        hard_max = min(int(self.values["max_current"]), hi)
        return max(FALLBACK_MIN_CURRENT, lo), max(lo, hard_max)

    # ---- writes ----
    async def _set_current(self, value: int) -> None:
        if entity_id := self.conf(CONF_CHARGER_CURRENT):
            await self.hass.services.async_call(
                "number", "set_value", {"entity_id": entity_id, "value": value}
            )

    async def _set_stop(self, on: bool, entity_id: str | None = None) -> None:
        if entity_id := (entity_id or self.conf(CONF_CHARGER_STOP)):
            # blocking=True so a failed call raises here, before we treat the
            # pause as acquired or released.
            await self.hass.services.async_call(
                "switch",
                "turn_on" if on else "turn_off",
                {"entity_id": entity_id},
                blocking=True,
            )

    def _stop_is_on(self, entity_id: str | None) -> bool:
        if not entity_id:
            return False
        state = self.hass.states.get(entity_id)
        return state is not None and str(state.state).lower() == "on"

    async def _release_pause(self) -> None:
        """Release the stop switch we own, then drop the pause.

        Raises if the stop is not confirmed ``off`` afterwards — a failed call,
        or an unavailable/unloaded switch that makes the call a silent no-op —
        leaving ownership set so the caller keeps it and retries. Skips the call
        when we own no stop (the pause rested on a stop the user already had on).
        """
        if self._paused_stop is not None:
            await self._set_stop(False, self._paused_stop)
            state = self.hass.states.get(self._paused_stop)
            if state is None or str(state.state).lower() != "off":
                raise HomeAssistantError(
                    f"stop switch {self._paused_stop} did not confirm off"
                )
        self._paused = False
        self._paused_stop = None
        self._release_pending = False

    @callback
    def _publish(self, status: str) -> None:
        self.status = status
        async_dispatcher_send(self.hass, f"{SIGNAL_UPDATE}_{self.entry.entry_id}")

    # ---- the tick ----
    async def _run(self) -> None:
        if self._closed:
            return
        async with self._lock:
            if self._closed:  # closed while we waited for the lock
                return
            # Finish a wanted release first — even while disabled — so a release
            # whose service call failed is retried instead of leaving the charger
            # stopped. The balance-floor hold does not set this flag, so it stays
            # paused.
            if self._release_pending and self._paused:
                try:
                    await self._release_pause()
                except Exception:  # noqa: BLE001 - keep the flag, retry next tick
                    pass
            soc_now = self._num(self.conf(CONF_BATTERY_SOC))
            # Optional auto-start: turn the surplus diversion on by itself when
            # the PV (home) battery rises through the threshold. Edge-triggered,
            # so a manual off at/above the threshold is not immediately undone.
            enable_now, self._auto_armed = auto_start_tick(
                auto_start=self.auto_start,
                enabled=self.enabled,
                armed=self._auto_armed,
                soc=soc_now,
                threshold=self.values.get("auto_start_soc", 100.0),
            )
            if enable_now:
                self.set_enabled(True)
            cur_raw = self._num(self.conf(CONF_CHARGER_CURRENT))
            cur = int(cur_raw) if cur_raw is not None else None
            lo, hard_max = self._current_bounds(self.conf(CONF_CHARGER_CURRENT))
            bp = self._num(self.conf(CONF_BATTERY_POWER)) or 0.0
            if self.conf(CONF_BATTERY_POWER_SIGN) == SIGN_CHARGE_POSITIVE:
                bp = -bp
            state = self.hass.states.get(self.conf(CONF_CHARGER_STATE) or "")
            charging_value = (self.conf(CONF_CHARGING_VALUE) or CHARGING_STATE).lower()
            charging = state is not None and str(state.state).lower() == charging_value
            scheduled_off = self.schedule_enabled and not within_window(
                dt_util.now().time(), self.schedule_start, self.schedule_stop
            )
            decision = decide(
                mode=self.mode,
                enabled=self.enabled,
                soc=soc_now,
                bp=bp,
                pv=self._num(self.conf(CONF_PV_POWER)),
                charging=charging,
                cur=cur,
                lo=lo,
                hard_max=hard_max,
                phase=self._num(self.conf(CONF_PHASE_POWER)),
                deadband=self.values["deadband"],
                min_soc=self.values["min_soc"],
                soc_start=self.values["soc_start"],
                step_max=max(1, int(self.values["step_max"])),
                pv_threshold=self.values["pv_threshold"],
                phase_limit=self.values["phase_limit"],
                paused=self._paused,
                scheduled_off=scheduled_off,
            )
            await self._apply(decision, cur)

    async def _apply(self, decision: Decision, cur: int | None) -> None:
        if decision.pause is True and not self._paused:
            stop = self.conf(CONF_CHARGER_STOP)
            if self._stop_is_on(stop):
                # The user already holds this stop on — pause for the SOC logic
                # but don't claim ownership, so we never turn their stop off.
                self._paused = True
                self._paused_stop = None
            else:
                # Claim ownership *before* the service call. The call awaits, and
                # during that await a manual disable (set_enabled sees _paused and
                # arms a release), a reload (the removal snapshot captures the
                # pause), or a call that applies the stop and then raises would
                # otherwise orphan the engaged switch. If the call never engaged
                # the stop, drop the pause so a later tick retries.
                self._paused = True
                self._paused_stop = stop
                try:
                    await self._set_stop(True, stop)
                except Exception:  # noqa: BLE001 - keep ownership if it engaged
                    if not self._stop_is_on(stop):
                        # Never engaged: drop the pause and bail so the next tick
                        # retries. Bailing keeps balance mode from self-disabling
                        # (below) while the charger is still running.
                        self._paused = False
                        self._paused_stop = None
                        self._release_pending = False
                        return
        elif decision.pause is False and self._paused:
            try:
                await self._release_pause()
            except Exception:  # noqa: BLE001 - keep the pause, retry next tick
                self._release_pending = True
        if decision.disable and self.enabled:
            self.enabled = False
        if decision.current is not None and cur is not None and decision.current != cur:
            await self._set_current(decision.current)
        if decision.notify and not self._notified:
            self._notified = True
            soc = self.hass.states.get(self.conf(CONF_BATTERY_SOC) or "")
            persistent_notification.async_create(
                self.hass,
                f"Battery SOC {soc.state if soc else '?'} % reached the floor — "
                "car charging paused and surplus diversion switched off. "
                "Turn it back on manually once the battery recovers.",
                title=self.entry.title,
                notification_id=f"{DOMAIN}_{self.entry.entry_id}_paused",
            )
        self._publish(decision.status)
