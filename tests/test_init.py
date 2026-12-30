"""Setup, created entities, and an end-to-end controller tick."""

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.solar_surplus_charging.const import DOMAIN, Status

from .conftest import ENTRY_DATA, set_sources

EXPECTED_KEYS = {
    "enabled",
    "mode",
    "status",
    "deadband",
    "min_soc",
    "soc_start",
    "max_current",
    "pv_threshold",
    "phase_limit",
    "step_max",
    "schedule",
    "schedule_start",
    "schedule_stop",
}


async def _setup(hass, **sources):
    set_sources(hass, **sources)
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, title="Test")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_entities_created_with_defaults(hass):
    entry = await _setup(hass)
    reg = er.async_get(hass)
    keys = {
        e.unique_id.removeprefix(f"{entry.entry_id}_")
        for e in er.async_entries_for_config_entry(reg, entry.entry_id)
    }
    assert EXPECTED_KEYS <= keys

    controller = entry.runtime_data
    assert controller.enabled is False
    assert controller.status == Status.DISABLED.value
    assert controller.values["deadband"] == 500.0
    assert controller.values["soc_start"] == 95.0


async def test_controller_reduces_current_on_discharge(hass):
    entry = await _setup(hass, battery_power="1500", current="16", battery_soc="90")
    calls = async_mock_service(hass, "number", "set_value")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "balance"

    await controller._run()

    assert calls, "expected a charging-current write"
    assert calls[0].data["value"] == 13  # 16 - min(3, ceil(1000/230))
    assert controller.status == Status.ACTIVE.value


async def test_schedule_outside_window_hands_off(hass):
    """Outside the allowed window the controller is hands-off and releases the pause."""
    from datetime import timedelta

    import homeassistant.util.dt as dt_util

    entry = await _setup(hass, battery_power="1500", current="16", battery_soc="90")
    releases = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "balance"
    controller._paused = True  # pretend a previous tick paused the charger
    controller._paused_stop = "switch.charger_stop"

    # A one-minute window an hour from now, so "now" is reliably outside it.
    now = dt_util.now()
    controller.schedule_enabled = True
    controller.schedule_start = (
        (now + timedelta(hours=1)).time().replace(second=0, microsecond=0)
    )
    controller.schedule_stop = (
        (now + timedelta(hours=1, minutes=1)).time().replace(second=0, microsecond=0)
    )

    await controller._run()

    assert controller.status == Status.SCHEDULED_OFF.value
    assert releases, "expected the stop-switch to be released outside the window"
    assert releases[-1].data["entity_id"] == "switch.charger_stop"
    assert controller._paused is False


async def test_manual_off_while_paused_releases_stop(hass):
    """A manual master-off releases a pause the controller set (frenck #2a)."""
    entry = await _setup(hass, battery_soc="90")
    releases = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller.enabled = True
    controller._paused = True  # the controller had paused the charger
    controller._paused_stop = "switch.charger_stop"

    controller.set_enabled(False)
    await hass.async_block_till_done()

    assert releases, "manual off while paused must release the stop switch"
    assert releases[-1].data["entity_id"] == "switch.charger_stop"
    assert controller._paused is False


async def test_restored_pause_released_on_recovery(hass):
    """A pause that survived a restart is released once SOC recovers (frenck #2b)."""
    entry = await _setup(hass, battery_soc="95", battery_power="0", current="16")
    releases = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "solar_only"
    controller.restore_paused(True, "switch.charger_stop")  # restored at startup
    assert controller._paused is True

    await controller._run()

    assert releases, "a restored pause must be released once SOC recovers"
    assert releases[-1].data["entity_id"] == "switch.charger_stop"
    assert controller._paused is False


async def test_release_targets_the_switch_that_was_engaged(hass):
    """Release the stop switch we turned on, not the current mapping.

    If the charger (and its stop switch) is remapped while paused, releasing
    the pause must not touch the newly mapped switch, which the user may be
    holding on themselves.
    """
    entry = await _setup(hass, battery_soc="95", battery_power="0", current="16")
    releases = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "solar_only"
    # paused on a stop switch that differs from the current config mapping
    hass.states.async_set("switch.old_charger_stop", "off")  # reads off after release
    controller.restore_paused(True, "switch.old_charger_stop")

    await controller._run()

    assert releases, "the restored pause must be released"
    assert releases[-1].data["entity_id"] == "switch.old_charger_stop"
    assert all(c.data["entity_id"] != "switch.charger_stop" for c in releases)
    assert controller._paused is False


