"""E1: what the driver records when it withdraws, stops and starts (OD-INC4C-02; #71).

A lease and the command issued under it leave two processes and can arrive in either order. The order, and the point of the driver's cycle at
which the two arrive, are set here and not left to a scheduler: `at` runs a delivery directly before the n-th look of the driver at its
authority. What was written to the wire is judged from the fake device alone. Whether this order caused the event at f8fea63 is not known and not
claimed here."""

import json
import threading
import time

import pytest

from billiebot_base import authorization as a
from billiebot_base import motor_driver_core as core
from billiebot_base.diagnostics import DiagnosticWriter
from fakes import ZERO, Supervisor
from test_restart_resynchronization import ready

LEASE_FIRST, COMMAND_FIRST = "lease first", "command first"


def names(sup, lease_kw=None, **kw):
    """(deliver the next lease, deliver a command issued under it): the command can go first."""
    sequence = sup.seq + 1
    return lambda: sup.lease(**(lease_kw or {})), lambda: sup.command(0.1, sequence=sequence, **kw)


def at(rig, acts):
    """acts: {n: function}, run directly before the n-th look in the next cycle. Returns the looks that were made."""
    evaluate, looks = rig.gate.evaluate, []

    def look(now):
        looks.append(now)
        if (act := acts.get(len(looks))) is not None:
            act()
        return evaluate(now)
    rig.gate.evaluate = look
    return looks


def cycle(rig, acts=None):
    n = len(rig.port.executed)
    looks = at(rig, acts or {})
    r = rig.cycle()
    del rig.gate.evaluate
    if acts:
        assert len(looks) >= max(acts), "the delivery did not take place"
    return r, [(c.decode(), x, y) for _, c, x, y in rig.port.executed[n:]]


def of(r, kind):
    return [d for d in r.diagnostics if d["diagnostic"] == kind]


def moving():
    rig = ready()
    assert rig.drive(0.1, cycles=10).state == core.ACTIVE
    return rig


def nonzero(wire):
    return [x for x in wire if x[0] == "m" and x[1:] != (0, 0)]


# ------------------------------------------------------------------------------ order of the two
@pytest.mark.parametrize("place", ["before the cycle", "within the cycle", "after the cycle"])
def test_lease_first_never_interrupts_a_motion(place):
    rig = moving()
    lease, command = names(rig.sup)
    if place == "before the cycle":
        lease(), command()
        r, wire = cycle(rig)
    elif place == "within the cycle":
        r, wire = cycle(rig, {2: lease, 3: command})
    else:
        r, wire = cycle(rig)
        lease(), command()
        r, wire = cycle(rig)
    assert r.state == core.ACTIVE and not r.diagnostics and len(nonzero(wire)) == 1


@pytest.mark.parametrize("gap", ["its lease before the next look", "its lease between two looks", "its lease after the cycle"])
def test_command_first_while_moving(gap):
    """The command replaces the held one at once and is refused until its lease is there: at most a refusal within a valid grant. If a look
    falls into the gap the driver stops, and says why; there is no grace. The same command moves again, after a zero, when its lease has come."""
    rig = moving()
    lease, command = names(rig.sup)
    n = 0.0003
    if gap.endswith("next look"):
        def both():
            command()
            rig.clock.t += n
            lease()
        r, wire = cycle(rig, {2: both})
        assert r.state == core.ACTIVE and not of(r, "withdrawal") and nonzero(wire)
        return
    command()
    if gap.endswith("two looks"):
        r, wire = cycle(rig, {2: lease})
    else:
        r, wire = cycle(rig)
        assert not nonzero(wire) and r.state == core.INHIBITED
    w, = of(r, "withdrawal")
    assert (w["from"], w["to"], w["needs"], w["interrupted"]) == ("ACTIVE", "INHIBITED", a.COMMAND, False)
    assert w["cause"] == "refused" and "names a lease that was not received" in w["reasons"][0]
    assert w["lease_valid"] and w["command_names_lease"] == w["lease"] + 1 and w["epoch"] == w["command_epoch"] == rig.sup.epoch
    last = w["inputs"][-1]
    assert (last.what, last.sequence, last.effect) == ("command", w["lease"] + 1, "held, its lease is not") and last.number == w["after_input"]
    z = of(r, "zero")[0]
    assert z["cause"] == "no motion authority" and z["written"] and z["acknowledged"] and z["monotonic"] >= w["monotonic"]
    assert wire[0] == ("m", 0, 0), "the stop comes first"
    if gap.endswith("after the cycle"):
        lease()
        r, wire = cycle(rig)
        assert not of(r, "withdrawal")
    s, = of(r, "start")
    assert s["command_names_lease"] == s["lease"] and s["last_needs"] == a.COMMAND and s["withdrawn"] == w["monotonic"]
    assert [x.effect for x in s["inputs"][-2:]] == ["held, its lease is not", "renewal"], "the order in which the two arrived is on record"
    assert nonzero(wire) == [("m", *s["target"])] and wire[wire.index(("m", *s["target"])) - 1] == ("m", 0, 0), "a start has its own zero"
    assert rig.gate.counters.revocations == 0


