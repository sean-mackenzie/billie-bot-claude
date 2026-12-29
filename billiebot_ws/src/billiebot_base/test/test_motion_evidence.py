"""E1: what counts as sustained evidence of a motion fault (INC4-F06; P-SAF-04, P-MOB-18; SW §13.9, §23.6; SVO-MOB-014; #73).

One encoder count in one 1/30 s cycle is 0.99 counts per 33 ms frame. The tests set encoder counts, not speeds, so that
every measured value is one the encoder can produce.
"""

import math

import pytest

from billiebot_base import motor_driver_core as core
from billiebot_base.driver_config import MonitorLimits
from fakes import Rig

CYCLE, FRAME = 1 / 30, 0.033
ONE = FRAME / CYCLE                                                  # 0.99: one count per cycle in counts/frame
LIMITS = MonitorLimits()
E_LINE, M_LINE = (lambda line: line == b"e"), (lambda line: line.startswith(b"m") and line != b"m 0 0")


def running(v=0.1, w=0.0, cycles=30):
    rig = Rig()
    rig.active(v, w, cycles=cycles)
    rig.port.moving = False
    rig.port.counts = [float(int(c)) for c in rig.port.counts]
    return rig


def counted(rig, left, right, cycles, act):
    """`left`, `right`: encoder counts added before each cycle (whole numbers, or one per cycle)."""
    out = []
    for k in range(cycles):
        d = [x[k] if isinstance(x, (list, tuple)) else x for x in (left, right)]
        rig.port.counts = [c + x for c, x in zip(rig.port.counts, d)]
        out.append(act())
    return out


def first(reports, code):
    return next((i for i, r in enumerate(reports) if r.events[code]), None)


def target(rig):
    return rig.driver._sent[0].counts


def healthy(rig, i=0):
    return round(target(rig)[i] / ONE)                               # counts per cycle at the target


# -------------------------------------------------------------------------------------- opposite sign
@pytest.mark.parametrize("wheel", [0, 1])
@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("v", [0.015, 0.1])
def test_one_count_per_cycle_against_the_target_is_a_tracking_fault(wheel, sign, v):
    """INC4-F06, as reviewed: target +5, measured -0.99 counts/frame. P-SAF-04 states no dead band for the sign."""
    rig = running(sign * v)
    assert target(rig)[wheel] == sign * (5 if v == 0.015 else target(rig)[wheel] * sign)
    d = [healthy(rig, 0), healthy(rig, 1)]
    d[wheel] = -sign
    reports = counted(rig, *d, 14, lambda: rig.drive(sign * v))
    assert reports[3].measured_cpf[wheel] == pytest.approx(-sign * ONE, rel=1e-3)
    n = first(reports, core.FLT_TRACK)
    assert n is not None and 8 <= n <= 10
    assert reports[n].tracking_fault == tuple(i == wheel for i in (0, 1))
    assert reports[n].state == core.INHIBITED and reports[n].wire_target == (0, 0)


@pytest.mark.parametrize("d", [0, 1])
def test_a_slow_wheel_that_stands_or_creeps_forward_is_no_tracking_fault(d):
    rig = running(0.015)
    reports = counted(rig, d, d, 60, lambda: rig.drive(0.015))
    assert first(reports, core.FLT_TRACK) is None and reports[-1].state == core.ACTIVE


def test_an_edge_that_flickers_between_two_counts_is_no_opposite_motion():
    """A wheel at rest on an encoder edge reads +1, -1, +1. That is no sustained motion in either direction."""
    rig = running(0.015)
    edge = [1 if k % 2 else -1 for k in range(60)]
    assert first(counted(rig, edge, edge, 60, lambda: rig.drive(0.015)), core.FLT_TRACK) is None


def test_the_resolution_limit_of_slow_opposite_motion():
    """Less than one count per cycle gives intervals without a count, and those do not show a sign. Recorded as a limit of
    the measurement: about 3 mm/s at the wheel. At targets of 6 counts/frame and more NOMOTION covers it."""
    rig = running(0.015)
    creep = [-1 if k % 2 else 0 for k in range(60)]
    assert first(counted(rig, creep, creep, 60, lambda: rig.drive(0.015)), core.FLT_TRACK) is None
    rig = running(0.1)
    reports = counted(rig, creep, creep, 40, lambda: rig.drive(0.1))
    assert 29 <= first(reports, core.FLT_NO_MOTION) <= 31


