"""E1: what the driver sends and claims when it learns that the Motor Nano has reset (OD-INC4B4-01, INC4B4-F01; #71, #73).

A reset that destroys the reply to an `e` looks like a lost reply. The target of that cycle, still authorized, reaches the restarted
controller and stays in force until its auto-stop, unless the driver ends it when the next reply shows the reset. The peer is scripted
and the clock controlled; the firmware model is in billiebot_tests/test/test_reset_stop_with_firmware_model.py."""

import math
import random
from collections import Counter

import pytest

from billiebot_base import motor_driver_core as core
from billiebot_base import motor_protocol as mp
from fakes import Rig

ZERO, OK = b"m 0 0", b"OK\r\n"
FRAMES = (1 / 30) / 0.033                                                    # PID frames per cycle


def is_e(line):
    return line == b"e"


def is_zero(line):
    return line == ZERO


def is_target(line):
    return line.startswith(b"m") and line != ZERO


def driven(cycles=60, **port):
    rig = Rig(**port)
    rig.active(0.2, cycles=cycles)
    assert rig.port.counts[0] > 600
    return rig


def retained():
    """The reset destroyed the reply to `e`, and the target of that cycle is in force in the restarted controller."""
    rig = driven()
    rig.port.rules = [(is_e, "reset")]
    report = rig.drive(0.2)
    rig.port.rules = []
    assert report.state == core.ACTIVE and report.command_acknowledged and rig.port.target == report.wire_target == (61, 61)
    return rig


def between_cycles():
    rig = driven()
    rig.port.restart()
    return rig


def with_the_target():
    """The controller resets as soon as it has executed a target; its `OK` is lost."""
    rig = driven()
    rig.port.rules = [(is_target, "reset")]
    assert rig.drive(0.2).state == core.ACTIVE
    rig.port.rules = []
    return rig


def stopped(prior=core.ZERO_ACKNOWLEDGED):
    """Inhibited, with an earlier stop whose own zero was acknowledged."""
    rig = driven()
    rig.sup.standby()
    for _ in range(5):
        report = rig.cycle()
    assert report.state == core.INHIBITED and report.zero_command == prior and not report.zero_unconfirmed
    rig.port.restart()
    return rig


def reveal(rig, *rules):
    """The cycle that shows the reset: (report, lines from the revealing poll on)."""
    rig.port.rules = list(rules)
    n = len(rig.port.lines)
    report = rig.drive(0.2)
    rig.port.rules = []
    lines = [line for _, line in rig.port.lines[n:]]
    assert report.resets_detected == 1 and "FLT-BASE-RESTART" in report.reasons[0], report
    return report, lines[lines.index(b"e"):]


def after(rig, cycles=60):
    """What follows: (reports, raw writes). The supervisor of these tests goes on asking for motion."""
    n = len(rig.port.written)
    reports = [rig.drive(0.2) for _ in range(cycles)]
    return reports, [data for _, data in rig.port.written[n:]]


def shut_down(rig):
    """Bytes written by the end of the process."""
    n = len(rig.port.written)
    rig.driver.close()
    return rig.port.written[n:]


def nothing_raised(reports):
    return all(not any(r.events.values()) and not any(r.no_motion + r.tracking_fault + r.uncommanded) for r in reports)


def ran_on_without_authority(reports):
    """Both wheels turned for 0.3 s and more after the authority was withdrawn, because the controller still ran its target: one event each
    (OD-INC4B6-01, Option B), found within 0.3 s and two cycles of the recognition. No missing motion and no tracking fault."""
    n = first(reports, core.FLT_UNCOMMANDED)
    return n in (9, 10) and reports[n].uncommanded == (True, True) and {k: v for k, v in reports[-1].events.items() if v} == {core.FLT_UNCOMMANDED: 2}


# ------------------------------------------------------------------------------------ one zero, at once
def test_a_target_that_ran_into_the_restarted_controller_is_ended_in_the_cycle_that_shows_the_reset():
    rig = retained()
    t = rig.clock.t
    report, lines = reveal(rig)
    assert lines == [b"e", ZERO] and rig.port.target == (0, 0)
    assert rig.port.lines[-1][0] - t < 0.01                                  # nothing is waited for
    assert report.state == core.FAULT_RESET and report.odometry is None and report.odometry_discontinuity
    assert report.command_sent and report.command_acknowledged and report.wire_target == (0, 0)
    assert report.zero_command == core.ZERO_ACKNOWLEDGED and not report.zero_unconfirmed
    said = [what for _, what in report.log]
    assert said.index("FAULT_RESET") < said.index("zero written") < said.index("reset zero acknowledged")    # inhibited first
    reports, written = after(rig)
    assert set(written) == {b"e\r"} and all(r.state == core.FAULT_RESET and r.odometry is None for r in reports)
    assert not shut_down(rig)