@pytest.mark.parametrize("order", [LEASE_FIRST, COMMAND_FIRST])
@pytest.mark.parametrize("delay", [0, 1, 4])
def test_the_first_grant_in_either_order_and_late(order, delay):
    """The grant of a request reaches the driver some cycles after the command that relies on it, or before it. The gate accepts no command from before a
    grant, so that in the second order the first motion waits for the next command. Nothing moves before."""
    rig = ready()
    rig.sup.standby()
    lease, command = names(rig.sup)
    first, second = (lease, command) if order == LEASE_FIRST else (command, lease)
    first()
    for _ in range(delay):
        r, wire = cycle(rig)
        assert not nonzero(wire) and r.state == core.INHIBITED and not of(r, "withdrawal") and not of(r, "start"), "nothing was withdrawn"
    second()
    if order == COMMAND_FIRST:
        r, wire = cycle(rig)
        assert not nonzero(wire) and r.decision.needs == a.NEW_COMMAND and not r.diagnostics
        rig.sup.command(0.1)
    r, wire = cycle(rig)
    s, = of(r, "start")
    assert r.state == core.ACTIVE and len(nonzero(wire)) == 1 and s["withdrawn"] is None and s["acknowledged"]
    if delay or order == COMMAND_FIRST:
        assert s["last_needs"] == a.NEW_COMMAND
    effects = [x.effect for x in s["inputs"] if x.effect not in ("no motion authority", "the command is stale")]
    assert effects == (["grant", "held"] if order == LEASE_FIRST else ["held, its lease is not", "grant", "held"])


# ------------------------------------------------------------------- what is not a matter of order
def test_a_revocation_needs_a_new_authorization():
    rig = moving()
    rig.sup.standby()
    r, wire = cycle(rig)
    w, = of(r, "withdrawal")
    assert w["needs"] == a.AUTHORIZATION and w["interrupted"] and not w["lease_valid"] and w["interruptions"] == w["interruptions_at_begin"] + 1
    assert "revoked" in w["reasons"][0] and w["inputs"][-1].effect == "revocation" and wire[0] == ("m", 0, 0) and not nonzero(wire)
    rig.sup.command(0.1)                                     # names the revoking lease
    r, wire = cycle(rig)
    assert not nonzero(wire) and not of(r, "start") and not of(r, "withdrawal")
    rig.drive(0.1)
    assert rig.driver.state == core.ACTIVE


def test_a_lease_that_runs_out_needs_a_renewal():
    rig = moving()
    rig.clock.t += 0.31
    r, wire = cycle(rig)
    w, = of(r, "withdrawal")
    assert w["needs"] == a.LEASE and [x.effect for x in w["inputs"][-1:]] == ["the lease expired"] and not nonzero(wire)


def test_a_stale_command_needs_a_command():
    rig = moving()
    for _ in range(3):
        rig.clock.t += 0.09
        rig.sup.lease()
    r, _ = cycle(rig)
    w, = of(r, "withdrawal")
    assert w["needs"] == a.COMMAND and w["reasons"] == ("the authorized command is stale",) and w["lease_valid"] and w["command_age"] != w["command_age"]


def test_a_missed_brief_hold_is_found_in_the_count():
    """The hold and its release were overwritten before they were taken; the next lease carries another count. The driver stops also when the new
    command is there already, and the record says that authority had been interrupted, not that something is missing."""
    rig = moving()
    rig.sup.lease(interruption=2)
    r, wire = cycle(rig)
    w, = of(r, "withdrawal")
    assert w["needs"] == a.NEW_COMMAND and w["interrupted"] and w["supervisor_interruption"] == 2
    assert w["inputs"][-1].effect == "renewal after a missed interruption" and not nonzero(wire)
    rig = moving()
    rig.sup.lease(interruption=2), rig.sup.command(0.1)
    r, wire = cycle(rig)
    w, = of(r, "withdrawal")
    assert w["needs"] == "" and w["cause"] == "authority was interrupted since the cycle began" and wire[0] == ("m", 0, 0) and of(r, "start")


