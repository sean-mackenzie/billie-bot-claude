"""E1: commanded against measured wheel motion (SW §23.6, P-SAF-04, P-SAF-06, P-MOB-18; SVO-MOB-014, SVO-SAF-012 part; #73).

The measurements come from the encoder replies of the scripted peer; expected times are counted in 1/30 s cycles.
"""

import pytest

from billiebot_base import motor_driver_core as core
from billiebot_base.driver_config import MonitorLimits
from fakes import Rig, configuration

ZERO = b"m 0 0"
CYCLE = 1 / 30
FRAMES = CYCLE / 0.033                 # PID frames per cycle


def imposed(rig, left, right, cycles, act=None):
    """Turns the wheels by `left`, `right` counts per PID frame, whatever is commanded. Returns the reports."""
    rig.port.moving = False
    out = []
    for _ in range(cycles):
        rig.port.counts = [rig.port.counts[0] + left * FRAMES, rig.port.counts[1] + right * FRAMES]
        out.append(act() if act else rig.cycle())
    return out


def first(reports, code):
    return next((i for i, r in enumerate(reports) if r.events[code]), None)


def running(v=0.1, w=0.0):
    rig = Rig()
    rig.active(v, w, cycles=30)
    return rig


# ------------------------------------------------------------------------------- healthy operation
@pytest.mark.parametrize("v, w", [(0.2, 0.0), (0.1, 0.0), (-0.2, 0.0), (0.0, 0.8), (0.1, -0.6), (0.02, 0.0), (0.006, 0.0)])
def test_ideal_motion_starts_stops_and_reversals_raise_nothing(v, w):
    rig = Rig()
    rig.active(v, w, cycles=50)
    rig.drive(-v, -w, cycles=40)
    rig.drive(0.0, 0.0, cycles=20)
    rig.drive(v, w, cycles=20)
    rig.sup.standby()
    for _ in range(60):
        report = rig.cycle()
    assert set(report.events.values()) == {0} and not any(report.no_motion + report.tracking_fault + report.uncommanded)


# ----------------------------------------------------------------------------------- NOMOTION
@pytest.mark.parametrize("still, wheel", [((True, False), 0), ((False, True), 1), ((True, True), 0)])
def test_no_motion_is_a_fault_of_each_wheel_after_one_second(still, wheel):
    rig = running()
    target = rig.driver._sent[0].counts
    go = [0.0 if s else t for s, t in zip(still, target)]
    reports = imposed(rig, *go, 40, act=lambda: rig.drive(0.1))
    n = first(reports, core.FLT_NO_MOTION)
    assert 29 <= n <= 31                                             # 1.0 s of measured intervals, one cycle of sampling
    assert reports[n].no_motion == still and reports[n].state == core.INHIBITED and reports[n].wire_target == (0, 0)
    assert all(r.state == core.INHIBITED for r in reports[n:]) and rig.port.sent(b"m")[-1] == ZERO
    assert "motor power is not sensed" in " ".join(reports[n].reasons) and reports[n - 1].state == core.ACTIVE


def test_no_motion_thresholds_are_exact():
    limits = MonitorLimits()
    judge = core.MotorDriver._inconsistent
    assert judge(core.FLT_NO_MOTION, (6, 6), True, 0, 0.99, limits) and not judge(core.FLT_NO_MOTION, (5, 5), True, 0, 0.0, limits)
    assert not judge(core.FLT_NO_MOTION, (6, 6), True, 0, 1.0, limits)
    assert not judge(core.FLT_NO_MOTION, (6, 6), False, 0, 0.0, limits)                           # not acknowledged
    assert not judge(core.FLT_TRACK, (20, 20), True, 0, 36.0, limits) and judge(core.FLT_TRACK, (20, 20), True, 0, 36.01, limits)
    assert judge(core.FLT_TRACK, (20, 20), True, 0, -0.99, limits) and not judge(core.FLT_TRACK, (20, 20), True, 0, 0.0, limits)
    assert not judge(core.FLT_TRACK, (0, 0), True, 0, 50.0, limits)                               # that is UNCMD
    assert judge(core.FLT_TRACK, (0, 20), True, 0, 6.01, limits) and not judge(core.FLT_TRACK, (0, 20), True, 0, 6.0, limits)
    assert judge(core.FLT_UNCOMMANDED, (0, 0), False, 1, -3.0, limits) and not judge(core.FLT_UNCOMMANDED, (0, 0), True, 1, 2.99, limits)
    assert not judge(core.FLT_UNCOMMANDED, (0, 6), True, 0, 5.0, limits)