def test_thresholds_and_equality():
    j = core.MotorDriver._inconsistent
    T, N, U = core.FLT_TRACK, core.FLT_NO_MOTION, core.FLT_UNCOMMANDED
    for s in (1, -1):
        for i in (0, 1):
            t = (s * 20, s * 20)
            assert not j(T, t, True, i, s * 36.0, LIMITS) and j(T, t, True, i, s * 36.01, LIMITS)          # 1.5 x 20 + 6
            assert not j(T, t, True, i, 0.0, LIMITS) and j(T, t, True, i, -s * 0.01, LIMITS)
            assert j(N, (s * 6, s * 6), True, i, s * 0.99, LIMITS) and not j(N, (s * 6, s * 6), True, i, s * 1.0, LIMITS)
            assert not j(N, (s * 5, s * 5), True, i, 0.0, LIMITS)
            assert j(U, (0, 0), True, i, s * 3.0, LIMITS) and not j(U, (0, 0), True, i, s * 2.99, LIMITS)
    assert not j(T, (0, 20), True, 0, -6.0, LIMITS) and j(T, (0, 20), True, 0, -6.01, LIMITS)              # zero has no opposite


# -------------------------------------------------------------------- healthy wheels that follow with a lag
@pytest.mark.parametrize("v, w", [(0.2, 0.0), (0.1, 0.0), (0.02, 0.0), (0.006, 0.0), (0.0, 0.8), (0.1, -0.6)])
@pytest.mark.parametrize("tau", [0.02, 0.08, 0.10])
def test_stops_and_reversals_with_a_lagging_wheel_raise_nothing(v, w, tau):
    """First-order lag, a scripted stand-in and no model of the motors. While a wheel still turns the old way after a
    reversal it opposes its target: a transient below 0.3 s, for these lags. From about 0.12 s a stop from 0.2 m/s takes
    longer than 0.3 s to fall below 3 counts/frame and is FLT-BASE-UNCMD; what the robot does is for SC-03 to measure."""
    rig = Rig()
    rig.ready()
    rig.port.moving, speed = False, [0.0, 0.0]

    def step(act):
        goal = rig.driver._in_force[0] if rig.driver._in_force else (0, 0)
        for i in (0, 1):
            speed[i] += (goal[i] - speed[i]) * (1 - math.exp(-CYCLE / tau))
            rig.port.counts[i] += speed[i] / ONE
        return act()
    rig.sup.standby()
    reports = []
    for s in (1, -1, 1, 0, -1, 1, 0):
        reports += [step(lambda: rig.drive(s * v, s * w)) for _ in range(40)]
    rig.sup.standby()
    reports += [step(rig.cycle) for _ in range(40)]
    assert set(reports[-1].events.values()) == {0}
    assert not any(any(r.no_motion + r.tracking_fault + r.uncommanded) for r in reports)


# --------------------------------------------------------------------------------- continuous evidence
def lose(rig, line, cycles, *d, act):
    rig.port.rules = [(line, "drop")]
    out = counted(rig, *d, cycles, act)
    rig.port.rules = []
    return out


def test_an_unknown_span_between_two_contradictions_is_not_bridged():
    """INC4-F06, as reviewed: 0.16 s of contradiction, 0.09 s without a usable interval, 0.14 s of contradiction."""
    rig = running(0.1)
    act, fast, ok = (lambda: rig.drive(0.1)), 3 * healthy(rig), healthy(rig)
    reports = counted(rig, fast, ok, 5, act) + lose(rig, E_LINE, 2, fast, ok, act=act) + counted(rig, fast, ok, 5, act)
    assert first(reports, core.FLT_TRACK) is None and reports[-1].state == core.ACTIVE
    more = counted(rig, fast, ok, 8, act)                            # 0.3 s of its own is a fault
    assert first(more, core.FLT_TRACK) is not None and more[-1].state == core.INHIBITED


@pytest.mark.parametrize("code, seconds", [(core.FLT_NO_MOTION, 1.0), (core.FLT_UNCOMMANDED, 0.3)])
def test_the_other_two_need_continuous_evidence_too(code, seconds):
    rig = running(0.1)
    if code == core.FLT_UNCOMMANDED:
        rig.sup.standby()
        act, d = rig.cycle, (10, 10)
        counted(rig, *d, 1, act)                                     # the interval that contains the zero command
    else:
        act, d = (lambda: rig.drive(0.1)), (0, 0)
    n = round(seconds * 30)
    part = round(0.6 * n)
    out = counted(rig, *d, part, act) + lose(rig, E_LINE, 2, *d, act=act) + counted(rig, *d, part, act)
    assert first(out, code) is None
    assert first(counted(rig, *d, n, act), code) is not None