def test_wheels_that_stand_after_the_reset_are_not_a_missing_motion():
    """The other half of INC4B4-F01: the target from before the reset is no longer what the wheels are compared with."""
    rig = retained()
    reveal(rig)
    reports, _ = after(rig, 90)
    assert reports[-1].measured_cpf == (0.0, 0.0) and nothing_raised(reports), reports[-1].events


@pytest.mark.parametrize("before", [between_cycles, with_the_target, stopped])
def test_the_same_single_zero_without_a_retained_target(before):
    rig = before()
    report, lines = reveal(rig)
    assert lines == [b"e", ZERO] and report.state == core.FAULT_RESET and report.zero_command == core.ZERO_ACKNOWLEDGED
    reports, written = after(rig)
    assert set(written) == {b"e\r"} and nothing_raised(reports) and not shut_down(rig)


def test_the_zero_that_resolves_a_lost_poll_is_not_the_reset_zero():
    """Inhibited, the reset destroyed the reply to `e` (OD-INC3B2-01: one `m 0 0` before the next poll). That one was sent
    before the reset was known."""
    rig = driven()
    rig.sup.standby()
    for _ in range(5):
        rig.cycle()
    rig.port.rules = [(is_e, "reset")]
    rig.cycle()
    rig.port.rules = []
    n = len(rig.port.lines)
    report = rig.cycle()
    assert [line for _, line in rig.port.lines[n:]] == [ZERO, b"e", ZERO] and report.state == core.FAULT_RESET
    assert set(after(rig)[1]) == {b"e\r"}


def test_further_resets_get_no_further_zero():
    rig = retained()
    reveal(rig)
    for n in range(2, 5):
        rig.port.counts = [900.0, 900.0]
        assert set(after(rig, 2)[1]) == {b"e\r"}
        rig.port.restart()
        reports, written = after(rig, 10)
        assert set(written) == {b"e\r"} and reports[-1].resets_detected == n and reports[-1].state == core.FAULT_RESET
    assert not shut_down(rig)


def test_a_reset_seen_after_a_communication_fault_gets_no_zero():
    """That fault has had its own attempt; it keeps its place and the reset is added to it."""
    rig = driven()
    rig.port.rules = [(lambda line: True, "drop")]
    while rig.drive(0.2).state != core.FAULT_COMM:
        pass
    assert rig.port.sent()[-1] == ZERO
    rig.port.restart()
    rig.port.rules = []
    reports, written = after(rig)
    assert set(written) == {b"e\r"} and reports[-1].state == core.FAULT_COMM and reports[-1].resets_detected == 1
    assert "FLT-BASE-COMM" in reports[-1].reasons[0] and any("FLT-BASE-RESTART" in r for r in reports[-1].reasons)
    assert nothing_raised(reports) and not shut_down(rig)


# ----------------------------------------------------------------------- what is known about the zero
@pytest.mark.parametrize("before", [retained, stopped])
def test_an_executed_zero_whose_reply_is_lost_is_not_confirmed(before):
    """`stopped`: neither does the acknowledged zero of the stop before the reset confirm it."""
    rig = before()
    t = rig.clock.t
    report, lines = reveal(rig, (is_zero, "drop"))
    assert lines == [b"e", ZERO] and rig.port.target == (0, 0)               # executed; the driver cannot know
    assert report.zero_command == core.ZERO_ISSUED and report.command_sent and not report.command_acknowledged
    assert report.zero_unconfirmed and "the zero command is not acknowledged" in report.reasons
    assert report.t - t < 0.030                                              # one reply deadline
    reports, written = after(rig)
    assert set(written) == {b"e\r"} and nothing_raised(reports) and not shut_down(rig)
    assert all(r.zero_unconfirmed and r.zero_command == core.ZERO_ISSUED for r in reports)
    assert reports[-1].measured_cpf == (0.0, 0.0)                            # measured all the same


def test_a_late_reply_shows_that_the_zero_was_executed():
    rig = retained()
    report, _ = reveal(rig, (is_zero, ("delay", 0.09)))
    assert report.zero_unconfirmed and report.zero_command == core.ZERO_ISSUED
    reports, written = after(rig)
    assert set(written) == {b"e\r"}
    assert reports[-1].zero_command == core.ZERO_EXECUTED and not reports[-1].zero_unconfirmed


@pytest.mark.parametrize("answered", [True, False])
def test_a_surplus_reply_does_not_confirm_the_zero(answered):
    """An `OK` that no open request can have caused arrives with the counts that show the reset."""
    rig = retained()
    report, lines = reveal(rig, (is_e, ("extra", OK)), *(() if answered else [(is_zero, "drop")]))
    assert lines == [b"e", ZERO] and report.zero_unconfirmed and not report.command_acknowledged
    assert report.zero_command == core.ZERO_ISSUED
    reports, written = after(rig)
    assert set(written) == {b"e\r"} and all(r.zero_command < core.ZERO_ACKNOWLEDGED for r in reports)


