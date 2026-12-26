"""E1: Motor Nano driver states and serial cycle on a controlled clock (SW §13.4, §13.9; #71).

SVO-MOB-006, -007, -008, -009, -010, -011, -018, -019; SVO-SAF-005, -007. The peer is fakes.FakeMotorPort.
"""

import re
from dataclasses import replace

import pytest

from billiebot_base import encoder as enc
from billiebot_base import motor_driver_core as core
from fakes import N, NEAR_DOG, NORMAL, R, TF, Rig, configuration, revb_parse
from fakes import ZERO as HOLD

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


def test_a_lost_encoder_reply_leaves_a_gap_and_the_next_covers_it():
    """The `OK` in between shows that the lost reply will not come any more, so the next one is the current one."""
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules = [(lambda line, k=[0]: is_e(line) and (k.__setitem__(0, k[0] + 1) or k[0] == 1), "drop")]
    first = rig.drive(0.1)
    assert first.sample is None and first.odometry is None and first.measured_cpf is None
    second = rig.drive(0.1)
    assert second.sample.kind == enc.ACCEPTED and second.sample.dt == pytest.approx(0.085, abs=0.02)
    assert second.measured_cpf == pytest.approx((31, 31), abs=1.5)          # covers the whole interval


def test_an_ambiguous_encoder_reply_is_not_a_measurement():
    """In a fault no `m` may be sent, so nothing can show which of two polls was answered."""
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules = [(is_e, "drop")]
    rig.until(core.FAULT_COMM, 8)
    rig.cycle()
    rig.port.rules = []
    for _ in range(3):
        report = rig.cycle()
        assert report.sample.kind == enc.AMBIGUOUS and report.odometry is None and report.measured_cpf is None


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


# -- incomplete writes (INC3-F01). What a fragment does is computed from the RevB parser rules in fakes.revb_parse,
# not with the driver's own classification.
TARGETS = {"m 31 31": (0.1, 0.0), "m -31 -31": (-0.1, 0.0), "m 0 48": (0.0775, 0.5), "m -24 24": (0.0, 0.5), "m 48 0": (0.0775, -0.5)}
CUTS = [(line, k) for line in TARGETS for k in range(1, len(line) + 1)]       # the last one lacks only the CR


def moves(fragment):
    cmd, *args = revb_parse(fragment)
    return cmd == b"m" and args != [0, 0]


def cut_target(line, k, action="short"):
    """A driver that was executing `line` and whose next one was cut after k bytes; the marks after the cut."""
    rig = Rig()
    assert rig.active(*TARGETS[line], cycles=12).wire_target == tuple(map(int, line.split()[1:]))
    rig.port.rules = [(is_m, (action, k))]
    rig.sup.lease()
    rig.sup.command(*TARGETS[line])
    return rig, rig.cycle()


@pytest.mark.parametrize("line, k", CUTS)
@pytest.mark.parametrize("after", ["revocation", "expiry", "publisher", "shutdown"])
def test_a_cut_target_is_never_executed_after_authority_ended(line, k, after):
    """Every byte boundary. A fragment that would move a wheel stays unterminated for the life of the process: no
    zero, no poll, no retry, no last line at shutdown; the unconfirmed zero is reported. Another one is ended as
    `m 0 0`, and the zero after it is confirmed by its own reply."""
    rig, report = cut_target(line, k)
    fragment = line.encode()[:k]
    assert rig.port._rx == fragment and not report.command_sent and not report.command_acknowledged and report.zero_unconfirmed
    assert report.counters.write_failures == 1
    n, w = len(rig.port.executed), len(rig.port.written)
    reports = []
    if after == "shutdown":
        rig.driver.close()
        assert rig.port.closed
    else:
        if after == "revocation":
            rig.sup.standby()
        elif after == "publisher":
            rig.gate.set_publishers(2, 1)
        else:
            rig.clock.t += 0.30                                             # P-SAF-02
        reports = [rig.cycle() for _ in range(20)]
    executed = rig.port.executed[n:]
    assert all(args == [0, 0] for _, cmd, *args in executed if cmd == b"m"), executed
    if moves(fragment):
        assert rig.port.written[w:] == [] and rig.port._rx == fragment
        for r in reports:
            assert r.state == core.FAULT_COMM and r.zero_unconfirmed and not r.command_acknowledged and not r.command_sent
            assert "FLT-BASE-COMM" in r.reasons[0] and f"`{fragment.decode()}`" in r.reasons[0] and "not acknowledged" in r.reasons[-1]
    else:
        assert executed[-1][1:] == (b"m", 0, 0) or after != "shutdown"
        for r in reports[1:]:
            assert r.state == core.INHIBITED and not r.zero_unconfirmed
        assert rig.port.target == (0, 0)