def test_a_rejected_sample_breaks_the_evidence():
    """An impossible reply, and the next sample only a new reference: nothing was measured over the two intervals."""
    rig = running(0.1)
    act, fast, ok = (lambda: rig.drive(0.1)), 3 * healthy(rig), healthy(rig)
    out = counted(rig, fast, ok, 6, act)
    rig.port.rules = [(E_LINE, ("reply", b"900000 -900000\r\n"))]
    out += counted(rig, fast, ok, 1, act)
    rig.port.rules = []
    out += counted(rig, fast, ok, 7, act)
    assert out[6].sample.kind == "REJECTED" and out[7].sample.kind == "BASELINE" and out[8].sample.kind == "ACCEPTED"
    assert first(out, core.FLT_TRACK) is None
    assert first(counted(rig, fast, ok, 6, act), core.FLT_TRACK) is not None


def test_one_missed_poll_whose_interval_is_measured_as_a_whole_is_no_break():
    """The next reply covers both cycles: 67 ms with both boundaries. Otherwise an occasional lost reply would hide a stall."""
    rig = running(0.1)
    act, fast, ok = (lambda: rig.drive(0.1)), 3 * healthy(rig), healthy(rig)
    out = counted(rig, fast, ok, 5, act) + lose(rig, E_LINE, 1, fast, ok, act=act) + counted(rig, fast, ok, 5, act)
    n = first(out, core.FLT_TRACK)
    assert n is not None and 8 <= n <= 10


def test_unknown_evidence_does_not_clear_an_active_fault():
    rig = Rig()
    rig.ready()
    rig.port.moving = False
    out = counted(rig, 10, 10, 14, rig.cycle)
    assert any(out[-1].uncommanded)
    out = lose(rig, E_LINE, 3, 0, 0, act=rig.cycle)
    assert all(any(r.uncommanded) and r.state == core.INHIBITED for r in out)
    rig.port.rules = []
    out = counted(rig, 0, 0, 4, rig.cycle)                           # measured standing still: that clears it
    assert not any(out[-1].uncommanded)


def test_an_unacknowledged_target_is_no_evidence_for_or_against_a_stall():
    """P-MOB-18 speaks of an acknowledged target. Lost `OK`s interrupt the second that is required."""
    rig = running(0.1)
    act = lambda: rig.drive(0.1)                                                                     # noqa: E731
    out = counted(rig, 0, 0, 20, act) + lose(rig, M_LINE, 1, 0, 0, act=act) + counted(rig, 0, 0, 20, act)
    assert first(out, core.FLT_NO_MOTION) is None
    assert first(counted(rig, 0, 0, 14, act), core.FLT_NO_MOTION) is not None


@pytest.mark.parametrize("target_, acked, measured, expected", [
    ((20, 20), False, 0.0, None), ((20, 20), False, 5.0, False), ((5, 5), False, 0.0, False), ((20, 20), True, 0.0, True)])
def test_no_motion_verdict_without_an_acknowledgement(target_, acked, measured, expected):
    assert core.MotorDriver._inconsistent(core.FLT_NO_MOTION, target_, acked, 0, measured, LIMITS) is expected


# --------------------------------------------------------------------------- interval attribution, local reaction
def test_an_interval_with_the_old_and_the_new_target_accuses_neither():
    """Turning at 36 counts/frame: right for a target of 20, too fast for the new one of 8."""
    j = core.MotorDriver._inconsistent
    assert not j(core.FLT_TRACK, (25, 25), True, 0, 36.0, LIMITS) and j(core.FLT_TRACK, (8, 8), True, 0, 36.0, LIMITS)
    rig = running(0.1)
    rig.driver._span = [(((25, 25), True), False), (((8, 8), True), False)]              # under one authorization
    rig.driver._measured, rig.driver._last_accepted = (36.0, 36.0), rig.clock.t
    before = [w.measured for w in rig.driver._faults[core.FLT_TRACK]]
    rig.driver._monitor(CYCLE)
    assert before == [0.0, 0.0] == [w.measured for w in rig.driver._faults[core.FLT_TRACK]]


@pytest.mark.parametrize("d, code", [((0, 0), core.FLT_NO_MOTION), ((-1, -1), core.FLT_TRACK)])
def test_the_driver_stops_itself_in_the_cycle_that_finds_the_fault(d, code):
    """No supervisor takes part: the lease and the commands go on as before."""
    rig = running(0.1)
    out = counted(rig, *d, 40, lambda: rig.drive(0.1))
    n = first(out, code)
    assert out[n - 1].wire_target != (0, 0) and out[n].wire_target == (0, 0) and out[n].command_acknowledged
    assert all(not r.command_sent for r in out[n + 2:])
    assert out[n].t - out[n - 1].t < 1.2 * CYCLE
