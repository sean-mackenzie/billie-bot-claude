"""E1 regressions of the gaps found at the INC-5 baseline 0c8494d (#44, #90; OD-INC5-01, -03). Each failed there."""

import pytest

from billiebot_safety import supervisor_core as core
from world import GW, MAN, World


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def _power(w, measured_at, **over):
    """One power status whose measurement was taken at `measured_at`, however often it is repeated."""
    from billiebot_interfaces import msg
    w.power_n += 1
    m = msg.PowerStatus(validity=1, calibration_basis=1, calibrated=True, policy_established=True, history_established=True, policy_state=1,
                        measurement_age=w.t - measured_at, filtered_voltage=11.8, instance_id=w.monitor, status_sequence=w.power_n,
                        measurement_known=True, measurement_instance="sensor-1", measurement_generation=1, measurement_sequence=round(measured_at * 1000))
    for k, v in over.items():
        setattr(m, k, v)
    w.s.on_power(w.stamp(m, measured_at), w.t)


def test_an_invalid_status_with_a_repeated_measurement_stamp_is_not_hidden(w):
    """The measurement stamp does not advance when validity is lost; the status must still take effect at the next cycle."""
    w.moving(MAN)
    w.silent.add("power")
    at = w.t
    _power(w, at)
    w.run(0.1)
    _power(w, at, validity=3, filtered_voltage=float("nan"))
    w.run(0.11)
    assert not w.s.authorized and "CND-PWR-INVALID" in w.s.stop.cause


def test_the_measurement_ages_between_two_statuses(w):
    """0.9 s old at receipt and silent afterwards: 1.0 s is reached 0.1 s later, not when the status watchdog ends at 2.0 s."""
    w.moving(MAN)
    w.silent.add("power")
    t0 = w.t
    _power(w, t0 - 0.9)
    while w.s.authorized and w.t < t0 + 3.0:
        w.run(0.01)
    assert w.t - t0 <= 0.1 + 0.1 + 0.011


@pytest.mark.parametrize("over", [dict(validity=0), dict(validity=2), dict(validity=3), dict(validity=4), dict(calibration_basis=0, calibrated=False),
                                  dict(policy_established=False), dict(policy_state=0)])
def test_a_critical_battery_is_not_cleared_without_affirmative_recovery(w, over):
    w.moving(MAN)
    w.over["power"].update(policy_state=3, critical_latched=True)
    w.run(0.4)
    assert core.FLT_POWER in w.s.state.latches
    w.over["power"].clear()
    w.over["power"].update(over)
    w.run(1.0)
    cleared, refused, _ = w.s.clear(GW, w.sid, [core.FLT_POWER], w.t)
    assert not cleared and refused and core.FLT_POWER in w.s.state.latches


def test_a_latched_code_without_a_known_recovery_rule_is_not_cleared(w):
    """`cause` returned '' (cause gone) for every code it does not know."""
    w.ready()
    w.s.request_stop("any_node", "test", "FLT-NOT-KNOWN", w.t)
    assert w.s.mode == core.FAULT_LATCHED
    assert w.s.cause("FLT-NOT-KNOWN", w.t) or set(w.s.state.latches) <= set(core.TEXT)