@pytest.mark.parametrize("line, k", [("m 31 31", 4), ("m 31 31", 7), ("m -31 -31", 4), ("m 0 48", 5)])
def test_a_moving_fragment_is_terminal_even_with_authority(line, k):
    """No automatic resumption into uncertain framing: not with the running grant, not with a new authorization."""
    rig, _ = cut_target(line, k)
    w = len(rig.port.written)
    for _ in range(15):
        assert rig.drive(0.1).state == core.FAULT_COMM
    rig.sup.standby()
    for _ in range(15):
        report = rig.drive(0.1)
    rig.driver.close()
    assert report.state == core.FAULT_COMM and rig.port.written[w:] == [] and rig.opened == 1 and rig.port.closed


def test_the_reviewed_sequence_reports_no_confirmed_zero():
    """`m 31 31` cut to `m 31`, authority revoked, and every later `m 0 0` without its reply (INC3-F01 as reported)."""
    rig, _ = cut_target("m 31 31", 4)
    rig.sup.standby()
    n = len(rig.port.lines)
    rig.port.rules = [(lambda line: line == ZERO, "drop")]
    for _ in range(10):
        report = rig.cycle()
        assert not report.command_acknowledged and report.zero_unconfirmed
    assert [line for _, line in rig.port.lines[n:] if line != ZERO] == []


def test_a_harmless_fragment_is_survived():
    """`m ` and `m -` can only run as zero: ended, zeroed, confirmed, and then a running grant continues."""
    for line, k in (("m 31 31", 2), ("m -31 -31", 3), ("m 0 48", 4)):
        rig, report = cut_target(line, k)
        assert report.state == core.INHIBITED
        n = len(rig.port.executed)
        report = rig.drive(0.1)
        assert [e[1:] for e in rig.port.executed[n:n + 2]] == [(b"m", 0, 0)] * 2 and not report.zero_unconfirmed
        assert rig.drive(0.1, cycles=12).wire_target == (31, 31)


@pytest.mark.parametrize("line, k", [("m 31 31", 2), ("m -31 -31", 3), ("m 0 48", 4)])
def test_the_reply_to_a_harmless_fragment_does_not_confirm_the_zero(line, k):
    """The CR that ends the fragment is answered, the zero after it is not."""
    rig, _ = cut_target(line, k)
    rig.sup.standby()
    rig.port.rules = [(lambda x: x == ZERO, "drop")]
    report = rig.cycle()
    assert rig.port.target == (0, 0) and report.command_sent and not report.command_acknowledged and report.zero_unconfirmed
    rig.port.rules = []
    for _ in range(2):
        report = rig.cycle()
    assert not report.zero_unconfirmed


@pytest.mark.parametrize("what", ["target", "zero"])
def test_a_write_of_no_byte_leaves_the_link_aligned(what):
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules = [((is_m if what == "target" else lambda line: line == ZERO), ("short", 0))]
    if what == "zero":
        rig.sup.standby()
    first = rig.cycle() if what == "zero" else rig.drive(0.1)
    assert first.state == core.INHIBITED and first.zero_unconfirmed and not first.command_sent and first.counters.write_failures == 1
    n = len(rig.port.lines)
    rig.sup.standby()
    second = rig.cycle()
    assert rig.port.lines[n][1] == ZERO and second.command_acknowledged and not second.zero_unconfirmed


@pytest.mark.parametrize("k", range(1, 6))
@pytest.mark.parametrize("lost_reply", [False, True])
def test_a_cut_zero_is_confirmed_only_by_its_own_reply(k, lost_reply):
    """The fragment of a zero, ended by the next line, answers `OK` itself. With the reply to the complete zero lost,
    that one `OK` confirms nothing."""
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.sup.standby()
    rig.port.rules = [(lambda line: line == ZERO, ("short", k))]
    n = len(rig.port.executed)
    first = rig.cycle()                                                     # the poll after it ends the fragment
    assert not first.command_sent and not first.command_acknowledged and first.zero_unconfirmed
    assert [d for _, d in rig.port.written][-3 + (k == 1):] == [ZERO[:k]] + [b"\r"] * (k > 1) + [b"e\r"]
    assert [e[1:] for e in rig.port.executed[n:]] == [(b"m", 0, 0)] * (k > 1) + [(b"e", 0, 0)]
    if lost_reply:
        rig.port.rules = [(lambda line: line == ZERO, "drop")]
    report = rig.cycle()
    assert all(e[1:] == (b"m", 0, 0) for e in rig.port.executed[n:] if e[1] == b"m") and rig.port.target == (0, 0)
    assert report.command_acknowledged is (not lost_reply) and report.zero_unconfirmed is lost_reply
    rig.port.rules = []
    for _ in range(2):                                                      # the first OK may be the lost one, late
        report = rig.cycle()
    assert not report.zero_unconfirmed


