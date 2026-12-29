"""E1: `m 0 0` of its own before the first non-zero target after a stop (OD-INC4B-01; SW §13.4; #71, #88).

The scripted port records every line RevB would execute and every reply it gave. `restarts` finds the starts in that record
without asking the driver: a non-zero target whose predecessor on the wire is not a non-zero target. What the controller then
does is shown with the firmware model in billiebot_tests/test/test_restart_with_firmware_model.py."""

import pytest

from billiebot_base import motor_driver_core as core
from billiebot_base.authorization import SOURCE_MANUAL
from fakes import MANUAL, NEAR_DOG, NORMAL, TF, ZERO, Rig

HOLD = ZERO
CYCLE = 1 / 30


def motors(rig, since=0):
    return [(t, a, b) for t, c, a, b in rig.port.executed[since:] if c == b"m"]


def restarts(rig, since=0):
    """Checks every start on the wire: directly after an `m 0 0` that was answered `OK` in between, within one PID frame.
    Returns the first targets."""
    port, first, before = rig.port, [], None
    for i, (t, c, a, b) in enumerate(port.executed):
        if c != b"m":
            continue
        if (a, b) != (0, 0) and i >= since and (before is None or port.executed[before][2:] == (0, 0)):
            assert before == i - 1, f"no motor command directly before the start at {t}: {port.executed[max(0, i - 3):i + 1]}"
            answered = [at for at, reply, n in port.answers if n == before and reply == b"OK\r\n"]
            assert answered and answered[0] <= t and t - port.executed[before][0] <= TF, (t, port.executed[before], answered)
            assert before >= 1 and port.executed[before - 1][1] == b"e", "the zero before the start is the one of an earlier stop"
            first.append((a, b))
        before = i
    return first


def third_zero(rig):
    """A rule that matches the next restart zero only: the one written after an `e`, with a target due."""
    def when(line):
        return line == b"m 0 0" and rig.port.lines[-2][1] == b"e"
    return when


def ready(cycles=0, v=0.2):
    rig = Rig()
    rig.ready()
    rig.sup.standby()
    if cycles:
        rig.drive(v, cycles=cycles)
    return rig


# ------------------------------------------------------------------------------------- every transition that needs it
def stop_revoked(rig):
    rig.sup.standby()
    for _ in range(5):
        rig.cycle()


def hold_released(rig):
    for _ in range(4):
        rig.sup.lease(envelope=HOLD)
        rig.cycle()


def lease_expired(rig):
    for _ in range(14):
        rig.cycle()
    rig.sup.standby()


def source_silent(rig):
    for _ in range(12):
        rig.sup.lease()                                  # the lease goes on, the commands do not
        rig.cycle()


def rounds_to_zero(rig):
    assert rig.drive(0.0005, cycles=6).state == core.ACTIVE


def commanded_zero(rig):
    assert rig.drive(0.0, cycles=6).state == core.ACTIVE


def driver_held_up(rig):
    rig.clock.t += 0.30                                  # past half the auto-stop: RevB may have stopped regulating
    rig.sup.standby()


def missed_hold(rig):
    rig.sup.lease(envelope=HOLD)                         # began and ended between two cycles


def nothing(rig):
    pass


TRANSITIONS = [nothing, stop_revoked, hold_released, lease_expired, source_silent, rounds_to_zero, commanded_zero, driver_held_up, missed_hold]


@pytest.mark.parametrize("speed", [(0.2, 0.0), (-0.2, 0.0), (0.0, 0.8), (0.1, 0.5)], ids=["ahead", "back", "pivot", "arc"])
@pytest.mark.parametrize("transition", TRANSITIONS, ids=lambda f: f.__name__)
def test_every_start_has_a_fresh_acknowledged_zero(transition, speed):
    rig = ready(0 if transition is nothing else 12)
    n = len(rig.port.executed)
    transition(rig)
    rig.drive(*speed, cycles=12)
    assert len(restarts(rig, n)) == 1 and rig.driver.state == core.ACTIVE
    assert len(motors(rig, n)) >= 12


def test_manual_and_navigation_start_alike():
    rig = ready()
    rig.drive(0.1, cycles=5, source=SOURCE_MANUAL, envelope=MANUAL)
    assert len(restarts(rig)) == 1


@pytest.mark.parametrize("pause", [0.0, 0.007, 0.016, 0.033, 0.1, 1.0, 20.0])
def test_the_zero_of_the_stop_is_never_enough(pause):
    rig = ready(12)
    rig.sup.standby()
    rig.cycle()
    n = len(rig.port.executed)
    assert rig.port.executed[-1][1:] in ((b"e", 0, 0), (b"m", 0, 0))
    rig.clock.t += pause
    rig.sup.standby()
    rig.drive(0.2, cycles=3)
    assert len(restarts(rig, n)) == 1