def test_a_zero_of_the_same_cycle_does_not_stand_in_for_one_that_was_refused():
    rig = driven()
    rig.sup.standby()
    for _ in range(5):
        rig.cycle()
    rig.port.rules = [(is_e, "reset")]
    rig.cycle()
    rig.port.rules = []
    seen = []
    write = rig.port.write

    def refuse_the_second(data, timeout):
        seen.append(data)
        return 0 if seen.count(ZERO + b"\r") == 2 else write(data, timeout)
    rig.port.write = refuse_the_second
    report = rig.cycle()
    assert seen == [ZERO + b"\r", b"e\r", ZERO + b"\r"] and report.state == core.FAULT_RESET
    assert not report.command_sent and not report.command_acknowledged
    assert report.zero_command == core.ZERO_NOT_ISSUED and report.zero_unconfirmed


# --------------------------------------------------------------------------------- incomplete writes
def test_a_refused_zero_is_reported_and_not_repeated():
    rig = retained()
    t_target = rig.port.t_last_m
    report, lines = reveal(rig, (is_zero, ("short", 0)))
    assert lines == [b"e"] and rig.port.target == (61, 61)                   # the target goes on until the auto-stop
    assert report.state == core.FAULT_RESET and report.zero_command == core.ZERO_NOT_ISSUED and not report.command_sent
    assert report.zero_unconfirmed and any(what.startswith("reset zero not written") for _, what in report.log)
    reports, written = after(rig, 90)
    assert set(written) == {b"e\r"} and not shut_down(rig) and all(r.zero_unconfirmed for r in reports)
    moving = [r.sample.t for r in reports if r.measured_cpf and max(r.measured_cpf) > 1]
    assert 0.45 < moving[-1] - t_target < 0.5 + 2 / 30                       # ended by the controller alone
    assert ran_on_without_authority(reports), reports[-1].events             # nor is what is unknown a missing motion


@pytest.mark.parametrize("k", range(1, 6))
def test_a_partly_written_zero_is_executed_once_at_most(k):
    """The beginning of `m 0 0` cannot move a wheel. A single letter is replaced by the next poll; anything longer is ended by one CR
    before it, which executes it: the only attempt, completed. The status does not claim it."""
    rig = retained()
    report, lines = reveal(rig, (is_zero, ("short", k)))
    assert lines == [b"e"] and rig.port.written[-1][1] == (ZERO + b"\r")[:k]
    assert report.state == core.FAULT_RESET and report.zero_command == core.ZERO_NOT_ISSUED and report.zero_unconfirmed
    assert any(what.startswith("reset zero incomplete") for _, what in report.log)
    n = len(rig.port.executed)
    reports, written = after(rig)
    executed = [x[1:] for x in rig.port.executed[n:]]
    assert executed.count((b"m", 0, 0)) == (k > 1) and {x for x in executed if x[0] != b"e"} <= {(b"m", 0, 0)}
    assert written.count(b"\r") == (k > 1) and set(written) <= {b"\r", b"e\r"} and written[:-1].count(b"\r") == (k > 1)
    assert all(r.zero_unconfirmed and r.zero_command == core.ZERO_NOT_ISSUED for r in reports)
    assert reports[-1].measured_cpf is not None and not shut_down(rig)
    assert nothing_raised(reports) if k > 1 else ran_on_without_authority(reports)                 # the letter leaves the target in force


@pytest.mark.parametrize("k", range(1, 6))
def test_the_end_of_the_process_does_not_complete_a_partly_written_zero(k):
    rig = retained()
    reveal(rig, (is_zero, ("short", k)))
    assert not shut_down(rig) and rig.port.closed


@pytest.mark.parametrize("claimed", [-1, 7, 99])
def test_a_write_of_unknown_length_ends_all_transmission(claimed):
    """What the controller's line buffer holds is not known: no byte follows (OD-INC3B-01), and the reset stays the reported fault."""
    rig = retained()
    write = rig.port.write
    rig.port.write = lambda data, timeout: claimed if data == ZERO + b"\r" else write(data, timeout)
    report, lines = reveal(rig)
    assert lines == [b"e"]
    rig.port.write = write
    reports, written = after(rig)
    assert written == [] and not shut_down(rig)
    for r in (report, *reports):
        assert r.state == core.FAULT_RESET and "FLT-BASE-RESTART" in r.reasons[0] and r.resets_detected == 1
        assert sum("nothing more is sent" in x for x in r.reasons) == 1 and r.zero_unconfirmed
        assert r.zero_command == core.ZERO_NOT_ISSUED and not r.command_acknowledged and not any(r.events.values())


