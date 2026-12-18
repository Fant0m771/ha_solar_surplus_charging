"""The pure control law (decide) — no Home Assistant needed."""

from custom_components.eveus_solar_surplus.const import Status
from custom_components.eveus_solar_surplus.coordinator import decide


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
    assert d(mode="off").status == Status.DISABLED.value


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