async def test_release_failure_keeps_pause_ownership(hass):
    """A failed release keeps the pause so the next tick/re-enable retries."""
    entry = await _setup(hass)
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"

    async def boom(on, entity_id=None):
        raise RuntimeError("release failed")

    controller._set_stop = boom
    with pytest.raises(RuntimeError):
        await controller._release_pause()

    assert controller._paused is True
    assert controller._paused_stop == "switch.charger_stop"


async def test_pending_release_retries_while_disabled(hass):
    """A wanted release is retried on the tick even while the diversion is off."""
    entry = await _setup(hass, battery_soc="90")
    releases = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller.enabled = False
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    controller._release_pending = True

    await controller._run()

    assert releases, "a disabled tick must retry the pending release"
    assert releases[-1].data["entity_id"] == "switch.charger_stop"
    assert controller._paused is False
    assert controller._release_pending is False


async def test_failed_release_stays_pending(hass):
    """A release whose call fails keeps the pause and the pending flag."""
    entry = await _setup(hass)
    controller = entry.runtime_data
    controller.enabled = False
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    controller._release_pending = True

    async def boom(on, entity_id=None):
        raise RuntimeError("release failed")

    controller._set_stop = boom
    await controller._run()

    assert controller._paused is True
    assert controller._release_pending is True


async def test_user_set_stop_is_not_claimed_or_released(hass):
    """A pause over a user-set stop takes no ownership and never turns it off."""
    entry = await _setup(hass, battery_soc="70", pv="1000", current="16", stop="on")
    stops_on = async_mock_service(hass, "switch", "turn_on")
    stops_off = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "solar_only"

    await controller._run()  # SOC below the gate -> pause, but the stop is user-set

    assert controller._paused is True
    assert controller.paused_stop is None
    assert not stops_on, "must not turn on a stop the user already set"

    set_sources(hass, battery_soc="95", pv="1000", current="16", stop="on")
    await controller._run()  # SOC recovers

    assert controller._paused is False
    assert not stops_off, "must not turn off a user-set stop we never owned"


async def test_acquisition_records_ownership_before_the_stop_call(hass):
    """Ownership is recorded before the stop service call, not after it returns."""
    entry = await _setup(hass, battery_soc="70", pv="1000", current="16", stop="off")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "solar_only"

    seen = {}

    async def capture(on, entity_id=None):
        # What a removal snapshot or a concurrent disable would observe mid-call.
        seen["paused"] = controller._paused
        seen["stop"] = controller._paused_stop

    controller._set_stop = capture
    await controller._run()  # SOC below the gate -> acquire the pause

    assert seen == {"paused": True, "stop": "switch.charger_stop"}


async def test_disable_during_acquisition_arms_release(hass):
    """A manual disable while the acquisition awaits still releases the stop."""
    entry = await _setup(hass, battery_soc="70", pv="1000", current="16", stop="off")
    releases = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "solar_only"

    async def disable_mid_call(on, entity_id=None):
        hass.states.async_set("switch.charger_stop", "on")  # the stop engaged
        controller.set_enabled(False)  # user disables during the await

    controller._set_stop = disable_mid_call
    await controller._run()

    assert controller._paused is True
    assert controller._release_pending is True

    del controller._set_stop  # restore the real method
    hass.states.async_set("switch.charger_stop", "off")  # reads off after release
    await controller._run()  # disabled tick must still let go

    assert releases, "disabled tick must release the stop acquired mid-disable"
    assert releases[-1].data["entity_id"] == "switch.charger_stop"
    assert controller._paused is False


async def test_acquisition_applied_then_raises_keeps_ownership(hass):
    """A stop call that engages the switch and then raises keeps ownership."""
    entry = await _setup(hass, battery_soc="70", pv="1000", current="16", stop="off")
    releases = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "solar_only"

    async def apply_then_raise(on, entity_id=None):
        hass.states.async_set("switch.charger_stop", "on")
        raise RuntimeError("handler failed after applying")

    controller._set_stop = apply_then_raise
    await controller._run()

    assert controller._paused is True
    assert controller._paused_stop == "switch.charger_stop"

    del controller._set_stop  # restore the real method
    set_sources(hass, battery_soc="95", pv="1000", current="16", stop="off")
    await controller._run()  # SOC recovers, stop reads off after release

    assert releases, "recovery must release the stop we engaged before the raise"
    assert releases[-1].data["entity_id"] == "switch.charger_stop"
    assert controller._paused is False