@pytest.mark.parametrize("k", range(0, 6))
def test_repeated_cut_zeros_end_in_the_fault_with_bounded_writes(k):
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.sup.standby()
    w = len(rig.port.written)
    rig.port.rules = [(lambda line: line.endswith(ZERO), ("short", k)) for _ in range(12)]
    for _ in range(12):
        report = rig.cycle()
    assert report.state == core.FAULT_COMM and report.zero_unconfirmed and not report.command_acknowledged
    assert len([d for _, d in rig.port.written[w:] if b"m" in d]) <= 6          # five and the fault's own attempt
    assert all(e[2:] == (0, 0) for e in rig.port.executed if e[1] == b"m" and e[0] > rig.port.written[w - 1][0])


def test_a_cut_poll_is_replaced_by_the_zero():
    """One letter is not a fragment that can move anything: the next request takes its place in the parser."""
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules = [(is_e, ("short", 1))]
    rig.sup.lease(validity=0.015)                                           # ends while the poll is being written
    rig.sup.command(0.1)
    n = len(rig.port.executed)
    report = rig.cycle()
    assert [e[1:] for e in rig.port.executed[n:]] == [(b"m", 0, 0)] and report.command_acknowledged and not report.zero_unconfirmed


def test_an_indeterminate_write_is_followed_by_nothing():
    """The write fails after an unknown number of bytes: by loss of the port, or by any other error."""
    rig, report = cut_target("m 31 31", 4, "vanish")
    w = len(rig.port.written)
    assert report.state == core.FAULT_COMM and report.zero_unconfirmed and rig.port.closed
    rig.driver.close()
    assert len(rig.port.written) == w
    rig = Rig()
    rig.active(0.1, cycles=12)
    write = rig.port.write

    def broken(data, timeout):
        if data.startswith(b"m"):
            write(data[:4], timeout)
            raise ValueError("internal error")
        return write(data, timeout)
    rig.port.write = broken
    with pytest.raises(ValueError):
        rig.drive(0.1)
    w = len(rig.port.written)
    rig.driver.close()                                                      # what the serial thread's `finally` does
    assert len(rig.port.written) == w and rig.port._rx == b"m 31" and rig.port.closed


def test_a_cr_lost_on_the_way_is_not_taken_for_a_confirmed_zero():
    """The host wrote the whole line, the device received it without its CR: unlike a short write the host cannot
    know. The missing reply makes the next `OK` ambiguous, so the zero that was merged into the old, then authorized
    line is sent again and only the second one counts."""
    rig, report = cut_target("m 31 31", 7, "lose")
    assert report.command_sent and not report.command_acknowledged and report.counters.write_failures == 0
    rig.sup.standby()
    n = len(rig.port.executed)
    first, second = rig.cycle(), rig.cycle()
    assert not first.command_acknowledged and first.zero_unconfirmed
    assert second.command_acknowledged and not second.zero_unconfirmed and rig.port.target == (0, 0)
    assert rig.port.executed[n][1:] == (b"m", 31, 31)                       # the LIMIT: the merged line ran once


@pytest.mark.parametrize("delay", [0.022, 0.032, 0.040])
def test_the_late_reply_to_a_target_does_not_confirm_the_zero(delay):
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules = [(lambda line: is_m(line) and line != ZERO, ("delay", delay)), (lambda line: line == ZERO, "drop")]
    rig.drive(0.1)
    rig.sup.standby()
    for _ in range(3):
        report = rig.cycle()
        assert not report.command_acknowledged and report.zero_unconfirmed
    rig.port.rules = []
    for _ in range(2):
        report = rig.cycle()
    assert not report.zero_unconfirmed and rig.port.target == (0, 0)


def test_an_extra_acknowledgement_makes_the_next_one_ambiguous():
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.port.rules = [(is_e, ("extra", b"OK\r\n"))]
    rig.drive(0.1)
    rig.port.rules = []
    rig.sup.standby()
    first, second = rig.cycle(), rig.cycle()
    assert first.command_sent and not first.command_acknowledged and rig.port.target == (0, 0)
    assert second.command_acknowledged and not second.zero_unconfirmed


@pytest.mark.parametrize("reset_at_open", [True, False])
def test_the_next_process_depends_on_the_reset_at_open(reset_at_open):
    """LIMIT of INC3-F01, not a wanted behaviour. A new process cannot know of a fragment left by the last one. SW §12.3
    states that every open resets the Nano, which empties its line buffer. If an open did not (HUPCL is cleared,
    SW §12.2, unverified), the first `b` would execute the fragment before the role check fails."""
    rig, _ = cut_target("m 31 31", 4)
    rig.driver.close()
    rig.port.closed = False
    if reset_at_open:
        rig.port._rx, rig.port.target, rig.port.counts = b"", (0, 0), [0.0, 0.0]
    n = len(rig.port.executed)
    rig.driver = core.MotorDriver(rig.cfg, rig.gate, rig._open, clock=rig.clock, wall_clock=lambda: 0.0)
    report = rig.until(core.INHIBITED if reset_at_open else core.FAULT_ROLE)
    executed = [e[1:] for e in rig.port.executed[n:]]
    assert executed[0] == ((b"b", 0, 0) if reset_at_open else (b"m", 31, 0)) and report.state != core.ACTIVE