def test_a_received_hold_and_its_release():
    rig = moving()
    rig.sup.lease(envelope=ZERO)
    r, wire = cycle(rig)
    w, = of(r, "withdrawal")
    assert w["needs"] == a.NEW_COMMAND and w["inputs"][-1].effect == "hold" and not nonzero(wire)


def test_a_terminal_fault_waits_for_a_new_process():
    rig = ready()
    rig.drive(0.2, cycles=60)
    rig.port.restart()                                       # the counts begin again
    rig.sup.lease(), rig.sup.command(0.1)
    r, wire = cycle(rig)
    assert r.state == core.FAULT_RESET
    w, = of(r, "withdrawal")
    z, = of(r, "zero")
    assert (w["to"], w["needs"]) == ("FAULT_RESET", a.PROCESS) and "reset detected" in w["cause"]
    assert z["cause"] == "a reset of the Motor Nano was recognized" and z["acknowledged"] and not nonzero(wire)
    for _ in range(5):
        rig.sup.lease(), rig.sup.command(0.1)
        r, wire = cycle(rig)
        assert not r.diagnostics and [x[0] for x in wire] == ["e"]


def test_the_acknowledgement_of_a_stop_is_attributed():
    """The `OK` of the last target is late: that a zero was executed is known, that its own `OK` came is not."""
    rig = moving()
    rig.port.rules.append((lambda line: line.startswith(b"m") and line != b"m 0 0 0" and line != b"m 0 0", "drop"))
    rig.sup.lease(), rig.sup.command(0.1)
    cycle(rig)
    rig.port.rules.clear()
    rig.sup.standby()
    r, _ = cycle(rig)
    z = of(r, "zero")[0]
    assert z["written"] and not z["acknowledged"] and not z["executed"] and z["cause"] == "no motion authority", z


# --------------------------------------------------------------------------- bounded, not in the way
def test_the_history_and_the_records_of_a_cycle_are_bounded():
    rig = moving()
    for _ in range(500):
        rig.sup.lease(), rig.sup.command(0.1)
    assert len(rig.gate.recent()) == a.INPUTS
    for _ in range(3 * core.DIAGNOSTICS):
        rig.driver._diagnose("x", 0.0)
    assert len(rig.driver._diagnostics) == core.DIAGNOSTICS


def test_a_blocked_logger_costs_records_and_no_time():
    gate, lines = threading.Event(), []

    def write(line):
        gate.wait(5.0)
        lines.append(json.loads(line))
    w = DiagnosticWriter(write, size=10)
    t = time.monotonic()
    for k in range(1000):
        w.offer(({"diagnostic": "x", "k": k, "age": float("nan"), "inputs": (a.Input(1, 0.5, "lease", 1, 2, 3, "renewal"),)},))
    assert time.monotonic() - t < 0.5 and w.lost >= 985
    gate.set()
    w.close(5.0)
    assert 10 <= len(lines) <= 11 and lines[0]["k"] == 0 and lines[0]["age"] is None and lines[0]["inputs"][0]["effect"] == "renewal"
    assert sum(x.get("records_lost_before", 0) for x in lines) == w.lost


def test_a_logger_that_fails_ends_nothing():
    w = DiagnosticWriter(lambda line: 1 / 0)
    w.offer(({"k": 1}, {"k": 2}))
    w.close(5.0)
    assert w.lost == 2 and not w._thread.is_alive()


def test_what_each_loss_waits_for(v=0.1):
    """What each kind of loss waits for, straight from the gate."""
    clock = type("C", (), {"t": 10.0})()
    gate = a.AuthorizationGate(0.25, 0.30)
    sup = Supervisor(gate, clock)
    assert gate.evaluate(clock.t).needs == a.AUTHORIZATION
    sup.standby()
    sup.lease()
    assert gate.evaluate(clock.t).needs == a.NEW_COMMAND
    sup.command(v)
    d = gate.evaluate(clock.t)
    assert d.permitted and d.needs == "" and d.command_sequence == d.lease_sequence
    gate.set_publishers(2, 1, clock.t)
    assert gate.evaluate(clock.t).needs == a.AUTHORIZATION
    gate.set_publishers(1, 1, clock.t)
    sup.lease(), sup.command(v)
    assert gate.evaluate(clock.t).needs == a.AUTHORIZATION and gate.recent()[-2].effect == "refused: new authorization needed"
    assert a.AuthorizationGate(0.25, 0.30, ("no sign record",)).evaluate(1.0).needs == a.PROCESS