@pytest.mark.parametrize("claimed", [-1, 2])
def test_a_delimiter_of_unknown_length_ends_all_transmission(claimed):
    """The CR that ends a partly written zero: whether it arrived is not known, so the poll does not follow it either."""
    rig = retained()
    reveal(rig, (is_zero, ("short", 4)))
    write, tried = rig.port.write, []
    rig.port.write = lambda data, timeout: tried.append(data) or claimed
    rig.drive(0.2)
    assert tried == [b"\r"]
    rig.port.write = write
    reports, written = after(rig)
    assert written == [] and not shut_down(rig) and reports[-1].state == core.FAULT_RESET and reports[-1].zero_unconfirmed
    assert sum("nothing more is sent" in x for x in reports[-1].reasons) == 1


def test_a_poll_of_unknown_length_after_the_reset_zero_ends_all_transmission():
    rig = retained()
    reveal(rig)
    write = rig.port.write
    rig.port.write = lambda data, timeout: 99
    rig.drive(0.2)
    rig.port.write = write
    reports, written = after(rig)
    assert written == [] and not shut_down(rig) and reports[-1].state == core.FAULT_RESET
    assert sum("nothing more is sent" in x for x in reports[-1].reasons) == 1
    assert reports[-1].zero_command == core.ZERO_ACKNOWLEDGED and not reports[-1].zero_unconfirmed    # that much is still true


@pytest.mark.parametrize("k", [0, 4, 6])
def test_a_port_lost_with_the_zero_keeps_the_reset_as_the_fault(k):
    rig = retained()
    report, _ = reveal(rig, (is_zero, ("vanish", k)))
    assert report.state == core.FAULT_RESET and rig.port.closed and report.zero_unconfirmed
    assert report.zero_command == core.ZERO_NOT_ISSUED and not report.command_acknowledged
    assert any("not reopened" in r for r in report.reasons)
    reports, written = after(rig)
    assert written == [] and rig.opened == 1 and reports[-1].state == core.FAULT_RESET and nothing_raised(reports)


@pytest.mark.parametrize("k", [3, 4, 5, 6])
def test_no_zero_after_a_fragment_that_may_move_a_wheel(k):
    """The write of a target broke off, then the controller reset: the driver is silent and cannot learn of the reset."""
    rig = driven()
    rig.port.rules = [(is_target, ("short", k))]
    assert mp.may_move(b"m 61 61\r"[:k])
    assert rig.drive(0.2).state == core.FAULT_COMM
    rig.port.restart()
    rig.port.rules = []
    reports, written = after(rig)
    assert written == [] and not shut_down(rig) and reports[-1].state == core.FAULT_COMM and reports[-1].zero_unconfirmed


@pytest.mark.parametrize("what", ["role", "fragment", "unknown bytes"])
def test_no_attempt_without_a_verified_role_or_a_safe_line(what):
    """Not reachable through a poll, which needs both: the rule itself."""
    rig = driven()
    if what == "role":
        rig.driver.role = core.ROLE_FAILED
    else:
        rig.driver._line = b"m 6" if what == "fragment" else None
    n = len(rig.port.written)
    rig.driver._fault(core.FAULT_RESET, "FLT-BASE-RESTART: test")
    assert len(rig.port.written) == n and rig.driver.state == core.FAULT_RESET and rig.driver._zero_pending
    assert any(what.startswith("reset zero suppressed") for _, what in rig.driver._log)
    assert not shut_down(rig)


# ------------------------------------------------------------------------------- motion monitoring
def imposed(rig, left, right, cycles):
    rig.port.moving = False
    out = []
    for _ in range(cycles):
        rig.port.counts = [rig.port.counts[0] + left * FRAMES, rig.port.counts[1] + right * FRAMES]
        out.append(rig.drive(0.2))
    return out


def first(reports, code):
    return next((i for i, r in enumerate(reports) if r.events[code]), None)


@pytest.mark.parametrize("speed, cycles, code", [((0, 0), 28, core.FLT_NO_MOTION), ((-5, -5), 8, core.FLT_TRACK)])
def test_evidence_from_before_the_reset_does_not_complete_a_fault_after_it(speed, cycles, code):
    """A little less than the time that makes the fault, then the reset, with every outcome of the zero."""
    for rules in ((), ((is_zero, "drop"),), ((is_zero, ("short", 0)),)):
        rig = driven()
        assert nothing_raised(imposed(rig, *speed, cycles))
        rig.port.restart()
        report, _ = reveal(rig, *rules)
        reports = imposed(rig, 0, 0, 60)
        assert nothing_raised([report, *reports]), (code, rules, reports[-1].events)