def test_a_slow_target_is_no_evidence_of_a_stall():
    rig = running(0.015)                                             # 5 counts/frame
    reports = imposed(rig, 0, 0, 60, act=lambda: rig.drive(0.015))
    assert first(reports, core.FLT_NO_MOTION) is None and reports[-1].state == core.ACTIVE


# -------------------------------------------------------------------------------------- TRACK
@pytest.mark.parametrize("factor", [(2.0, 1.0), (1.0, 2.0), (-1.0, 1.0), (1.0, -1.0), (-1.0, -1.0), (-0.1, 1.0)])
@pytest.mark.parametrize("v", [0.1, -0.1])
def test_overspeed_and_opposite_motion_of_one_wheel_are_faults_after_0_3_s(factor, v):
    rig = running(v)
    target = rig.driver._sent[0].counts
    reports = imposed(rig, *(f * t for f, t in zip(factor, target)), 20, act=lambda: rig.drive(v))
    n = first(reports, core.FLT_TRACK)
    assert 8 <= n <= 10
    assert reports[n].tracking_fault == tuple(f != 1.0 for f in factor) and reports[n].state == core.INHIBITED
    assert reports[n].wire_target == (0, 0) and all(r.state == core.INHIBITED for r in reports[n:])


def test_the_filtered_error_does_not_mask_or_replace_the_fault():
    """Opposite wheel errors cancel in a mean over the wheels, and a filter over time shows less than each interval."""
    rig = running(0.1)
    t = rig.driver._sent[0].counts[0]
    reports = imposed(rig, 2 * t, 0, 12, act=lambda: rig.drive(0.1))
    assert first(reports, core.FLT_TRACK) is not None and abs(sum(reports[7].tracking_error)) < 0.02


def test_motion_at_the_bound_is_no_fault():
    rig = running(0.1)
    t = rig.driver._sent[0].counts[0]
    reports = imposed(rig, 1.5 * t + 4, 1.5 * t + 4, 60, act=lambda: rig.drive(0.1))     # integer readings vary by one count
    assert first(reports, core.FLT_TRACK) is None and reports[-1].state == core.ACTIVE


# -------------------------------------------------------------------------------------- UNCMD
@pytest.mark.parametrize("speed", [(5, 0), (0, 5), (-5, -5), (40, 40)])
def test_motion_while_inhibited(speed):
    rig = Rig()
    rig.ready()
    reports = imposed(rig, *speed, 20)
    n = first(reports, core.FLT_UNCOMMANDED)
    assert 8 <= n <= 10 and reports[n].uncommanded == tuple(s != 0 for s in speed)
    text = " ".join(reports[n].reasons)
    assert "cannot remove motor power" in text and "physical intervention" in text
    assert rig.port.sent(b"m") == [ZERO, ZERO]                       # the zero is repeated once; never a target


def test_failure_to_stop_is_found_after_0_3_s_and_not_after_3_s():
    rig = running(0.1)
    rig.sup.standby()
    n = first(imposed(rig, 30, 30, 20), core.FLT_UNCOMMANDED)
    assert 9 <= n <= 11                                              # the interval that contains the zero is mixed


def test_motion_during_an_authorized_zero():
    rig = running(0.0)
    reports = imposed(rig, 5, 5, 20, act=lambda: rig.drive(0.0))
    n = first(reports, core.FLT_UNCOMMANDED)
    assert reports[n - 1].state == core.ACTIVE and reports[n].state == core.INHIBITED


def test_motion_is_still_measured_after_a_communication_fault():
    rig = running(0.1)
    rig.port.rules = [(lambda line: line.startswith(b"m"), "drop")]
    while rig.cycle().state != core.FAULT_COMM:
        rig.sup.lease()
        rig.sup.command(0.1)
    rig.port.rules = []
    reports = imposed(rig, 30, 30, 40)
    assert reports[-1].events[core.FLT_UNCOMMANDED] == 2 and reports[-1].state == core.FAULT_COMM


# --------------------------------------------------------------------- interrupted measurement windows
def test_unknown_samples_end_the_evidence_so_far():
    rig = running(0.1)
    t = rig.driver._sent[0].counts[0]
    drive = lambda: rig.drive(0.1)                                                                   # noqa: E731
    assert first(imposed(rig, 3 * t, t, 6, act=drive), core.FLT_TRACK) is None
    assert rig.driver._faults[core.FLT_TRACK][0].measured > 0.15
    rig.port.rules = [(lambda line: line == b"e", "drop")]
    imposed(rig, 3 * t, t, 2, act=drive)
    rig.port.rules = []
    imposed(rig, 3 * t, t, 1, act=drive)                             # its interval spans the gap: an average
    assert rig.driver._faults[core.FLT_TRACK][0].measured == 0.0
    assert first(imposed(rig, 3 * t, t, 8, act=drive), core.FLT_TRACK) is None
    assert first(imposed(rig, 3 * t, t, 2, act=drive), core.FLT_TRACK) is not None