# -- the proximity hold on the wire (INC3-F02)
@pytest.mark.parametrize("during", ["nothing", "nonzero", "zero", "nonzero-naming-the-old-lease", "nonzero-naming-the-next-lease"])
@pytest.mark.parametrize("cycles", [0, 1, 6])
def test_releasing_a_hold_moves_nothing(during, cycles):
    """cycles = 0: hold and release arrive between two driver cycles."""
    rig = Rig()
    rig.active(0.1, cycles=12)
    n, before = len(rig.port.executed), rig.sup.seq
    rig.sup.lease(envelope=HOLD)
    if during == "nonzero":
        rig.sup.command(0.1, envelope=HOLD)
    elif during == "zero":
        rig.sup.command(0.0, envelope=HOLD)
    elif during != "nothing":
        rig.sup.command(0.1, sequence=before if "old" in during else before + 2)
    for _ in range(cycles):
        report = rig.cycle()
        assert report.wire_target in (None, (0, 0))
    rig.sup.lease()                                                         # released; no new command
    for _ in range(3):
        rig.cycle()
    rig.sup.command(0.1, sequence=before)                                   # issued before the hold, delivered after it
    for _ in range(3):
        report = rig.cycle()
    executed = [e[2:] for e in rig.port.executed[n:] if e[1] == b"m"]
    assert executed and set(executed) == {(0, 0)} and rig.port.target == (0, 0) and report.state == core.INHIBITED
    assert rig.port.executed[n][1] == b"m"                                  # the zero comes first, unslewed
    report = rig.drive(0.1)                                                 # a new command under the released lease
    assert report.state == core.ACTIVE and report.wire_target == (15, 15)
    assert rig.drive(0.1, cycles=6).wire_target == (31, 31)


@pytest.mark.parametrize("interruption", ["hold", "revocation"])
def test_an_interruption_between_two_cycles_reaches_the_wire(interruption):
    """Ended and replaced by a new grant and a new command before the driver looks: still a zero, then a new ramp."""
    rig = Rig()
    rig.active(0.1, cycles=12)
    n = len(rig.port.executed)
    if interruption == "hold":
        rig.sup.lease(envelope=HOLD)
    else:
        rig.sup.standby()
    report = rig.drive(0.1)
    assert [e[1:] for e in rig.port.executed[n:]] == [(b"m", 0, 0), (b"e", 0, 0), (b"m", 15, 15)] and report.state == core.ACTIVE


def test_a_hold_that_begins_during_the_encoder_transaction_stops_the_target():
    rig = Rig()
    rig.active(0.1, cycles=12)
    rig.sup.lease()
    rig.sup.command(0.1)
    read = rig.port.read

    def read_and_hold(timeout):
        data = read(timeout)
        if data and rig.port.lines[-1][1] == b"e":
            rig.sup.lease(envelope=HOLD)
        return data
    rig.port.read = read_and_hold
    n = len(rig.port.lines)
    rig.cycle()
    assert [line for _, line in rig.port.lines[n:]] == [b"e", ZERO]


def test_a_relaxed_limit_needs_a_command_issued_under_it():
    """Near-dog to normal, and wider limits under the same envelope id: motion continues, at the old limit."""
    slow = replace(NORMAL, linear=0.05)
    for tight, counts in ((NEAR_DOG, 31), (slow, 15)):
        rig = Rig()
        rig.active(0.2, cycles=12, envelope=tight)
        n = len(rig.port.executed)
        rig.sup.lease(envelope=NORMAL)
        for _ in range(5):
            report = rig.cycle()
        assert {e[2:] for e in rig.port.executed[n:] if e[1] == b"m"} == {(counts, counts)} and report.state == core.ACTIVE
        assert rig.drive(0.2, cycles=12).wire_target == (62, 62)


def test_a_tightened_limit_applies_to_the_held_command_at_once():
    for tight, counts in ((NEAR_DOG, 31), (replace(NORMAL, linear=0.05), 15), (replace(NORMAL, wheel=0.03), 9)):
        rig = Rig()
        rig.active(0.2, cycles=12)
        rig.sup.lease(envelope=tight)
        report = rig.cycle()
        assert report.wire_target == (counts, counts) and report.state == core.ACTIVE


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