def test_a_stall_before_the_reset_stays_a_fault():
    rig = driven()
    while not any((report := imposed(rig, 0, 0, 1)[-1]).no_motion):
        assert report.state == core.ACTIVE
    assert report.state == core.INHIBITED
    rig.port.restart()
    report, lines = reveal(rig)
    assert lines == [b"e", ZERO] and report.no_motion == (True, True)        # the reset measures nothing, so it ends nothing
    assert report.events[core.FLT_NO_MOTION] == 2                            # one per wheel, both from before
    assert imposed(rig, 0, 0, 60)[-1].events == report.events


@pytest.mark.parametrize("before", [retained, stopped])
@pytest.mark.parametrize("speed", [(10, 10), (0, -10)])
def test_wheels_turned_after_the_reset_are_uncommanded_motion(before, speed):
    """If the reset ended the authority, the first interval holds that as well and does not count; if there was none, it does."""
    rig = before()
    reveal(rig)
    reports = imposed(rig, *speed, 20)
    n = first(reports, core.FLT_UNCOMMANDED)
    assert n in ((9, 10) if before is retained else (8, 9)) and reports[n].uncommanded == tuple(x != 0 for x in speed)
    assert reports[-1].state == core.FAULT_RESET and "FLT-BASE-RESTART" in reports[-1].reasons[0]
    assert not reports[-1].events[core.FLT_NO_MOTION] and not reports[-1].events[core.FLT_TRACK]
    assert rig.port.sent()[-20:] == [b"e"] * 20


@pytest.mark.parametrize("before, earliest", [(retained, 0.3 + 1 / 30), (stopped, 0.3)])
def test_uncommanded_motion_is_seen_when_the_zero_was_refused(before, earliest):
    """A target from before the detection can run until the auto-stop. That says why the wheels may turn and not that they may: the authority is
    withdrawn, and nothing waits for the auto-stop (OD-INC4B6-01, Option B)."""
    rig = before()
    reveal(rig, (is_zero, ("short", 0)))
    reports = imposed(rig, 61, 61, 45)
    n = first(reports, core.FLT_UNCOMMANDED)
    assert n is not None and earliest - 0.001 <= (n + 1) / 30 <= earliest + 1 / 30 + 0.001
    assert not reports[-1].events[core.FLT_NO_MOTION] and not reports[-1].events[core.FLT_TRACK]


# ---------------------------------------- a partly written zero that the CR completed (INC4B5-F01)
PART = {2: b"m ", 3: b"m 0", 4: b"m 0 ", 5: b"m 0 0"}
COMPLETED = "reset zero completed by the CR: target zero for the motion monitor"


def partly(rig, k, *rules):
    """The host accepts k bytes of the reset zero. `rules` hold in the next cycle only, which writes the CR; is_part(k) matches that line."""
    reveal(rig, (is_zero, ("short", k)))
    rig.port.rules = list(rules)


def is_part(k):
    return lambda line: line == PART[k]


def proven(rig):
    """The driver holds an acknowledged zero as the target in force; the time limit alone gives one that is not acknowledged."""
    return rig.driver._in_force == ((0, 0), True)


def said(reports):
    return [what for r in reports for _, what in r.log]


def attributed(reports, t):
    """Seconds after t at which the driver took the target for zero: then the measurement is compared with one again."""
    return next((r.t for r in reports if r.tracking_error is not None), float("nan")) - t


def pushed(rig, cycles=45, speed=10):
    """Turned by hand from now on. Returns (reports, index of the report with the first detection)."""
    first_rules, rig.port.rules = rig.port.rules, []
    reports = []
    for n in range(cycles):
        rig.port.rules = first_rules if n == 0 else []
        reports += imposed(rig, speed, speed, 1)
    return reports, first(reports, core.FLT_UNCOMMANDED)


def reported_as_before(rig, reports):
    """No canonical zero was written: the status says so whatever the monitor knows, and nothing but `e` follows the CR."""
    for r in reports:
        assert r.state == core.FAULT_RESET and "FLT-BASE-RESTART" in r.reasons[0]
        assert r.zero_command == core.ZERO_NOT_ISSUED and r.zero_unconfirmed and not r.command_sent and not r.command_acknowledged
        assert not r.events[core.FLT_NO_MOTION] and not r.events[core.FLT_TRACK]
    assert not shut_down(rig)


@pytest.mark.parametrize("before", [retained, stopped, between_cycles])
@pytest.mark.parametrize("k", PART)
def test_a_completed_part_ends_the_doubt_about_the_target_as_a_whole_zero_does(before, k):
    """The motion begins at once after the recognition. What counts is the withdrawal of the authority and not what is known of the zero: the
    interval in which the reset ended it does not count, later ones do, also the one in which the CR executes the zero. That one is 3 ms
    shorter, which can cost one more cycle to reach 0.3 s."""
    whole = before()
    reveal(whole)
    _, want = pushed(whole)
    rig = before()
    partly(rig, k)
    executed = len(rig.port.executed)
    reports, n = pushed(rig)
    assert COMPLETED in said(reports[:1]) and said(reports).count(COMPLETED) == 1 and proven(rig)
    assert want <= n <= want + 1
    counted = [r.sample.dt for r in reports[before is not stopped:n + 1]]    # `stopped`: there was no authority to end
    assert sum(counted) >= 0.3 - 1e-9 > sum(counted[:-1])
    assert [x[1:] for x in rig.port.executed[executed:] if x[1] != b"e"] == [(b"m", 0, 0)]
    reported_as_before(rig, reports)