def test_a_healthy_interval_clears():
    rig = running(0.1)
    t = rig.driver._sent[0].counts[0]
    for _ in range(6):
        reports = imposed(rig, 3 * t, t, 7, act=lambda: rig.drive(0.1)) + imposed(rig, t, t, 2, act=lambda: rig.drive(0.1))
    assert reports[-1].events[core.FLT_TRACK] == 0 and reports[-1].state == core.ACTIVE


def test_without_feedback_nothing_is_claimed():
    """Lost encoder replies end in FLT-BASE-COMM; no motion fault and no cessation is derived from them."""
    rig = running(0.1)
    rig.port.rules = [(lambda line: line == b"e", "drop")]
    reports = [rig.drive(0.1) for _ in range(20)]
    assert reports[-1].state == core.FAULT_COMM and set(reports[-1].events.values()) == {0}
    assert reports[-1].t - reports[-1].last_accepted_sample > 0.4


# ------------------------------------------------------------------------------------ recovery
def test_a_fault_needs_a_new_authorization_and_a_renewal_is_not_one():
    rig = running(0.1)
    t = rig.driver._sent[0].counts[0]
    imposed(rig, -t, t, 14, act=lambda: rig.drive(0.1))
    rig.port.moving = True
    n = len(rig.port.sent(b"m"))
    for _ in range(30):
        report = rig.drive(0.1)
    assert report.state == core.INHIBITED and rig.port.sent(b"m")[n:] == [] and not any(report.tracking_fault)
    rig.sup.standby()
    assert rig.drive(0.1, cycles=3).state == core.ACTIVE and report.events[core.FLT_TRACK] == 1


def test_a_new_authorization_is_refused_while_the_wheels_still_move():
    rig = Rig()
    rig.ready()
    imposed(rig, 10, 10, 15)
    rig.sup.standby()
    reports = imposed(rig, 10, 10, 10, act=lambda: rig.drive(0.1))
    assert all(r.state == core.INHIBITED for r in reports) and set(rig.port.sent(b"m")) == {ZERO}


def test_a_configuration_without_the_limits_reports_no_verdict():
    rig = Rig(configuration(monitor=None, motion_blocks=("not established",)))
    rig.ready()
    report = imposed(rig, 30, 30, 30)[-1]
    assert report.state == core.INHIBITED and not any(report.uncommanded) and report.measured_cpf[0] > 25


# ------------------------------------------------------------------------- evidence of the zero command
def test_zero_command_evidence_is_graded():
    rig = running(0.1)
    assert rig.drive(0.1).zero_command == core.ZERO_NOT_ISSUED
    rig.sup.standby()
    assert rig.cycle().zero_command == core.ZERO_ACKNOWLEDGED
    rig = running(0.1)
    rig.port.rules = [(lambda line: line == ZERO, "drop")]
    rig.sup.standby()
    assert rig.cycle().zero_command == core.ZERO_ISSUED              # no reply: nothing known about its execution
    rig.port.rules = []
    for _ in range(4):
        report = rig.cycle()
    assert report.zero_command >= core.ZERO_EXECUTED


def test_a_zero_of_an_earlier_stop_is_not_reported_for_a_later_one():
    """Found end to end (INC-4): stopped with an acknowledged zero, moving again, then a target written only in part."""
    rig = running(0.1)
    rig.sup.standby()
    assert rig.cycle().zero_command == core.ZERO_ACKNOWLEDGED
    rig.sup.standby()
    rig.drive(0.0, cycles=3)                                         # an arbiter's ramp begins with an authorized, acknowledged zero
    assert rig.drive(0.1, cycles=6).state == core.ACTIVE
    rig.port.rules = [(lambda line: line.startswith(b"m") and line != ZERO, ("short", 4))]
    report = rig.drive(0.1)
    assert report.state == core.FAULT_COMM and report.zero_command == core.ZERO_NOT_ISSUED
    assert rig.cycle().zero_command == core.ZERO_NOT_ISSUED


def test_the_step_bound_uses_the_configured_factor():
    for factor, start in ((2.0, 15), (1.0, 8)):
        rig = Rig(configuration(step_factor=factor))
        rig.ready()
        rig.sup.standby()
        assert abs(rig.drive(0.2).target.counts[0] - start) <= 1
