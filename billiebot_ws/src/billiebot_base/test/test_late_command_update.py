"""E1: a command that arrives while a target is being computed cannot start the wheels without a fresh `m 0 0` (INC4B2-F01;
OD-INC4B-01; SW §13.4; #71, #88).

The driver stands ACTIVE at zero under a valid lease. A second thread delivers the next command to the actual authorization gate at a
chosen look of the driver at its authority; two barriers make the order certain, so nothing depends on the scheduler. `restarts` of
test_restart_resynchronization.py judges the wire without asking the driver."""

import threading

import pytest

from billiebot_base import motor_driver_core as core
from fakes import NEAR_DOG, NORMAL, TF, ZERO
from test_restart_resynchronization import motors, ready, restarts

RESTING = [0.0, 0.0005]                                      # [m/s] both are (0, 0) counts per frame
BEFORE_FINAL = "before the look that follows the first target"
AFTER_FINAL = "after the driver's last look"


class Other(threading.Thread):
    """Runs `act` once, between the two barriers, while the thread of the driver waits in between."""

    def __init__(self, act):
        super().__init__(daemon=True)
        self.act, self.go, self.done = act, threading.Barrier(2, timeout=5.0), threading.Barrier(2, timeout=5.0)
        self.start()

    def run(self):
        self.go.wait()
        self.act()
        self.done.wait()

    def deliver(self):
        assert threading.current_thread() is not self
        self.go.wait()
        self.done.wait()
        self.join(5.0)
        assert not self.is_alive()


def resting(v=0.0, cycles=8, **kw):
    """ACTIVE at zero for some cycles: every one of them wrote an acknowledged `m 0 0`."""
    rig = ready()
    r = rig.drive(v, cycles=cycles, **kw)
    assert r.state == core.ACTIVE and [x[1:] for x in motors(rig)[-cycles:]] == [(0, 0)] * cycles
    return rig


def at_look(rig, act, n=1, thread=True):
    """act() directly before the n-th look at the authority after a first target was computed in the next cycle. On the reviewed
    revision the first such look is the final decision."""
    plan, evaluate, state = rig.driver._plan, rig.gate.evaluate, {"planned": 0, "looks": 0, "at": None}
    other = Other(act) if thread else None

    def planned(d):
        out = plan(d)
        state["planned"] += 1
        state.setdefault("first", out[0].counts)
        return out

    def look(now):
        if state["planned"] and state["at"] is None:
            state["looks"] += 1
            if state["looks"] == n:
                state["at"] = len(rig.port.executed)
                other.deliver() if other else act()
        return evaluate(now)
    rig.driver._plan, rig.gate.evaluate = planned, look
    return state


def one_cycle(rig, v=0.0, **kw):
    n = len(rig.port.executed)
    r = rig.drive(v, **kw)
    return r, [(c.decode(), a, b) for _, c, a, b in rig.port.executed[n:]], n


# ---------------------------------------------------------------------------------------------- the finding itself
@pytest.mark.parametrize("v", RESTING)
def test_a_zero_that_becomes_a_target_at_the_last_look_gets_its_own_restart_zero(v):
    """INC4B2-F01, as reviewed: the trace was e, m 15 15."""
    rig = resting(v)
    state = at_look(rig, lambda: rig.sup.command(0.1))
    r, wire, n = one_cycle(rig, v)
    assert state["first"] == (0, 0) and state["at"] == n + 1, "the update did not come between the first target and the last look"
    assert wire == [("e", 0, 0), ("m", 0, 0), ("m", 15, 15)] and r.state == core.ACTIVE
    assert restarts(rig, n) == [(15, 15)]
    zero, first = rig.port.executed[-2][0], rig.port.executed[-1][0]
    assert 0.0 < first - zero <= TF
    assert [at for at, reply, k in rig.port.answers if k == n + 1 and reply == b"OK\r\n" and zero < at <= first], "no OK of its own"


def test_the_ordinary_start_is_unchanged():
    rig = resting()
    _, wire, n = one_cycle(rig, 0.1)
    assert wire == [("e", 0, 0), ("m", 0, 0), ("m", 15, 15)] and restarts(rig, n) == [(15, 15)]


@pytest.mark.parametrize("cycles", [1, 2, 8, 30])
@pytest.mark.parametrize("new", [(0.1, 0.0), (-0.2, 0.0), (0.0, 0.8), (0.1, 0.5)], ids=["ahead", "back", "pivot", "arc"])
def test_every_kind_of_late_start_is_covered(new, cycles):
    rig = resting(cycles=cycles)
    at_look(rig, lambda: rig.sup.command(*new))
    n = len(rig.port.executed)
    rig.drive(0.0)
    del rig.gate.evaluate, rig.driver._plan
    rig.drive(*new, cycles=6)
    assert len(restarts(rig, n)) == 1 and rig.driver.state == core.ACTIVE