@pytest.mark.parametrize("k", PART)
def test_a_completed_part_makes_no_fault_of_wheels_that_stand(k):
    rig = retained()
    partly(rig, k)
    reports, written = after(rig, 90)
    assert COMPLETED in said(reports) and nothing_raised(reports)
    assert written.count(b"\r") == 1 and set(written) == {b"\r", b"e\r"}
    assert reports[0].tracking_error is None and reports[1].tracking_error is not None       # nothing is compared with a target not known
    reported_as_before(rig, reports)


@pytest.mark.parametrize("k", PART)
@pytest.mark.parametrize("late", [0.025, 0.045, 0.09])
def test_a_late_reply_to_the_cr_proves_the_zero_when_it_arrives(k, late):
    """No other request can have caused it. The reply to the poll waits behind it, is lost and leaves a gap: the evidence begins after that."""
    rig = retained()
    partly(rig, k, (is_part(k), ("delay", late)))
    reports, n = pushed(rig)
    arrived = next(i for i, r in enumerate(reports) if COMPLETED in said([r]))
    counted = [r.sample.dt for r in reports[arrived + 1:n + 1]]
    assert sum(counted) >= 0.3 - 1e-9 > sum(counted[:-1]) and n < 16         # with the time limit alone: 24
    reported_as_before(rig, reports)


NOT_PROVEN = {
    "reply lost": lambda k: ((is_part(k), "drop"),),
    "reply damaged": lambda k: ((is_part(k), ("reply", b"O\r\n")),),
    "another reply": lambda k: ((is_part(k), ("reply", b"Invalid Command\r\n")),),
    "reply after the counts": lambda k: ((is_part(k), ("reply", b"")), (is_e, ("extra", OK)))}


@pytest.mark.parametrize("why", NOT_PROVEN)
@pytest.mark.parametrize("k", PART)
def test_a_completion_that_is_not_proven_leaves_the_target_unknown(k, why):
    """Only the time after which no target can still run ends the doubt about the target, 0.533 s after the recognition. The motion is reported long
    before and says that the target is not known (OD-INC4B6-01, Option B)."""
    rig = retained()
    partly(rig, k, *NOT_PROVEN[why](k))
    t = rig.clock.t
    reports, n = pushed(rig)
    assert COMPLETED not in said(reports) and not proven(rig)
    assert n in (9, 10) and "target of the controller not known" in reports[n].reasons[1]
    assert 0.533 - 0.034 <= attributed(reports, t) <= 0.533 + 0.1
    reported_as_before(rig, reports)


@pytest.mark.parametrize("k", PART)
def test_a_cr_lost_on_the_way_proves_nothing_until_an_ok_shows_that_the_part_was_executed(k):
    """The host reports the CR as written, the controller does not have it. The CR of the poll then ends the part with an `e` behind it, still
    `m 0 0` for RevB, and its `OK` is what proves a zero. The poll itself was swallowed, so that two `e` are open from then on and no `m` may
    resolve them in a fault (INC3B-F01): the measurement is reported unavailable, and neither motion nor standstill is claimed."""
    rig = retained()
    partly(rig, k, (is_part(k), ("lose", 0)))
    executed = len(rig.port.executed)
    reports, n = pushed(rig)
    assert rig.port.lines[executed][1] == PART[k] + b"e" and rig.port.executed[executed][1:] == (b"m", 0, 0)
    assert COMPLETED in said(reports[:1]) and reports[0].sample is None and n is None
    assert all(r.measured_cpf is None for r in reports) and reports[-1].counters.ambiguous_replies >= 40
    reported_as_before(rig, reports)


@pytest.mark.parametrize("answered", [True, False])
@pytest.mark.parametrize("k", PART)
def test_a_surplus_reply_does_not_prove_the_completion(k, answered):
    """An `OK` that nothing can have caused arrives with the counts that show the reset, before the CR is written."""
    rig = retained()
    reveal(rig, (is_e, ("extra", OK)), (is_zero, ("short", k)))
    rig.port.rules = [] if answered else [(is_part(k), "drop")]
    t = rig.clock.t
    reports, n = pushed(rig)
    assert COMPLETED not in said(reports) and not proven(rig) and attributed(reports, t) > 0.49 and n in (9, 10, 11)
    reported_as_before(rig, reports)


