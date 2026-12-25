"""E1: Motor Nano driver states and serial cycle on a controlled clock (SW §13.4, §13.9; #71).

SVO-MOB-006, -007, -008, -009, -010, -011, -018, -019; SVO-SAF-005, -007. The peer is fakes.FakeMotorPort.
"""

import re

import pytest

from billiebot_base import encoder as enc
from billiebot_base import motor_driver_core as core
from fakes import N, NEAR_DOG, R, TF, Rig, configuration

LEGAL = re.compile(rb"(b|e|r|m -?\d{1,5} -?\d{1,5})\Z")
ZERO = b"m 0 0"


def is_e(line):
    return line == b"e"


def is_m(line):
    return line.startswith(b"m ")


def only_legal(rig):
    assert all(LEGAL.match(line) for line in rig.port.sent()), rig.port.sent()


# --------------------------------------------------------------------------------------- start-up
def test_startup_order_and_timing():
    rig = Rig()
    t0 = rig.clock.t
    states = []
    while not states or states[-1] != core.INHIBITED:
        states.append(rig.cycle().state)
    assert [s for i, s in enumerate(states) if i == 0 or s != states[i - 1]] == [core.BOOT_WAIT, core.VERIFYING, core.INHIBITED]
    first = rig.port.lines[0]
    assert first[1] == b"b" and first[0] - t0 >= 3.0 and rig.opened == 1    # 2.5 s boot + 0.5 s silence
    for _ in range(30):
        rig.cycle()
    lines = rig.port.sent()
    assert lines[:5] == [b"b", b"e", b"e", b"e", b"r"]
    assert lines[5] == ZERO and lines[6:] == [b"e"] * len(lines[6:])        # one zero, then polling only
    assert rig.driver.encoder_reset == "done"
    only_legal(rig)


@pytest.mark.parametrize("noise", [b"I,1,2,3", b"\x00\xff", b"57600\r\n"])
def test_unsolicited_data_while_listening_fails_the_role_without_a_write(noise):
    rig = Rig()
    rig.until(core.VERIFYING)
    rig.cycle()
    rig.port.unsolicited = noise
    report = rig.until(core.FAULT_ROLE)
    assert report.role == core.ROLE_FAILED and "FLT-ROLE-MOTOR" in report.reasons[0]
    for _ in range(30):
        rig.cycle()
    assert rig.port.sent() == [] and rig.opened == 1


@pytest.mark.parametrize("request_line, answer", [
    (b"b", ("reply", b"115200\r\n")), (b"b", ("reply", b"Invalid Command\r\n")), (b"b", "drop"), (b"b", ("reply", b"57600\n")),
    (b"b", ("reply", b"57600\r\n57600\r\n")), (b"e", ("reply", b"1 2 3\r\n")), (b"e", ("reply", b"OK\r\n")), (b"e", "drop")])
def test_a_wrong_answer_ends_all_communication(request_line, answer):
    rig = Rig()
    rig.port.rules.append((lambda line: line == request_line, answer))
    report = rig.until(core.FAULT_ROLE)
    sent = len(rig.port.lines)
    for _ in range(60):
        report = rig.cycle()
    assert len(rig.port.lines) == sent and rig.port.sent(b"m") == rig.port.sent(b"r") == []
    assert report.state == core.FAULT_ROLE and not report.command_sent


def test_boot_output_is_discarded():
    rig = Rig()
    rig.cycle()
    rig.port.unsolicited = b"\x00garbage from the bootloader"
    rig.ready()


def test_encoders_are_not_reset_while_the_wheels_move():
    rig = Rig()
    rig.port.target, rig.port.t_last_m = (20, 20), rig.clock.t + 1000.0     # counts advance from the start
    rig.until(core.INHIBITED)
    assert rig.port.sent(b"r") == [] and "moving" in rig.driver.encoder_reset


