"""E1: what a held command is still worth when its context or its time changes (INC4-F01, INC4-F02; SW §23.3; OD-INC4-01; #89).

Every case states what the wire may show, from the instants the test chose. `Pair` has the driver's own gate behind the arbiter.
"""

import math

import pytest

from bench import DT, Pair, zero
from bench import origin as origin_of
from world import MAN, NAV

FRESH = 0.25


def ramping():
    """Mission under context A, one Twist of A accepted; the output still accelerates."""
    b = Pair()
    b.standby()
    b.lease()
    b.context()
    b.out()
    b.pass_time(DT)
    b.lease()
    b.send(0.1)
    o = b.out()
    assert o.v == pytest.approx(0.5 * DT, rel=1e-3)
    return b


def next_cycle(b):
    b.pass_time(DT)
    b.lease()
    o = b.out()
    return o, b.driver.evaluate(b.t)


def moves(o, d):
    return not zero(o) or (d.permitted and (d.v, d.w) != (0.0, 0.0))


# ------------------------------------------------------------------------------- INC4-F01: navigation context
CHANGES = {
    "another instance, later boundary": lambda b: b.context(instance_id="B", valid_from=b.wall + 10**7),
    "another instance, earlier boundary": lambda b: b.context(instance_id="B", valid_from=1),
    "same instance, later boundary": lambda b: b.context(valid_from=b.wall),
    "withdrawn": lambda b: b.context(output_bound=False),
    "no boundary": lambda b: b.context(valid_from=0),
    "another host": lambda b: b.context(host="pi"),
    "another mission": lambda b: b.context(mission_id="x"),
    "another interval": lambda b: b.context(interruption=9),
    "another epoch": lambda b: b.context(lease_epoch=6),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_held_twist_ends_with_the_context_that_vouched_for_it(change):
    """INC4-F01: no new Twist is supplied. The held one is not output under a context it does not belong to."""
    b = ramping()
    b.pass_time(0.005)
    CHANGES[change](b)
    for _ in range(12):
        assert not moves(*next_cycle(b)), change


@pytest.mark.parametrize("gap", [0.0, 0.004])
def test_a_context_withdrawn_and_restored_between_two_cycles(gap):
    """The arbiter's cycle never sees the withdrawal. What the held Twist belonged to had ended all the same."""
    b = ramping()
    first = b.wall
    b.pass_time(0.005)
    b.context(output_bound=False)
    b.pass_time(gap)
    b.context(valid_from=first - 10**8)
    assert not moves(*next_cycle(b))


@pytest.mark.parametrize("change", ["another instance, later boundary", "same instance, later boundary", "withdrawn"])
def test_only_a_fresh_eligible_twist_resumes(change):
    b = ramping()
    old = b.wall
    b.pass_time(0.005)
    CHANGES[change](b)
    who = "B" if change.startswith("another") else "nav"
    bound = b.wall + 2 * 10**7
    b.context(instance_id=who, valid_from=bound)
    b.a.on_navigation(0.1, 0.0, old + 1, b.t, b.wall)                                 # late delivery of a Twist of A
    b.send(0.1)                                                                        # published before the boundary
    assert not moves(*next_cycle(b))
    assert b.wall > bound
    b.send(0.1)
    o, d = next_cycle(b)
    assert moves(o, d) and o.v <= 0.5 * 0.1 + 1e-9


def test_a_context_of_the_replaced_instance_that_arrives_late_restores_nothing():
    b = ramping()
    stamp = b.wall
    b.pass_time(0.005)
    b.context(instance_id="B", valid_from=b.wall)
    for late in (stamp + 1, stamp + 2):                                                # stamped before B's: reordered
        b.pass_time(0.001)
        b.context(instance_id="nav", valid_from=1, stamp=late)
        b.a.on_navigation(0.1, 0.0, stamp + 10**6, b.t, b.wall)                        # a Twist from before B's boundary
        assert not moves(*next_cycle(b))
    b.send(0.1)
    assert moves(*next_cycle(b))                                                       # B is still the producer


def test_two_producers_that_both_speak_vouch_for_nothing():
    """The Twist has no author: while a replaced instance goes on speaking, none can be attributed."""
    b = ramping()
    b.context(instance_id="B")
    b.pass_time(0.01)
    b.send(0.1)
    assert moves(*next_cycle(b))
    for _ in range(6):
        b.context(instance_id="nav", valid_from=1)
        b.pass_time(0.01)
        b.context(instance_id="B", valid_from=1)
        b.send(0.1)
        assert not moves(*next_cycle(b))


@pytest.mark.parametrize("age, valid", [(2.9, True), (3.1, False)])
def test_a_retained_context_is_as_old_as_its_stamp(age, valid):
    """The topic is latched: a restarted arbiter receives the last context of a producer that may have ended long ago."""
    b = Pair()
    b.standby()
    b.lease()
    b.out()
    b.pass_time(0.01)
    b.context(valid_from=1, stamp=b.wall - round(age * 1e9))
    b.send(0.1)
    o, d = next_cycle(b)
    assert moves(o, d) == valid


def test_compatible_renewals_interrupt_nothing():
    b = Pair()
    b.moving()
    bound = b.wall - 10**9
    for k in range(60):
        b.pass_time(DT)
        b.lease()
        b.context(valid_from=bound)
        if k % 3 == 0:
            b.send(0.1)
        assert b.out().v == pytest.approx(0.1), k


# -------------------------------------------------------------------------------- INC4-F02: age of a manual input
def manual():
    b = Pair(source=MAN)
    b.standby()
    b.lease()
    b.out()
    for _ in range(12):                                                                # a session that has lasted a while
        b.pass_time(0.1)
        b.lease()
    return b


@pytest.mark.parametrize("held, delay", [(1.0, 0.0), (0.0, 1.0), (0.25, 0.0), (0.0, 0.25), (0.251, 0.0), (0.2, 0.06), (30.0, 0.0)])
def test_an_operator_input_is_as_old_as_its_receipt_at_the_gateway(held, delay):
    """INC4-F02: held before publication, delayed on the way, or both."""
    b = manual()
    b.send(0.1, held=held, delay=delay)
    o, d = b.out(), b.driver.evaluate(b.t)
    assert not moves(o, d) and o.input is None
    assert not moves(*next_cycle(b))


@pytest.mark.parametrize("held, delay", [(0.0, 0.0), (0.1, 0.0), (0.0, 0.1), (0.1, 0.1), (0.249, 0.0), (0.2, 0.049)])
def test_an_input_below_the_limit_is_used_and_its_origin_is_kept(held, delay):
    b = manual()
    origin = b.wall - round((held + delay) * 1e9)
    b.send(0.1, held=held, delay=delay)
    o = b.out()
    assert moves(o, b.driver.evaluate(b.t))
    assert o.input_age == pytest.approx(held + delay, abs=1e-6) and abs(origin_of(o) - origin) <= 1
    left = FRESH - held - delay
    b.pass_time(left + 0.001)
    b.lease()
    assert not moves(b.out(), b.driver.evaluate(b.t))


def test_the_age_advances_with_the_monotonic_clock():
    b = manual()
    b.send(0.1, held=0.05)
    ages = []
    for _ in range(5):
        b.pass_time(DT)
        b.lease()
        ages.append(b.out().input_age)
    assert ages == pytest.approx([0.05 + (k + 1) * DT for k in range(5)], abs=1e-6)


def test_republishing_an_old_input_gives_it_no_new_life():
    """The gateway repeats one input; every publication is new to DDS."""
    b = manual()
    origin, moved = b.wall, []
    for k in range(30):
        b.send(0.1, stamp=origin)
        if moves(b.out(), b.driver.evaluate(b.t)):
            moved.append(b.wall - origin)
        b.pass_time(DT)
        b.lease()
    assert moved and max(moved) < FRESH * 1e9


@pytest.mark.parametrize("wait", [0.0, 0.26, 2.0])
def test_a_duplicate_or_reordered_input_is_refused_also_after_the_held_one_has_expired(wait):
    b = manual()
    b.pass_time(0.1)
    b.lease()
    origin = b.wall
    b.send(0.1)
    assert moves(b.out(), b.driver.evaluate(b.t))
    b.pass_time(FRESH + 0.01)
    b.lease()
    assert not moves(b.out(), b.driver.evaluate(b.t))
    b.pass_time(wait)
    b.lease()
    for stamp in (origin, origin - 5 * 10**7):
        b.send(-0.1, stamp=stamp)
        assert not moves(*next_cycle(b))


@pytest.mark.parametrize("stamp", ["zero", "future", "after its publication"])
def test_unusable_time_evidence_moves_nothing(stamp):
    """Neither by itself nor by leaving an earlier input in force: the gateway's clock is not known any more."""
    for before in (False, True):
        b = manual()
        if before:
            b.send(0.1)
            assert moves(b.out(), b.driver.evaluate(b.t))
            b.pass_time(0.02)
        if stamp == "zero":
            b.send(0.15, stamp=0)
        elif stamp == "future":
            b.send(0.15, stamp=b.wall + 5 * 10**7)
        else:
            b.send(0.15, delay=0.1, stamp=b.wall - 5 * 10**7)
        assert not moves(*next_cycle(b)), before


@pytest.mark.parametrize("step", [-3600.0, -0.9, -0.2, 0.2, 0.9, 3600.0])
@pytest.mark.parametrize("source", [MAN, NAV])
def test_a_clock_step_makes_no_old_input_new(source, step):
    """An input of 1.0 s ago and the held one, with the system clock stepped in between."""
    b = Pair(source=source)
    b.moving()
    old = b.wall
    for _ in range(10):
        b.pass_time(0.1)
        b.lease()
        b.out()
    b.wall += round(step * 1e9)
    if source == NAV:
        b.context(valid_from=1)
    for _ in range(6):
        if source == NAV:
            b.a.on_navigation(0.1, 0.0, old + 1, b.t, b.wall)
        else:
            b.send(0.1, stamp=old + 1)
        assert not moves(*next_cycle(b))
    if step > 0:                                                                       # set back: refused until it catches up
        if source == NAV:
            b.context(valid_from=1)
        b.send(0.1)
        assert moves(*next_cycle(b))


def test_the_held_input_does_not_survive_a_step_of_the_clock_it_is_measured_with():
    for step in (-0.1, 0.1):
        b = Pair(source=MAN)
        b.moving()
        b.pass_time(0.01)
        b.wall += round(step * 1e9)
        assert not moves(*next_cycle(b))


def test_a_new_session_accepts_new_inputs_and_none_of_the_old_one():
    b = Pair(source=MAN)
    b.moving()
    old = b.wall
    b.interruption += 1
    b.standby()
    b.pass_time(0.1)
    b.lease(session_id="s2")
    b.send(0.1, stamp=old + 1)                                                         # the old session's identifier
    b.send(0.1, stamp=old + 2, session_id="s2")                                        # relabelled: formed before this interval
    assert not moves(b.out(), b.driver.evaluate(b.t))
    b.pass_time(DT)
    b.lease(session_id="s2")
    b.send(0.1, session_id="s2")
    assert moves(b.out(), b.driver.evaluate(b.t))


def test_a_fresh_zero_acts_in_the_same_cycle():
    b = Pair(source=MAN)
    b.moving()
    b.pass_time(DT)
    b.lease()
    b.send(0.0, 0.0, held=0.02)
    o = b.out()
    assert zero(o) and o.input is not None and o.input_age == pytest.approx(0.02, abs=1e-6) and not math.isnan(o.input_age)
