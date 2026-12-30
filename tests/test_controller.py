"""The pure control law (decide) — no Home Assistant needed."""

from datetime import time as dtime

from custom_components.solar_surplus_charging.const import Status
from custom_components.solar_surplus_charging.coordinator import (
    auto_start_tick,
    decide,
    within_window,
)


def d(**kw):
    base = dict(
        mode="balance",
        enabled=True,
        soc=90.0,
        bp=0.0,
        pv=1000.0,
        charging=True,
        cur=16,
        lo=6,
        hard_max=25,
        phase=None,
        deadband=500.0,
        min_soc=80.0,
        soc_start=95.0,
        step_max=3,
        pv_threshold=300.0,
        phase_limit=4800.0,
        paused=False,
    )
    base.update(kw)
    return decide(**base)


def test_disabled():
    assert d(enabled=False).status == Status.DISABLED.value


def test_balance_floor_pauses_and_disables():
    r = d(mode="balance", soc=70, min_soc=80)
    assert r.status == Status.PAUSED_SOC.value
    assert r.pause is True and r.disable is True and r.notify is True


def test_balance_reduces_on_discharge():
    r = d(mode="balance", bp=1500, cur=16)  # over dead-band -> reduce, step capped at 3
    assert r.status == Status.ACTIVE.value
    assert r.current == 13


def test_balance_raises_on_surplus():
    r = d(mode="balance", bp=-1500, cur=16, hard_max=25)
    assert r.current == 19


def test_balance_balanced_in_deadband():
    assert d(bp=0).status == Status.BALANCED.value
    assert d(bp=400).status == Status.BALANCED.value  # below dead-band


def test_balance_releases_pause_carried_over_from_solar_only():
    # Paused in solar_only (stop switch on), user switches to balance above the
    # floor -> the pause must be lifted so the car can charge, not left engaged.
    r = d(mode="balance", soc=85, min_soc=80, paused=True, bp=0)
    assert r.pause is False


def test_balance_holds_pause_while_soc_unknown():
    # SOC unavailable: hold the carried-over pause, as solar_only does, rather
    # than releasing it without knowing the battery level.
    r = d(mode="balance", soc=None, paused=True)
    assert r.status == Status.PAUSED_SOC.value and r.pause is None


def test_nan_soc_is_treated_as_unknown():
    # A sensor reading "nan" reaches decide() as float("nan"); it must be held
    # as unknown, not released, in both modes (mirrors auto_start_tick).
    r = d(mode="balance", soc=float("nan"), paused=True)
    assert r.status == Status.PAUSED_SOC.value and r.pause is None
    r = d(mode="solar_only", soc=float("nan"), paused=True)
    assert r.status == Status.PAUSED_SOC.value and r.pause is None


def test_hard_cap():
    r = d(cur=30, hard_max=25, bp=0)
    assert r.current == 25 and r.status == Status.ACTIVE.value


def test_phase_protection():
    r = d(phase=5200, phase_limit=4800, cur=16, lo=6)
    assert r.status == Status.PHASE_LIMITED.value
    assert r.current == 14  # 16 - ceil(400/230)=2


def test_waiting_sun():
    assert d(pv=100, pv_threshold=300).status == Status.WAITING_SUN.value


def test_no_car():
    assert d(charging=False).status == Status.NO_CAR.value


def test_floor_lo_not_exceeded():
    r = d(mode="balance", bp=5000, cur=7, lo=6)
    assert r.current == 6  # never below lo


def test_solar_only_pauses_below_gate():
    r = d(mode="solar_only", soc=90, soc_start=95)  # gate = 93
    assert r.status == Status.PAUSED_SOC.value and r.pause is True


def test_solar_only_holds_inside_hysteresis():
    r = d(mode="solar_only", soc=94, soc_start=95, paused=True)
    assert r.status == Status.PAUSED_SOC.value and r.pause is None


def test_solar_only_lifts_and_regulates_on_recovery():
    r = d(mode="solar_only", soc=96, soc_start=95, paused=True, bp=-1500, cur=16)
    assert r.pause is False  # pause lifted
    assert r.current == 19  # and surplus consumed


def test_solar_only_regulates_when_soc_ok():
    r = d(mode="solar_only", soc=96, paused=False, bp=1000, cur=16)
    assert r.status == Status.ACTIVE.value
    assert r.current is not None and r.current < 16  # reduces to avoid discharge