def test_a_failed_encoder_reset_is_not_repeated():
    rig = Rig()
    rig.port.rules.append((lambda line: line == b"r", "drop"))
    rig.ready()
    assert rig.port.sent(b"r") == [b"r"] and "unconfirmed" in rig.driver.encoder_reset


def test_a_refused_open_is_not_retried():
    from billiebot_base.serial_port import PortError
    rig = Rig()

    def refuse():
        rig.opened += 1
        raise PortError("locked by another owner")
    rig.driver._open_port = refuse
    for _ in range(100):
        report = rig.cycle()
    assert rig.opened == 1 and report.state == core.CLOSED and "locked by another owner" in report.reasons[0]


# ------------------------------------------------------------------------------- active operation
def test_control_motion_with_exact_targets():
    rig = Rig()
    report = rig.active(0.20, 0.80, cycles=12)
    assert report.state == core.ACTIVE and report.command_sent and report.command_acknowledged and report.scaled
    assert report.target.counts == (18, 77) == report.wire_target           # AN-03 worked example
    assert rig.port.sent()[-2:] == [b"e", b"m 18 77"]                        # `e` then `m`, every cycle
    only_legal(rig)


def test_active_cycle_rate_is_30_hz():
    rig = Rig()
    rig.active(0.1, cycles=40)
    times = [t for t, line in rig.port.lines if line.startswith(b"m ")][-30:]
    assert (times[-1] - times[0]) / 29 == pytest.approx(1 / 30, rel=0.02)


@pytest.mark.parametrize("signs", [(1, 1), (-1, -1), (1, -1), (-1, 1)])
def test_signs_are_applied_once_at_the_wire_and_once_at_the_encoder(signs):
    """The firmware loop makes its own raw count follow the argument: signs do not change what the robot
    does, only the wire values, and the measured motion comes back in the wheel frame."""
    rig = Rig(configuration(motor_signs=signs, encoder_signs=signs))
    report = rig.active(0.1, 0.4, cycles=20)
    left, right = report.target.counts
    assert (left, right) == (12, 50)                                        # 0.038 m/s: 11.7; 0.162 m/s: 50.05
    assert report.wire_target == (signs[0] * left, signs[1] * right)
    assert report.measured_cpf == pytest.approx((left, right), abs=1.5)
    assert report.odometry.v > 0 and report.odometry.w > 0


def test_ramp_is_bounded_and_a_stop_is_immediate():
    rig = Rig()
    rig.active(0.2, cycles=12)
    targets = [int(line.split()[1]) for line in rig.port.sent(b"m")][1:]
    step = 0.0488334 * N * TF / (2 * 3.14159265 * R)                        # P-MOB-15 bound in counts
    assert targets[0] == 15 and targets[-1] == 62
    assert all(b - a <= step + 1 for a, b in zip(targets, targets[1:]))
    report = rig.drive(-0.2)                                                # reversal: ramped, not jumped
    assert 40 < report.target.counts[0] < 62
    report = rig.drive(0.0)
    assert report.wire_target == (0, 0) and report.state == core.ACTIVE     # an authorized zero, unslewed


def test_the_lease_envelope_and_the_configured_envelope_both_limit():
    rig = Rig()
    report = rig.active(0.2, cycles=12, envelope=NEAR_DOG)
    assert report.target.counts == (31, 31)                                 # 0.10 m/s = 30.9
    from dataclasses import replace
    wide = replace(NEAR_DOG, linear=5.0, wheel=5.0, angular=9.0)            # a lease above the configuration
    assert rig.drive(5.0, cycles=12, envelope=wide).target.counts == (31, 31)


def test_an_envelope_lowered_while_moving_is_obeyed_at_once():
    rig = Rig()
    rig.active(0.2, cycles=12)
    report = rig.drive(0.2, envelope=NEAR_DOG)
    assert report.target.counts == (31, 31)


def test_small_targets_are_reported_below_effective():
    rig = Rig()
    report = rig.active(0.006, cycles=4)
    assert report.target.counts == (2, 2) and report.target.below_min_effective
    report = rig.drive(0.001)
    assert report.wire_target == (0, 0) and report.target.below_min_effective