@pytest.mark.parametrize("k", PART)
def test_a_cr_that_is_refused_is_tried_again_and_completes_the_same_zero_once(k):
    """The refusal establishes nothing and no poll passes it. The CR is the end of the one attempt, not another."""
    rig = retained()
    partly(rig, k, (is_part(k), ("short", 0)))
    executed = len(rig.port.executed)
    reports, n = pushed(rig)
    assert COMPLETED not in said(reports[:1]) and reports[0].sample is None and COMPLETED in said(reports[1:2])
    assert n is not None and n < 14 and [x[1:] for x in rig.port.executed[executed:] if x[1] != b"e"] == [(b"m", 0, 0)]
    reported_as_before(rig, reports)


@pytest.mark.parametrize("how", ["unknown length", "port lost"])
@pytest.mark.parametrize("k", PART)
def test_a_cr_whose_fate_is_unknown_proves_nothing_and_nothing_follows(k, how):
    rig = retained()
    partly(rig, k, *([(is_part(k), ("vanish", 1))] if how == "port lost" else []))
    write = rig.port.write
    if how == "unknown length":
        rig.port.write = lambda data, timeout: -1
    reports = imposed(rig, 10, 10, 1)
    if how == "unknown length":
        rig.port.write = write
    more, written = after(rig)
    assert written == [] and COMPLETED not in said(reports + more) and rig.driver._in_force is None and rig.opened == 1
    reported_as_before(rig, reports + more) if not rig.port.closed else None
    assert more[-1].zero_command == core.ZERO_NOT_ISSUED and more[-1].zero_unconfirmed and nothing_raised(more)


def test_a_lone_letter_is_not_completed():
    """The `e` replaces it: nothing was executed and the target from before runs until its auto-stop."""
    rig = retained()
    partly(rig, 1)
    t = rig.clock.t
    reports, n = pushed(rig)
    assert COMPLETED not in said(reports) and rig.port.executed[-1][1] == b"e" and not proven(rig) and attributed(reports, t) > 0.49 and n in (9, 10)
    reported_as_before(rig, reports)


@pytest.mark.parametrize("k", PART)
def test_a_reset_that_empties_the_line_buffer_before_the_cr_proves_nothing(k):
    """The CR then ends an empty line, which RevB does not answer with `OK`. (The scripted peer does not answer it at all.)"""
    rig = retained()
    partly(rig, k)
    rig.port.restart()
    executed, t = len(rig.port.executed), rig.clock.t
    reports, n = pushed(rig)
    assert {x[1] for x in rig.port.executed[executed:]} == {b"e"}
    assert COMPLETED not in said(reports) and not proven(rig) and attributed(reports, t) > 0.49 and n in (9, 10, 11)
    reported_as_before(rig, reports)


@pytest.mark.parametrize("k, speed", [(k, v) for k in PART for v in ((0, 0), (-5, -5))])
def test_no_target_of_before_the_reset_comes_back_with_the_completion(k, speed):
    """Evidence short of a fault under the old target, then the reset and a completed part: no missing motion and no tracking fault."""
    rig = driven()
    assert nothing_raised(imposed(rig, *speed, 28 if speed == (0, 0) else 8))
    rig.port.restart()
    partly(rig, k)
    reports = imposed(rig, *speed, 60)
    assert COMPLETED in said(reports) and not reports[-1].events[core.FLT_NO_MOTION] and not reports[-1].events[core.FLT_TRACK]
    assert bool(reports[-1].events[core.FLT_UNCOMMANDED]) == (speed != (0, 0))


def test_a_further_reset_does_not_put_off_the_time_at_which_every_target_has_ended():
    """The zero was refused, so only that time ends the doubt about the target. No target was sent after the first recognition: a second reset can end
    one earlier and never later. The motion was reported before the second reset, which does not erase that and makes no new event of it."""
    def known(again):
        rig = retained()
        reveal(rig, (is_zero, ("short", 0)))
        t = rig.clock.t
        reports = imposed(rig, 45, 45, 14)                                   # 0.47 s; the time limit is 0.533 s
        if again:
            rig.port.restart()
        reports += imposed(rig, 45, 45, 30)
        assert reports[-1].resets_detected == 1 + again and rig.port.sent()[-44:] == [b"e"] * 44 and not shut_down(rig)
        assert first(reports, core.FLT_UNCOMMANDED) in (9, 10) and all(r.uncommanded == (True, True) for r in reports[10:])
        assert reports[-1].events[core.FLT_UNCOMMANDED] == 2
        return attributed(reports, t)
    once, twice = known(False), known(True)
    assert 0.533 - 0.01 <= once <= 0.533 + 0.1 and twice <= once + 0.034