async def test_acquisition_never_applied_rolls_back(hass):
    """A stop call that never engaged the switch drops the pause so it retries."""
    entry = await _setup(hass, battery_soc="70", pv="1000", current="16", stop="off")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "solar_only"

    async def never_applies(on, entity_id=None):
        raise RuntimeError("service unavailable")

    controller._set_stop = never_applies
    await controller._run()

    assert controller._paused is False
    assert controller._paused_stop is None
    assert controller._release_pending is False


async def test_balance_failed_stop_stays_retryable(hass):
    """A failed balance-floor stop does not self-disable; the next tick retries."""
    entry = await _setup(hass, battery_soc="70", pv="1000", current="16", stop="off")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "balance"

    async def never_applies(on, entity_id=None):
        raise RuntimeError("service unavailable")

    controller._set_stop = never_applies
    await controller._run()

    assert controller._paused is False
    assert controller.enabled is True, "must not self-disable without stopping"

    stops = async_mock_service(hass, "switch", "turn_on")
    del controller._set_stop  # restore the real method; the next tick succeeds
    await controller._run()

    assert stops, "the next tick retries the acquisition"
    assert controller._paused is True


async def test_closed_controller_tick_is_a_noop(hass):
    """Once closed, a queued tick does nothing."""
    entry = await _setup(hass, battery_power="1500", current="16", battery_soc="90")
    calls = async_mock_service(hass, "number", "set_value")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "balance"
    controller._closed = True

    await controller._run()

    assert not calls, "a closed controller must not act"


async def test_aclose_waits_for_the_in_flight_tick(hass):
    """aclose drains a running tick before returning, so unload sees final state."""
    import asyncio

    entry = await _setup(hass)
    controller = entry.runtime_data

    await controller._lock.acquire()  # stand in for a tick in progress
    task = asyncio.ensure_future(controller.aclose())
    await asyncio.sleep(0)
    assert not task.done(), "aclose must wait for the running tick"

    controller._lock.release()
    await task
    assert controller._closed is True


async def test_release_keeps_ownership_if_stop_not_confirmed_off(hass):
    """A release whose switch doesn't read off keeps ownership and retries."""
    entry = await _setup(hass, battery_soc="95", current="16", stop="on")
    releases = async_mock_service(hass, "switch", "turn_off")  # no-op: state stays on
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "solar_only"
    controller.restore_paused(True, "switch.charger_stop", release_pending=True)

    await controller._run()  # tries to release, but the switch still reads on

    assert releases, "the release was attempted"
    assert controller._paused is True, "ownership kept until the stop confirms off"
    assert controller._release_pending is True

    hass.states.async_set("switch.charger_stop", "off")  # now it confirms off
    await controller._run()

    assert controller._paused is False


async def test_tick_waiting_for_lock_stops_after_close(hass):
    """A tick already waiting for the lock does nothing once closed."""
    import asyncio

    entry = await _setup(hass, battery_power="1500", current="16", battery_soc="90")
    calls = async_mock_service(hass, "number", "set_value")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "balance"

    await controller._lock.acquire()  # force the next tick to wait
    tick = asyncio.ensure_future(controller._run())
    await asyncio.sleep(0)  # the tick is now blocked on the lock
    controller._closed = True  # close while it waits
    controller._lock.release()
    await tick

    assert not calls, "a tick waiting on the lock must stop after close"


async def test_aclose_lets_a_failed_acquisition_resolve(hass):
    """aclose drains an in-flight acquisition so its rollback lands before unload."""
    import asyncio

    entry = await _setup(hass, battery_soc="70", pv="1000", current="16", stop="off")
    controller = entry.runtime_data
    controller.enabled = True
    controller.mode = "solar_only"

    gate = asyncio.Event()

    async def hang_then_fail(on, entity_id=None):
        await gate.wait()
        raise RuntimeError("never engaged")

    controller._set_stop = hang_then_fail
    tick = asyncio.ensure_future(controller._run())
    await asyncio.sleep(0)  # the tick preclaims the pause, then blocks in the call
    assert controller._paused is True

    closing = asyncio.ensure_future(controller.aclose())
    await asyncio.sleep(0)
    assert not closing.done(), "aclose drains the in-flight tick"

    gate.set()  # the stop call fails without engaging the switch
    await tick
    await closing

    assert controller._paused is False, "rollback resolved before the snapshot"