# --------------------------------------------------------------------------- loss of authority
@pytest.mark.parametrize("how", ["revoke", "silence", "publisher", "malformed", "command_silence"])
def test_authority_loss_sends_zero_within_one_cycle_then_no_m(how):
    rig = Rig()
    rig.active(0.2, cycles=12)
    n = len(rig.port.lines)
    lost = rig.clock.t
    if how == "revoke":
        rig.sup.standby()
    elif how == "publisher":
        rig.gate.set_publishers(2, 1)
    elif how == "malformed":
        rig.sup.lease(validity=float("nan"))
    elif how == "command_silence":
        lost += 0.25 - 1 / 30
        for _ in range(8):
            rig.sup.lease()
            rig.cycle()
    else:
        lost += 0.25 - 1 / 30                                               # the command expires before the lease
    for _ in range(20):
        report = rig.cycle()
    after = rig.port.lines[n:]
    zeros = [t for t, line in after if line == ZERO]
    assert len(zeros) == 1 and zeros[0] - lost <= 1 / 30 + 0.021
    assert after[-1][1] == b"e" and report.state == core.INHIBITED and report.reasons
    assert not [line for t, line in after if line.startswith(b"m ") and t > zeros[0]]
    assert rig.port.target == (0, 0)


def test_expiry_during_the_encoder_transaction_prevents_the_target():
    """The lease is valid when the cycle starts and has expired when the reply arrives."""
    rig = Rig()
    rig.active(0.2, cycles=12)
    rig.port.rules.append((is_e, ("delay", 0.015)))
    rig.sup.lease(validity=0.010)
    rig.sup.command(0.2)
    n = len(rig.port.lines)
    report = rig.cycle()
    assert [line for _, line in rig.port.lines[n:]] == [b"e", ZERO]
    assert report.state == core.INHIBITED


def test_expiry_while_waiting_for_a_quiet_line_prevents_the_target():
    rig = Rig()
    rig.active(0.2, cycles=12)
    rig.port.rules.append((is_e, "drop"))
    rig.sup.lease(validity=0.030)
    rig.sup.command(0.2)
    n = len(rig.port.lines)
    rig.cycle()
    assert [line for _, line in rig.port.lines[n:]] == [b"e", ZERO]


def test_reauthorization_starts_from_standstill():
    rig = Rig()
    rig.active(0.2, cycles=12)
    rig.sup.standby()
    for _ in range(5):
        rig.cycle()
    report = rig.drive(0.2)
    assert report.state == core.ACTIVE and report.target.counts == (15, 15)


@pytest.mark.parametrize("block", ["no accepted signs"])
def test_permanent_blocks_keep_the_driver_inhibited_whatever_the_lease(block):
    rig = Rig(configuration(motion_blocks=(block,)))
    report = rig.active(0.2, cycles=60)
    assert report.state == core.INHIBITED and block in report.reasons
    assert rig.port.sent(b"m") == [ZERO] and report.decision.lease_valid


def test_an_expired_override_ends_motion_without_changing_a_value():
    wall = [0.0]
    rig = Rig(configuration(override_expires=1000.0), wall=lambda: wall[0])
    assert rig.active(0.1).state == core.ACTIVE
    wall[0] = 1000.0
    report = rig.drive(0.1)
    assert report.state == core.INHIBITED and any("CND-CFG-EXPIRED" in r for r in report.reasons)
    assert rig.port.sent()[-2] == ZERO or rig.port.sent()[-1] == ZERO


# ------------------------------------------------------------------------------ communication
@pytest.mark.parametrize("failing", [is_e, is_m])
def test_five_failures_of_one_type_fault_although_the_other_succeeds(failing):
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules.append((failing, "drop"))
    states = [rig.drive(0.1).state for _ in range(8)]
    assert states.index(core.FAULT_COMM) == 4                               # the fifth consecutive failure
    n = len(rig.port.lines)
    for _ in range(30):
        report = rig.drive(0.1)
    after = [line for _, line in rig.port.lines[n:]]
    assert set(after) == {b"e"} and "FLT-BASE-COMM" in report.reasons[0]    # polling only, no recovery
    assert rig.port.sent(b"m")[-1] == ZERO and rig.opened == 1