# --------------------------------------------------------------------------------- the update at every other moment
@pytest.mark.parametrize("n", [1, 2])
def test_an_update_at_any_look_of_the_cycle_starts_correctly_or_later(n):
    """At the first look the target of this cycle changes; the second is that of the report and too late for it. Never without its zero."""
    rig = resting()
    state = at_look(rig, lambda: rig.sup.command(0.1), n)
    k = len(rig.port.executed)
    rig.drive(0.0)
    del rig.gate.evaluate, rig.driver._plan
    rig.drive(0.1, cycles=2)
    assert state["at"] is not None and len(restarts(rig, k)) == 1 and rig.driver.state == core.ACTIVE


def test_an_update_after_the_last_look_waits_for_the_next_cycle():
    rig = resting()
    send, done = rig.driver._send, []

    def late(target, following, cause=""):
        if not done:
            done.append(target.counts)
            Other(lambda: rig.sup.command(0.1)).deliver()
        return send(target, following, cause)
    rig.driver._send = late
    _, wire, n = one_cycle(rig)
    assert done == [(0, 0)] and wire == [("e", 0, 0), ("m", 0, 0)]
    _, wire, _ = one_cycle(rig, 0.1)
    assert wire == [("e", 0, 0), ("m", 0, 0), ("m", 15, 15)] and len(restarts(rig, n)) == 1


def in_handshake(rig, act, state):
    """act() by another thread while the driver waits for the `OK` of the restart zero that the update of `at_look` made necessary."""
    read, seen = rig.port.read, []

    def wrapped(timeout):
        if not seen and state["at"] is not None and len(rig.port.lines) == state["at"] + 1 and rig.port.lines[-1][1] == b"m 0 0":
            assert rig.port.pending, "the reply is already there"
            seen.append(rig.clock.t)
            Other(act).deliver()
        return read(timeout)
    rig.port.read = wrapped
    return seen


CHANGES = {"back to zero": (lambda r: r.sup.command(0.0), core.ACTIVE),
           "too small": (lambda r: r.sup.command(0.0005), core.ACTIVE),
           "command expired": (lambda r: setattr(r.clock, "t", r.clock.t + 0.26), core.INHIBITED),
           "lease expired": (lambda r: setattr(r.clock, "t", r.clock.t + 0.31), core.INHIBITED),
           "revoked": (lambda r: r.sup.standby(), core.INHIBITED),
           "revoked and granted again": (lambda r: (r.sup.standby(), r.sup.lease(), r.sup.command(0.1)), core.INHIBITED),
           "another mission": (lambda r: (r.sup.lease(mission_id="m2"), r.sup.command(0.1)), core.INHIBITED),
           "held": (lambda r: r.sup.lease(envelope=ZERO), core.INHIBITED),
           "held and released": (lambda r: (r.sup.lease(envelope=ZERO), r.sup.lease(), r.sup.command(0.1)), core.INHIBITED),
           "driver fault": (lambda r: r.gate.interrupt("FLT-TEST"), core.INHIBITED)}


@pytest.mark.parametrize("change", CHANGES)
def test_what_changes_during_the_handshake_of_a_late_start_decides(change):
    act, state = CHANGES[change]
    rig = resting()
    seen = in_handshake(rig, lambda: act(rig), at_look(rig, lambda: rig.sup.command(0.1)))
    r, wire, n = one_cycle(rig)
    assert seen and not [x for x in wire if x[0] == "m" and x[1:] != (0, 0)], wire
    assert r.state == state
    del rig.gate.evaluate, rig.driver._plan
    rig.sup.standby()
    rig.drive(0.1, cycles=6)                                 # the start is only put off
    assert len(restarts(rig, n)) == 1 and rig.driver.state == core.ACTIVE


@pytest.mark.parametrize("where", ["at the last look", "in the handshake"])
def test_a_tighter_limit_applies_to_the_late_start(where):
    slow = NEAR_DOG.__class__(**{**vars(NEAR_DOG), "linear": 0.02, "wheel": 0.02})
    rig = resting()
    tighten = lambda: (rig.sup.lease(envelope=slow), rig.sup.command(0.2, envelope=slow))                    # noqa: E731
    looked = at_look(rig, (lambda: rig.sup.command(0.2)) if where == "in the handshake" else tighten)
    seen = in_handshake(rig, tighten, looked) if where == "in the handshake" else [True]
    _, wire, n = one_cycle(rig)
    assert seen
    assert wire[:2] == [("e", 0, 0), ("m", 0, 0)] and 0 < max(map(abs, wire[2][1:])) <= 6 and len(restarts(rig, n)) == 1


@pytest.mark.parametrize("which", ["issued", "current"])
def test_both_the_limits_in_force_and_those_of_issue_hold_for_a_late_start(which):
    """A command from under one envelope while the other is in force: the tighter one of the two."""
    slow = NEAR_DOG.__class__(**{**vars(NEAR_DOG), "linear": 0.02, "wheel": 0.02})
    a, b = (slow, NORMAL) if which == "issued" else (NORMAL, slow)
    rig = resting(envelope=a)

    def act():
        rig.sup.command(0.2, envelope=a)
        rig.sup.lease(envelope=b)
    at_look(rig, act)
    n = len(rig.port.executed)
    rig.drive(0.0, envelope=a)
    sent = [x for x in motors(rig, n) if x[1:] != (0, 0)]
    assert len(sent) == 1 and max(map(abs, sent[0][1:])) <= 6 and len(restarts(rig, n)) == 1