def test_solar_only_never_disables():
    r = d(mode="solar_only", soc=50, soc_start=95)
    assert r.disable is False  # unlike balance, solar_only only pauses


# --- auto-start (edge-triggered) ---------------------------------------------


def a(**kw):
    base = dict(auto_start=True, enabled=False, armed=False, soc=90.0, threshold=90.0)
    base.update(kw)
    return auto_start_tick(**base)


def test_auto_start_arms_below_threshold():
    # Below the level it never enables, and it arms for the next crossing.
    assert a(soc=80, threshold=90) == (False, True)


def test_auto_start_fires_on_upward_crossing():
    # Armed (battery was below) and now at/above the level -> fire once.
    assert a(soc=92, threshold=90, armed=True) == (True, False)


def test_auto_start_does_not_fire_without_arming():
    # At/above the level but never dipped below (armed False) -> stay off.
    assert a(soc=92, threshold=90, armed=False) == (False, False)


def test_auto_start_respects_manual_off_at_full():
    # The bug: manual off while the battery sits above the level must stick.
    # After running above the level the flag is consumed (armed False), so the
    # off is not undone.
    assert a(enabled=False, armed=False, soc=100, threshold=90) == (False, False)


def test_auto_start_consumes_arm_while_running():
    # While the diversion runs above the level, a stray arm is cleared so a
    # later manual off is not immediately reversed.
    assert a(enabled=True, armed=True, soc=100, threshold=90) == (False, False)


def test_auto_start_re_enables_after_balance_self_disable():
    # Self-disable happens at the floor (below the level) -> arms; once the
    # battery recovers above the level it fires again.
    _, armed = a(enabled=True, armed=False, soc=70, threshold=90)  # floor
    assert armed is True
    assert a(enabled=False, armed=armed, soc=95, threshold=90) == (True, False)


def test_auto_start_ignores_unknown_soc():
    assert a(soc=None, armed=True) == (False, True)
    assert a(soc=None, armed=False) == (False, False)


def test_auto_start_ignores_non_finite_soc():
    # A "nan" sensor reading arrives here as NaN (float("nan")), which satisfies
    # neither comparison; treat it like unknown -> never enable, keep the arm.
    assert a(soc=float("nan"), armed=True) == (False, True)
    assert a(soc=float("nan"), armed=False) == (False, False)


def test_auto_start_off_never_fires_but_keeps_arm():
    # With the feature off it never enables, but a pending crossing is kept so
    # turning it on later behaves correctly.
    assert a(auto_start=False, armed=True, soc=95, threshold=90) == (False, True)


# --- time-window schedule ---


def test_within_window_normal_inside():
    assert within_window(dtime(12, 0), dtime(7, 0), dtime(23, 0)) is True


def test_within_window_normal_at_start_inclusive():
    assert within_window(dtime(7, 0), dtime(7, 0), dtime(23, 0)) is True


def test_within_window_normal_at_stop_exclusive():
    assert within_window(dtime(23, 0), dtime(7, 0), dtime(23, 0)) is False


def test_within_window_normal_outside():
    assert within_window(dtime(2, 0), dtime(7, 0), dtime(23, 0)) is False


def test_within_window_wrap_after_start():
    assert within_window(dtime(23, 30), dtime(22, 0), dtime(6, 0)) is True


def test_within_window_wrap_before_stop():
    assert within_window(dtime(2, 0), dtime(22, 0), dtime(6, 0)) is True


def test_within_window_wrap_in_gap():
    assert within_window(dtime(12, 0), dtime(22, 0), dtime(6, 0)) is False


def test_within_window_equal_always_on():
    assert within_window(dtime(3, 0), dtime(8, 0), dtime(8, 0)) is True


def test_scheduled_off_hands_off():
    r = d(scheduled_off=True)
    assert r.status == Status.SCHEDULED_OFF.value
    assert r.current is None
    assert r.pause is None  # not paused -> touch nothing
    assert r.disable is False


def test_scheduled_off_releases_pause():
    r = d(scheduled_off=True, paused=True)
    assert r.status == Status.SCHEDULED_OFF.value
    assert r.pause is False  # release the stop-switch so the charger can run


def test_scheduled_off_priority_over_soc_gate():
    r = d(mode="solar_only", soc=50, soc_start=95, scheduled_off=True)
    assert r.status == Status.SCHEDULED_OFF.value


def test_scheduled_off_ignored_when_disabled():
    assert d(enabled=False, scheduled_off=True).status == Status.DISABLED.value