def test_fewer_failures_recover():
    rig = Rig()
    rig.active(0.1, cycles=12)
    base = len(rig.port.lines)
    rig.port.rules = [(lambda line: is_e(line) and base <= len(rig.port.lines) <= base + 8, "drop")]
    for _ in range(3):
        rig.drive(0.1)
    rig.port.rules = []
    for _ in range(10):
        report = rig.drive(0.1)
    assert report.state == core.ACTIVE and report.counters.reply_timeouts >= 3 and rig.driver._fail["COUNTS"] == 0


def test_a_late_acknowledgement_is_not_taken_for_the_next_one():
    """The `OK` of an earlier `m` arrives inside the window of a later one that is never answered."""
    rig = Rig()
    rig.active(0.1, cycles=12)
    acked = []
    rig.port.rules = [(is_m, ("delay", 0.030))]                       # every reply misses its 20 ms window
    for _ in range(8):
        acked.append(rig.drive(0.1).command_acknowledged)
    assert not any(acked) and rig.driver.state == core.FAULT_COMM
    assert rig.driver.counters.late_replies >= 3


def test_an_ambiguous_encoder_reply_is_not_a_measurement():
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules = [(lambda line, k=[0]: is_e(line) and (k.__setitem__(0, k[0] + 1) or k[0] == 1), "drop")]
    first = rig.drive(0.1)
    assert first.sample is None and first.odometry is None and first.measured_cpf is None
    second = rig.drive(0.1)                                                 # answered, but by which request?
    assert second.sample.kind == enc.AMBIGUOUS and second.odometry is None
    assert second.counters.ambiguous_replies == 1
    third = rig.drive(0.1)
    assert third.sample.kind == enc.ACCEPTED and third.sample.dt == pytest.approx(0.1, abs=0.02)
    assert third.measured_cpf == pytest.approx((31, 31), abs=1.5)           # covers the whole interval


@pytest.mark.parametrize("reply", [b"12\r\n", b"1 2 3\r\n", b"\xff\xfe\r\n", b"OK\r\n", b"Invalid Command\r\n", b"x" * 90 + b"\r\n"])
def test_unusable_encoder_replies_are_counted_and_never_measured(reply):
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules = [(is_e, ("reply", reply))]
    report = rig.drive(0.1)
    assert report.sample is None and report.odometry is None
    c = report.counters
    assert c.malformed_replies + c.unexpected_replies >= 1 and c.reply_timeouts == 1


def test_an_incomplete_write_is_not_a_delivered_zero():
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.sup.standby()
    rig.port.rules = [(lambda line: line == ZERO, ("short", 3))]
    report = rig.cycle()
    assert not report.command_sent and report.zero_unconfirmed and report.counters.write_failures == 1
    for _ in range(3):
        report = rig.cycle()
    assert not report.zero_unconfirmed and rig.port.target == (0, 0)
    assert rig.port.sent(b"m")[-1] == ZERO


def test_an_incomplete_target_is_followed_by_a_zero():
    """`m 31 3` instead of `m 31 31` is a turn: the fragment is ended and zeroed before anything else."""
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules = [(is_m, ("short", 6))]
    report = rig.drive(0.1)
    assert not report.command_sent and report.state == core.INHIBITED
    n = len(rig.port.lines)
    rig.drive(0.1)
    assert [line for _, line in rig.port.lines[n:n + 2]] == [b"m 31 3", ZERO]
    assert rig.port.lines[n + 1][0] - rig.port.lines[n][0] < 0.001
    assert rig.drive(0.1, cycles=12).state == core.ACTIVE