async def test_enable_switch_persists_and_restores_paused(hass):
    """The enable switch round-trips the paused flag and its stop switch."""
    from homeassistant.const import STATE_OFF
    from homeassistant.core import State
    from pytest_homeassistant_custom_component.common import (
        mock_restore_cache_with_extra_data,
    )

    mock_restore_cache_with_extra_data(
        hass,
        (
            (
                State("switch.test_surplus_diversion", STATE_OFF),
                {"paused": True, "paused_stop": "switch.charger_stop"},
            ),
        ),
    )
    entry = await _setup(hass)
    assert entry.runtime_data._paused is True
    assert entry.runtime_data._paused_stop == "switch.charger_stop"


async def test_enable_switch_round_trips_release_pending(hass):
    """The enable switch serialises and restores the release-pending flag."""
    from custom_components.solar_surplus_charging.switch import (
        DESCRIPTION,
        SurplusEnableSwitch,
    )

    entry = await _setup(hass)
    controller = entry.runtime_data

    controller.restore_paused(True, "switch.charger_stop", True)
    assert controller.release_pending is True

    sw = SurplusEnableSwitch(controller, DESCRIPTION)
    assert sw.extra_restore_state_data.as_dict() == {
        "paused": True,
        "paused_stop": "switch.charger_stop",
        "release_pending": True,
    }


async def test_unload(hass):
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_release_held_stop_releases_engaged_switch(hass):
    """release_held_stop() lets go of the exact stop the controller engaged."""
    entry = await _setup(hass, battery_soc="90")
    releases = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    hass.states.async_set("switch.charger_stop", "off")  # reads off after release

    await controller.release_held_stop()

    assert releases, "the held stop must be released on teardown"
    assert releases[-1].data["entity_id"] == "switch.charger_stop"
    assert controller._paused is False


async def test_disable_releases_held_stop(hass):
    """Disabling the integration while paused releases the stop (frenck)."""
    from homeassistant.config_entries import ConfigEntryDisabler

    entry = await _setup(hass, battery_soc="90")
    releases = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    hass.states.async_set("switch.charger_stop", "off")

    await hass.config_entries.async_set_disabled_by(
        entry.entry_id, ConfigEntryDisabler.USER
    )
    await hass.async_block_till_done()

    assert releases, "disable while paused must release the stop switch"
    assert releases[-1].data["entity_id"] == "switch.charger_stop"


async def test_remove_releases_held_stop(hass):
    """Removing the integration while paused releases the stop (frenck)."""
    from custom_components.solar_surplus_charging import async_remove_entry

    entry = await _setup(hass, battery_soc="90")
    turn_offs = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    hass.states.async_set("switch.charger_stop", "on")

    # A real removal is unload (not disabled) followed by async_remove_entry.
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await async_remove_entry(hass, entry)

    assert turn_offs, "remove while paused must release the stop switch"
    assert turn_offs[-1].data["entity_id"] == "switch.charger_stop"


async def test_reload_keeps_held_stop(hass):
    """A reload must not release the held stop (it is restored on setup)."""
    entry = await _setup(hass, battery_soc="90")
    turn_offs = async_mock_service(hass, "switch", "turn_off")
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    hass.states.async_set("switch.charger_stop", "on")

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert not turn_offs, "a reload must not release the held stop"


async def test_aclose_release_is_time_bounded(hass, monkeypatch):
    """A stop switch that never answers must not block unload (frenck/CR)."""
    import asyncio

    from custom_components.solar_surplus_charging import coordinator as coord_mod

    entry = await _setup(hass, battery_soc="90")
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"

    async def _hang():
        await asyncio.Event().wait()  # never returns

    monkeypatch.setattr(controller, "release_held_stop", _hang)
    monkeypatch.setattr(coord_mod, "_UNLOAD_DRAIN_TIMEOUT", 0.05)

    # Must return (not hang); the outer bound guards the test itself.
    await asyncio.wait_for(controller.aclose(release_stop=True), 2)
    # Ownership is kept on timeout so a re-enable can retry the release.
    assert controller._paused_stop == "switch.charger_stop"


async def test_remove_cleans_resource_even_if_release_raises(hass, monkeypatch):
    """A failed stop release must not skip last-instance card cleanup (CR)."""
    from homeassistant.exceptions import HomeAssistantError

    import custom_components.solar_surplus_charging as pkg
    from custom_components.solar_surplus_charging import async_remove_entry

    entry = await _setup(hass, battery_soc="90")
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    hass.states.async_set("switch.charger_stop", "on")

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    async def boom(call):
        raise HomeAssistantError("switch offline")

    hass.services.async_register("switch", "turn_off", boom)

    cleaned = []

    async def fake_remove_resource(_hass):
        cleaned.append(True)

    monkeypatch.setattr(pkg, "async_remove_resource", fake_remove_resource)

    # Best-effort on teardown: the release error is swallowed (logged) and the
    # last-instance card cleanup still runs.
    await async_remove_entry(hass, entry)
    assert cleaned, "card resource cleanup must run even when the release raises"