# ------------------------------------------------------------------------------------------ and none that does not
def test_continuous_motion_is_never_reset():
    """Ramps, both directions, reversals that do not come to rest on both wheels, arcs with one wheel at rest, pivots."""
    rig = ready(12)
    n = len(rig.port.executed)
    speeds = [(0.2, 0.0), (0.1, 0.0), (0.2, 0.3), (0.1, 0.645), (0.0, 0.8), (-0.1, 0.645), (-0.2, 0.0), (-0.1, -0.3), (0.05, -0.6)]
    for s in speeds * 2:
        rig.drive(*s, cycles=8)
    sent = motors(rig, n)
    assert len(sent) == 8 * len(speeds) * 2 and all((a, b) != (0, 0) for _, a, b in sent)
    assert any(0 in (a, b) for _, a, b in sent) and any(a * b < 0 for _, a, b in sent)     # one wheel at rest; opposed


def test_a_straight_reversal_through_zero_is_a_start_if_a_zero_was_sent():
    rig = ready(12)
    n = len(rig.port.executed)
    rig.drive(-0.2, cycles=20)
    zeros = sum((a, b) == (0, 0) for _, a, b in motors(rig, n))
    starts = restarts(rig, n)
    assert len(starts) <= 1 and (zeros == 0) == (not starts) and motors(rig)[-1][1:] == (-61, -61)


def test_the_overhead_is_one_transaction_at_a_start_and_nothing_later():
    rig = ready()
    busy = []
    for _ in range(12):
        rig.sup.lease()
        rig.sup.command(0.2)
        t = rig.clock.t
        rig.driver.cycle()
        busy.append(rig.clock.t - t)
        rig.clock.t = t + CYCLE
    assert busy[0] == pytest.approx(0.009, abs=1e-6) and set(round(x, 6) for x in busy[1:]) == {0.006}      # 3 ms each


# ------------------------------------------------------------------------------ the zero fails, is late or is in doubt
def fault_on_restart(rig, action):
    rig.port.rules = [(third_zero(rig), action)]


@pytest.mark.parametrize("action", ["drop", ("delay", 0.030), ("delay", 0.2), ("reply", b"Invalid Command\r\n"), ("reply", b"O\r\n"),
                                    ("reply", b"OK"), ("extra", b"OK\r\n"), ("extra", b"7")], ids=str)
def test_no_target_follows_a_zero_that_is_not_known_to_be_executed(action):
    rig = ready()
    fault_on_restart(rig, action)
    n = len(rig.port.executed)
    r = rig.drive(0.2)
    assert motors(rig, n) and all((a, b) == (0, 0) for _, a, b in motors(rig, n)) and r.state == core.INHIBITED
    rig.port.rules = []
    for _ in range(15):                                  # it is repeated, and the start succeeds once the line is in order
        rig.drive(0.2)
    assert rig.driver.state == core.ACTIVE and len(restarts(rig, n)) == 1


@pytest.mark.parametrize("action", ["drop", ("reply", b"?\r\n"), ("delay", 0.1)], ids=str)
def test_a_zero_that_always_fails_ends_in_the_communication_fault_without_a_target(action):
    rig = ready()
    rig.port.rules = [(lambda line: line == b"m 0 0", action)]
    n = len(rig.port.executed)
    for _ in range(40):
        r = rig.drive(0.2)
    assert r.state == core.FAULT_COMM and all((a, b) == (0, 0) for _, a, b in motors(rig, n))


def test_targets_that_always_fail_are_a_fault_although_their_restart_zeros_are_answered():
    rig = ready()
    rig.port.rules = [(lambda line: line.startswith(b"m") and line != b"m 0 0", "drop")]
    for _ in range(60):
        r = rig.drive(0.2)
    assert r.state == core.FAULT_COMM


@pytest.mark.parametrize("k", [0, 1, 2, 3, 4, 5])
def test_a_restart_zero_written_only_in_part_starts_nothing(k):
    rig = ready()
    fault_on_restart(rig, ("short", k))
    n = len(rig.port.executed)
    r = rig.drive(0.2)
    assert r.state == core.INHIBITED and all((a, b) == (0, 0) for _, a, b in motors(rig, n))
    for _ in range(3):                                   # a fragment of a zero can be completed or replaced: never a target
        r = rig.drive(0.2)
    assert r.state == core.ACTIVE and len(restarts(rig, n)) == 1