def test_an_unacknowledged_zero_is_repeated_only_up_to_the_fault():
    rig = Rig()
    rig.active(0.1, cycles=12)
    n = len(rig.port.sent(b"m"))
    rig.port.rules = [(is_m, "drop")]
    rig.sup.standby()
    for _ in range(40):
        report = rig.cycle()
    assert report.state == core.FAULT_COMM and len(rig.port.sent(b"m")) - n == 6   # five and the fault's own attempt


@pytest.mark.parametrize("state", ["active", "inhibited", "verifying"])
def test_device_loss_is_terminal(state):
    rig = Rig()
    if state == "active":
        rig.active(0.1, cycles=12)
    elif state == "inhibited":
        rig.ready()
    else:
        rig.until(core.VERIFYING)
    rig.port.rules = [(lambda line: True, ("raise", None))]
    report = rig.until(core.FAULT_COMM, 60)
    assert rig.port.closed and rig.opened == 1 and "not reopened" in report.reasons[0]
    for _ in range(30):
        assert rig.drive(0.1).state == core.FAULT_COMM
    assert rig.opened == 1


# ------------------------------------------------------------------------------------ resets
def test_a_device_reset_faults_and_stops_all_motor_commands():
    rig = Rig()
    rig.active(0.2, cycles=60)
    m = len(rig.port.sent(b"m"))
    rig.port.counts, rig.port.target = [0.0, 0.0], (0, 0)
    report = rig.drive(0.2)
    assert report.state == core.FAULT_RESET and "FLT-BASE-RESTART" in report.reasons[0]
    assert report.odometry is None and report.odometry_discontinuity and report.resets_detected == 1
    for _ in range(30):
        report = rig.drive(0.2)
    assert len(rig.port.sent(b"m")) == m and report.state == core.FAULT_RESET and report.odometry is None


def test_an_impossible_delta_is_rejected_flagged_and_recovered():
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules = [(is_e, ("reply", b"100000 100000\r\n"))]
    report = rig.drive(0.1)
    assert report.sample.kind == enc.REJECTED and report.odometry is None and report.odometry_discontinuity
    assert report.rejected_samples == 1 and report.state == core.ACTIVE
    rig.port.rules = []
    report = rig.drive(0.1)
    assert report.sample.kind == enc.BASELINE and report.odometry is None and report.measured_cpf is None
    report = rig.drive(0.1)
    assert report.odometry is not None and report.odometry_discontinuity                  # the loss stays flagged
    assert report.measured_cpf == pytest.approx((31, 31), abs=1.5)
    for k in range(5):
        rig.port.rules = [(is_e, ("reply", b"%d 0\r\n" % (10**6 * (k + 1))))]
        report = rig.drive(0.1)
    assert report.state == core.FAULT_COMM and "rejected" in report.reasons[0]


# ----------------------------------------------------------------------------------- monitors
def test_no_motion_is_suspected_after_one_second():
    rig = Rig()
    rig.active(0.0, cycles=3)
    rig.port.moving = False
    flags = [rig.drive(0.1).no_motion_suspected for _ in range(45)]
    assert not any(flags[:28]) and flags[-1]


def test_motion_with_a_zero_target_is_flagged():
    rig = Rig()
    rig.ready()
    rig.port.target, rig.port.t_last_m = (10, 10), rig.clock.t + 1000.0
    reports = [rig.cycle() for _ in range(20)]
    assert not reports[5].motion_while_inhibited and reports[-1].motion_while_inhibited


def test_tracking_error_is_target_minus_measured():
    rig = Rig()
    rig.active(0.1, cycles=30)
    rig.port.moving = False
    for _ in range(20):
        report = rig.drive(0.1)
    assert report.tracking_error == pytest.approx((0.1, 0.1), abs=0.004)


def test_shutdown_sends_a_last_zero_only_when_moving():
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.driver.close()
    assert rig.port.sent()[-1] == ZERO and rig.port.closed
    rig = Rig()
    rig.ready()
    n = len(rig.port.lines)
    rig.driver.close()
    assert len(rig.port.lines) == n and rig.port.closed