async def test_remove_release_is_time_bounded(hass, monkeypatch):
    """A stop switch that never answers must not hang removal (frenck/CR)."""
    import asyncio

    import custom_components.solar_surplus_charging as pkg
    from custom_components.solar_surplus_charging import async_remove_entry

    entry = await _setup(hass, battery_soc="90")
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    hass.states.async_set("switch.charger_stop", "on")

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    async def hang(call):
        await asyncio.Event().wait()  # never returns

    hass.services.async_register("switch", "turn_off", hang)

    cleaned = []

    async def fake_remove_resource(_hass):
        cleaned.append(True)

    monkeypatch.setattr(pkg, "async_remove_resource", fake_remove_resource)
    monkeypatch.setattr(pkg, "_UNLOAD_DRAIN_TIMEOUT", 0.05)

    await asyncio.wait_for(async_remove_entry(hass, entry), 2)
    assert cleaned, "card resource cleanup must run even when the release hangs"


async def test_remove_release_failure_notifies_user(hass, monkeypatch):
    """A release that fails on remove has no retry, so warn the user (CR)."""
    from homeassistant.exceptions import HomeAssistantError

    import custom_components.solar_surplus_charging as pkg
    from custom_components.solar_surplus_charging import async_remove_entry

    entry = await _setup(hass, battery_soc="90")
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    hass.states.async_set("switch.charger_stop", "on")

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    async def boom(call):
        raise HomeAssistantError("switch offline")

    hass.services.async_register("switch", "turn_off", boom)

    notes = []

    def fake_create(_hass, message, **kwargs):
        notes.append((message, kwargs.get("notification_id")))

    monkeypatch.setattr(pkg.persistent_notification, "async_create", fake_create)

    async def fake_remove_resource(_hass):
        return None

    monkeypatch.setattr(pkg, "async_remove_resource", fake_remove_resource)

    await async_remove_entry(hass, entry)
    assert notes, "a failed release on remove must notify the user"
    assert "switch.charger_stop" in notes[0][0]


async def test_remove_release_unconfirmed_notifies(hass, monkeypatch):
    """turn_off returning without the switch going off must still notify (CR)."""
    import custom_components.solar_surplus_charging as pkg
    from custom_components.solar_surplus_charging import async_remove_entry

    entry = await _setup(hass, battery_soc="90")
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    hass.states.async_set("switch.charger_stop", "on")

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    # turn_off succeeds but leaves the switch on (device didn't react).
    async def noop(call):
        return None

    hass.services.async_register("switch", "turn_off", noop)

    notes = []

    def fake_create(_hass, message, **kwargs):
        notes.append(message)

    monkeypatch.setattr(pkg.persistent_notification, "async_create", fake_create)

    async def fake_remove_resource(_hass):
        return None

    monkeypatch.setattr(pkg, "async_remove_resource", fake_remove_resource)

    await async_remove_entry(hass, entry)
    assert notes, "an unconfirmed release on remove must notify the user"


async def test_disabled_failed_release_is_stashed_for_remove(hass, monkeypatch):
    """A disable whose release fails stashes the switch so remove releases it (CR)."""
    from homeassistant.config_entries import ConfigEntryDisabler

    import custom_components.solar_surplus_charging as pkg
    from custom_components.solar_surplus_charging import async_remove_entry
    from custom_components.solar_surplus_charging.const import DOMAIN

    entry = await _setup(hass, battery_soc="90")
    controller = entry.runtime_data
    controller._paused = True
    controller._paused_stop = "switch.charger_stop"
    # The stop never confirms off, so the disable release fails and keeps ownership.
    hass.states.async_set("switch.charger_stop", "on")
    async_mock_service(hass, "switch", "turn_off")

    await hass.config_entries.async_set_disabled_by(
        entry.entry_id, ConfigEntryDisabler.USER
    )
    await hass.async_block_till_done()

    # The unreleased switch must be stashed for the removal hook.
    assert hass.data[DOMAIN].get(entry.entry_id) == "switch.charger_stop"

    turn_offs = async_mock_service(hass, "switch", "turn_off")

    async def fake_remove_resource(_hass):
        return None

    monkeypatch.setattr(pkg, "async_remove_resource", fake_remove_resource)
    await async_remove_entry(hass, entry)
    assert turn_offs, "remove must release the stash left by a failed disable release"