@pytest.mark.parametrize("action", ["drop", ("delay", 0.030), ("delay", 0.2), ("reply", b"Invalid Command\r\n"), ("extra", b"OK\r\n"),
                                    ("extra", b"7"), ("short", 0), ("short", 3)], ids=str)
def test_a_late_start_with_a_doubtful_zero_is_put_off(action):
    rig = resting()
    looked, hit = at_look(rig, lambda: rig.sup.command(0.1)), []

    def its_zero(line):
        if line == b"m 0 0" and looked["at"] is not None and not hit:
            hit.append(line)
            return True
        return False
    rig.port.rules = [(its_zero, action)]
    r, wire, n = one_cycle(rig)
    assert hit and not [x for x in wire if x[0] == "m" and x[1:] != (0, 0)] and r.state == core.INHIBITED
    rig.port.rules = []
    del rig.gate.evaluate, rig.driver._plan
    rig.drive(0.1, cycles=15)
    assert rig.driver.state == core.ACTIVE and len(restarts(rig, n)) == 1


@pytest.mark.parametrize("late, follows", [(0.028, True), (0.034, False)])
def test_the_zero_of_a_late_start_is_good_for_one_frame(late, follows):
    rig = resting()
    at_look(rig, lambda: rig.sup.command(0.1))
    read = rig.port.read

    def wrapped(timeout):
        data = read(timeout)
        if data == b"OK\r\n" and rig.port.lines[-2][1] == b"e" and rig.port.lines[-1][1] == b"m 0 0" and not wrapped.done:
            wrapped.done = True
            rig.clock.t += late
        return data
    wrapped.done = False
    rig.port.read = wrapped
    _, wire, n = one_cycle(rig)
    assert wrapped.done and ([x for x in wire if x[1:] != (0, 0)] == [("m", 15, 15)]) == follows


# ------------------------------------------------------------------------------------------- repeated updates, no lock-up
def test_an_intent_that_never_settles_is_bounded_and_ends_in_a_zero():
    """A new command at every look: no unbounded computing, no target from an intent that is over; motion resumes afterwards."""
    rig = resting()
    evaluate, plan, count = rig.gate.evaluate, rig.driver._plan, [0, 0]

    def look(now):
        if count[0]:
            count[1] += 1
            rig.sup.command(0.05 + 0.001 * (count[1] % 50))
        return evaluate(now)

    def planned(d):
        count[0] += 1
        return plan(d)
    rig.gate.evaluate, rig.driver._plan = look, planned
    t = rig.clock.t
    r, wire, n = one_cycle(rig)
    assert count[0] <= 6 and rig.clock.t - t < 0.05
    assert all(x[1:] == (0, 0) for x in wire) and r.state == core.INHIBITED
    del rig.gate.evaluate, rig.driver._plan
    rig.drive(0.1, cycles=3)
    assert len(restarts(rig, n)) == 1 and rig.driver.state == core.ACTIVE


def test_updates_during_regulation_need_no_reset():
    """The same interleaving while the wheels are regulated: the newer target goes out and the PID frames are not disturbed."""
    rig = ready(12)
    n = len(rig.port.executed)
    for k in range(20):
        at_look(rig, lambda k=k: rig.sup.command(0.1 + 0.005 * (k % 4)))
        rig.drive(0.2)
        del rig.gate.evaluate, rig.driver._plan
    sent = motors(rig, n)
    assert len(sent) == 20 and all(x[1:] != (0, 0) for x in sent)


def test_a_late_stop_is_not_delayed():
    """The other direction: the target is non-zero, and a zero or a revocation arrives at the last look."""
    for act, state in ((lambda r: r.sup.command(0.0), core.ACTIVE), (lambda r: r.sup.standby(), core.INHIBITED)):
        rig = ready(12)
        at_look(rig, lambda: act(rig))
        r, wire, _ = one_cycle(rig, 0.2)
        assert wire[0] == ("e", 0, 0) and r.state == state
        assert wire[1:] == [("m", 0, 0)] if state == core.INHIBITED else max(map(abs, wire[1][1:])) < 61 and len(wire) == 2


def test_alternating_between_rest_and_motion_for_a_hundred_starts():
    rig = resting(cycles=2)
    n = len(rig.port.executed)
    for k in range(100):
        at_look(rig, lambda: rig.sup.command(0.1 if k % 2 else -0.1))
        rig.drive(0.0)
        del rig.gate.evaluate, rig.driver._plan
        rig.drive(0.0, cycles=1 + k % 3)
    assert len(restarts(rig, n)) == 100