# ------------------------------------------------------------------------- authority changes during the transaction
def during_restart(rig, act):
    """act() runs while the driver waits for the `OK` of the restart zero."""
    read, zero, done = rig.port.read, third_zero(rig), []

    def wrapped(timeout):
        if not done and rig.port.lines and rig.port.lines[-1][1] == b"m 0 0" and zero(b"m 0 0"):
            done.append(rig.clock.t)
            act()
        return read(timeout)
    rig.port.read = wrapped
    return done


ENDS = {"revoked": lambda r: r.sup.standby(), "held": lambda r: r.sup.lease(envelope=HOLD),
        "revoked and granted again": lambda r: (r.sup.standby(), r.sup.lease(), r.sup.command(0.2)),
        "held and released": lambda r: (r.sup.lease(envelope=HOLD), r.sup.lease(), r.sup.command(0.2)),
        "fault seen by the driver": lambda r: r.gate.interrupt("FLT-TEST"),
        "shutdown": lambda r: r.gate.interrupt("the driver process is ending"),
        "commanded zero": lambda r: r.sup.command(0.0),
        "command too old": lambda r: setattr(r.clock, "t", r.clock.t + 0.26),
        "lease expired": lambda r: setattr(r.clock, "t", r.clock.t + 0.31)}


@pytest.mark.parametrize("end", ENDS)
def test_authority_that_ends_during_the_restart_zero_sends_no_target(end):
    rig = ready()
    n = len(rig.port.executed)
    seen = during_restart(rig, lambda: ENDS[end](rig))
    r = rig.drive(0.2)
    assert seen, "the stimulus did not occur"
    assert motors(rig, n) and all((a, b) == (0, 0) for _, a, b in motors(rig, n))
    assert r.state == (core.ACTIVE if end == "commanded zero" else core.INHIBITED)


def test_interruptions_at_every_attempt_never_let_a_target_through():
    rig = ready()
    n = len(rig.port.executed)
    read, zero = rig.port.read, third_zero(rig)

    def wrapped(timeout):
        if rig.port.lines[-1][1] == b"m 0 0" and zero(b"m 0 0"):
            rig.sup.standby()
        return read(timeout)
    rig.port.read = wrapped
    for _ in range(30):
        rig.drive(0.2)
    assert all((a, b) == (0, 0) for _, a, b in motors(rig, n)) and len(motors(rig, n)) >= 30


def test_the_target_is_computed_after_the_zero_from_the_intent_and_limits_in_force_then():
    rig = ready()
    during_restart(rig, lambda: rig.sup.command(-0.2))
    rig.drive(0.2)
    assert rig.port.executed[-1][2:] == (-15, -15)       # the newer command, not the one planned before the zero
    rig = ready()
    slow = NEAR_DOG.__class__(**{**vars(NEAR_DOG), "linear": 0.02, "wheel": 0.02})
    during_restart(rig, lambda: (rig.sup.lease(envelope=slow), rig.sup.command(0.2, envelope=slow)))
    rig.drive(0.2, envelope=NORMAL)
    assert max(map(abs, rig.port.executed[-1][2:])) <= 6


@pytest.mark.parametrize("late, follows", [(0.010, True), (0.028, True), (0.034, False), (0.2, False)])
def test_the_zero_is_good_for_one_pid_frame(late, follows):
    """The process is suspended after the `OK`. Lease and command are still valid: only the age of the zero decides."""
    rig = ready()
    read, zero = rig.port.read, third_zero(rig)

    def wrapped(timeout):
        data = read(timeout)
        if data == b"OK\r\n" and zero(b"m 0 0") and not wrapped.done:
            wrapped.done = True
            rig.clock.t += late
        return data
    wrapped.done = False
    rig.port.read = wrapped
    n = len(rig.port.executed)
    r = rig.drive(0.2)
    assert wrapped.done and (motors(rig, n)[-1][1:] == (15, 15)) == follows
    assert (r.state == core.ACTIVE) == follows
    rig.drive(0.2, cycles=2)
    assert len(restarts(rig, n)) == 1


@pytest.mark.parametrize("answer", ["in time", "never"])
def test_a_stop_during_a_restart_is_confirmed_like_any_other(answer):
    """Authority ends while the restart zero is open. The driver sends the zero of the stop, in this cycle or, when the reply
    of the restart zero is awaited to its time limit, first thing in the next one; no poll and no quiet period comes before it."""
    rig = ready()
    if answer == "never":
        fault_on_restart(rig, "drop")
    during_restart(rig, rig.sup.standby)
    n = len(rig.port.executed)
    first = rig.drive(0.2)
    rig.port.rules = []
    second = rig.cycle()
    assert [x[1:] for x in rig.port.executed[n:]][:3] == [(b"e", 0, 0), (b"m", 0, 0), (b"m", 0, 0)]
    assert first.state == second.state == core.INHIBITED and not second.zero_unconfirmed