def test_a_zero_that_never_arrived_shows_in_the_measured_motion():
    """The host accepted all of it, the controller received nothing. Written is not executed: the wheels say so."""
    rig = retained()
    report, lines = reveal(rig, (is_zero, ("lose", 0)))
    assert lines == [b"e"] and report.zero_command == core.ZERO_ISSUED and report.zero_unconfirmed
    reports, written = after(rig)
    assert set(written) == {b"e\r"} and reports[-1].events[core.FLT_UNCOMMANDED] == 2 and reports[-1].zero_unconfirmed
    assert not reports[-1].events[core.FLT_NO_MOTION]


def test_the_tracking_error_begins_again_at_the_reset():
    rig = driven()
    imposed(rig, 30, 30, 20)
    rig.port.restart()
    report, _ = reveal(rig)
    assert report.tracking_error is None and report.measured_cpf is None and report.odometry is None
    report = imposed(rig, 10, 10, 1)[-1]
    k = report.measured_speed[0] / report.measured_cpf[0]
    assert math.isclose(report.tracking_error[0], -10 * k, rel_tol=0.1)      # against the zero, with nothing older in the mean


# --------------------------------------------------------------------------------- arbitrary schedules
def test_random_schedules_never_yield_a_second_motor_command_or_a_false_statement():
    """The controller resets at any line, while replies are lost or late and writes of the zero are cut. The counts at the end show that
    the schedules contained what they are meant to."""
    seen = Counter()
    for seed in range(1500):
        rng = random.Random(seed)
        rig = driven(20)
        at, loss, late, cut = rng.randint(1, 9), rng.choice([0.0, 0.1, 0.3]), rng.choice([0.0, 0.2]), rng.choice([None, None, 0, 1, 3, 5])
        n = len(rig.port.lines)
        hit = lambda k: lambda line: len(rig.port.lines) - n == k                                   # noqa: E731, B023
        rig.port.rules = [(hit(at), "reset")] + [(hit(k), "drop" if u < loss else ("delay", rng.uniform(0.0, 0.09)))
                                                 for k in range(1, 40) if (u := rng.random()) < loss + late]
        stop = rng.choice([None, rng.randint(0, 4)])
        report = None
        for k in range(12):
            before = report.state if report else core.ACTIVE
            if stop is not None and k >= stop:
                rig.sup.standby()
                report = rig.cycle()
            else:
                report = rig.drive(0.2)
            if report.state in core.FAULTS:
                break
            if cut is not None and k == 1:
                rig.port.rules.insert(0, (lambda line: line == ZERO and rig.driver.state == core.FAULT_RESET, ("short", cut)))    # noqa: B023
        if report.state != core.FAULT_RESET:
            seen[core.STATE_NAMES[report.state]] += 1
            continue
        lines = [line for _, line in rig.port.lines]
        shown = max(i for i, line in enumerate(lines) if line == b"e")
        reports = [report] + [rig.drive(0.2) for _ in range(50)]
        motor = [x[1:] for x in rig.port.executed[shown:] if x[1] != b"e"]
        assert motor in ([], [(b"m", 0, 0)]), (seed, motor)
        assert not shut_down(rig), seed
        for r in reports:
            assert r.state == core.FAULT_RESET and "FLT-BASE-RESTART" in r.reasons[0], seed
            assert not r.events[core.FLT_NO_MOTION] and not r.events[core.FLT_TRACK], seed
            assert r.zero_command < core.ZERO_EXECUTED or motor, (seed, "claimed, never executed")
            assert r.zero_unconfirmed == (r.zero_command < core.ZERO_EXECUTED), seed
        # The wheels follow the controller: uncommanded motion is reported exactly if they were measured to turn on for 0.3 s.
        longest = total = 0.0
        for r in reports[1 + (before == core.ACTIVE):]:
            total = total + r.sample.dt if r.measured_cpf and max(r.measured_cpf) >= 3 and r.sample.dt < 0.08 else total if r.sample is None or r.sample.kind == "AMBIGUOUS" else 0.0
            longest = max(longest, total)
        assert reports[-1].events[core.FLT_UNCOMMANDED] == 2 * (longest >= 0.3 - 1e-9), (seed, longest)
        seen["ran on"] += longest >= 0.3
        completed = COMPLETED in said(reports)
        assert not completed or (motor and rig.driver._in_force == ((0, 0), True) and all(r.zero_command == core.ZERO_NOT_ISSUED for r in reports)), seed
        seen["completed"] += completed
        seen["acknowledged" if reports[0].command_acknowledged else "written" if reports[0].command_sent else "cut"] += 1
        seen["confirmed late"] += reports[0].zero_unconfirmed and not reports[-1].zero_unconfirmed
        seen["retained target"] += any(line not in (ZERO, b"e") for line in lines[n + at:shown])
    assert min(seen[k] for k in ("acknowledged", "written", "cut", "confirmed late", "retained target", "completed", "ran on")) >= 20, seen
