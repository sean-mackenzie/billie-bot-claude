"""E1: a navigation binding that returns is a boundary of its own (INC4B2-F04; SW §23.3; V2-SAF-003; OD-INC4-01; #89).

T is the instant at which the binding ends. A Twist published before the binding returned can be delivered after it: it was formed while
nothing vouched for the pipeline. Every output is judged by the arbiter and by the driver's own gate behind it (`Pair`)."""

import pytest

from bench import DT, Pair, zero
from world import MAN

MS = 10**6


def bound(cycles=15):
    """Mission under context A with an accepted Twist. Returns the bench and the boundary A stated at the beginning."""
    b = Pair()
    b.moving(cycles=cycles)
    b.old = b.wall - 10**9
    return b


def still(b):
    """No motion in the output and none that the driver would execute."""
    o = b.out()
    d = b.driver.evaluate(b.t)
    return zero(o) and not (d.permitted and (d.v, d.w) != (0.0, 0.0))


def moves(b):
    o = b.out()
    d = b.driver.evaluate(b.t)
    return not zero(o) and d.permitted and (d.v, d.w) != (0.0, 0.0)


def deliver(b, published, v=0.1):
    """The Twist published at `published` [ns after T] arrives now."""
    b.a.on_navigation(v, 0.0, b.T + published, b.t, b.wall)


def to(b, ms):
    """Goes on to T + ms."""
    b.pass_time((b.T + round(ms * MS) - b.wall) * 1e-9)


def resumes(b):
    """A Twist published from now on brings the motion back."""
    b.pass_time(0.001)
    b.lease()
    b.send(0.1)
    b.out()
    b.pass_time(DT)
    b.lease()
    b.send(0.1)
    return moves(b)


INVALID = {"no producer": dict(instance_id=""), "unbound": dict(output_bound=False), "no boundary": dict(valid_from=0), "another host": dict(host="pi"),
           "another mission": dict(mission_id="x"), "another epoch": dict(lease_epoch=6), "another interval": dict(interruption=9)}


# ---------------------------------------------------------------------------------------------- the finding itself
@pytest.mark.parametrize("back", ["nav", "B"], ids=["the same producer", "another producer"])
@pytest.mark.parametrize("why", INVALID)
def test_a_twist_from_the_gap_does_not_move_after_the_binding_returned(why, back):
    """INC4B2-F04, as reviewed: ended at T, published at T + 10 ms, restored at T + 30 ms with the old boundary, delivered at T + 50 ms,
    judged at T + 60 ms. The reviewed revision gave 0.030 m/s for the same producer."""
    b = bound()
    b.T = b.wall
    b.context(valid_from=INVALID[why].get("valid_from", b.old), **{k: v for k, v in INVALID[why].items() if k != "valid_from"})
    assert still(b)
    to(b, 30)
    b.context(instance_id=back, valid_from=b.old)
    to(b, 50)
    deliver(b, 10 * MS)
    to(b, 60)
    assert still(b)
    assert resumes(b)


@pytest.mark.parametrize("published, counts", [(-1 * MS, False), (0, False), (10 * MS, False), (30 * MS - 1, False), (30 * MS, False),
                                               (30 * MS + 1, True), (31 * MS, True), (49 * MS, True)])
def test_the_boundary_is_the_instant_of_the_return(published, counts):
    """Published before, during, exactly at and after the restoration at T + 30 ms."""
    b = bound()
    b.T = b.wall
    b.context(instance_id="", valid_from=b.old)
    to(b, 30)
    b.context(valid_from=b.old)
    to(b, 50)
    deliver(b, published)
    to(b, 60)
    assert moves(b) if counts else still(b)


def test_a_later_boundary_of_the_producer_still_counts():
    b = bound()
    b.T = b.wall
    b.context(output_bound=False)
    to(b, 30)
    b.context(valid_from=b.T + 45 * MS)
    to(b, 50)
    deliver(b, 40 * MS)
    assert still(b)
    deliver(b, 45 * MS)
    to(b, 60)
    assert moves(b)


@pytest.mark.parametrize("cycles", [(), (5,), (5, 35, 45)], ids=["between two cycles", "ended seen", "both seen"])
def test_whether_a_cycle_ran_in_between_makes_no_difference(cycles):
    b = bound()
    b.T = b.wall
    b.context(instance_id="", valid_from=b.old)
    for ms in (5, 30, 35, 45):
        to(b, ms)
        if ms == 30:
            b.context(valid_from=b.old)
        elif ms in cycles:
            assert still(b)
    to(b, 50)
    deliver(b, 10 * MS)
    to(b, 60)
    assert still(b) and resumes(b)


def test_every_return_is_a_new_boundary():
    """Ended and restored three times; a Twist from each gap and from each short binding arrives at the end."""
    b = bound()
    b.T = b.wall
    for k in range(3):
        to(b, 20 * k)
        b.context(instance_id="" if k % 2 else "nav", output_bound=bool(k % 2), valid_from=b.old)
        to(b, 20 * k + 10)
        b.context(valid_from=b.old)
    to(b, 55)
    for ms in (5, 15, 25, 35, 45, 50):
        deliver(b, ms * MS)
        assert still(b), ms
    deliver(b, 51 * MS)
    to(b, 60)
    assert moves(b)


def test_several_queued_twists_and_only_the_last_from_after_the_return():
    b = bound()
    b.T = b.wall
    b.context(instance_id="")
    to(b, 30)
    b.context(valid_from=b.old)
    to(b, 70)
    for ms in (2, 12, 22, 29):
        deliver(b, ms * MS, v=0.2)
    assert still(b)
    deliver(b, 60 * MS)
    b.pass_time(0.010)
    assert moves(b)


# ---------------------------------------------------------------------------------- a binding that ends by itself
def test_a_context_that_grew_too_old_and_is_renewed():
    """No invalid message at all: the binding ended by age (3.0 s), unseen by any cycle, and the producer speaks again."""
    b = bound()
    for _ in range(31):                                      # the lease goes on, the producer of the context is silent
        b.pass_time(0.1)
        b.lease()
    b.T = b.wall
    to(b, 30)
    b.context(valid_from=b.old)
    to(b, 50)
    deliver(b, 10 * MS)
    to(b, 60)
    assert still(b) and resumes(b)


def expiring():
    """A Twist accepted at T, 7.5 ms before the only context reaches its limit of 3.0 s. The lease goes on."""
    b = Pair()
    b.standby()
    b.lease()
    b.context()
    b.old = b.wall
    for k in range(1, 91):
        b.pass_time(0.03325)
        if k % 3 == 0:
            b.lease()
        b.send(0.1)
        o = b.out()
    assert not zero(o)
    b.T = b.wall
    return b


FIRST = {"nobody": lambda b: None, "a lease": lambda b: b.lease(), "a new Twist": lambda b: b.send(0.1), "a repeated context": lambda b: b.context(stamp=b.stamp),
         "a cycle": lambda b: still(b)}


@pytest.mark.parametrize("first", FIRST)
def test_a_held_twist_does_not_outlive_the_binding_whoever_sees_its_end(first):
    """INC4B3-F01. Whatever the arbiter handles between the end and the return, the held Twist is gone with the return, and the arbiter
    says so at once, so that the node sends the zero without waiting for its next cycle."""
    b = expiring()
    to(b, 9)
    FIRST[first](b)
    to(b, 12.5)
    ended = b.context(valid_from=b.old)
    assert ended == (first != "a cycle")                     # that one has dropped the Twist and sent the zero itself
    assert still(b)
    to(b, 33)
    assert still(b) and resumes(b)


@pytest.mark.parametrize("ms, stays", [(7.4, True), (7.6, False)])
def test_the_held_twist_ends_with_the_age_limit_and_not_with_a_renewal(ms, stays):
    b = expiring()
    to(b, ms)
    assert b.context(valid_from=b.old) != stays
    to(b, 33)
    assert moves(b) if stays else still(b)


def test_a_twist_taken_after_the_return_is_not_retired_by_renewals():
    b = expiring()
    to(b, 12.5)
    b.context(valid_from=b.old)
    to(b, 20)
    b.lease()
    b.send(0.1)
    for ms in (30, 60, 90):
        to(b, ms)
        assert not b.context(valid_from=b.old) and moves(b)


def test_a_dispute_that_ends_by_time_is_a_return_too():
    """Two producers spoke; the dispute ends 3.0 s after the last word of the replaced one, without any message."""
    b = bound()
    b.context(instance_id="B")
    b.pass_time(0.001)
    b.context(instance_id="nav", valid_from=1)               # the replaced one still speaks
    for k in range(29):
        b.pass_time(0.1)
        b.lease()
        b.context(instance_id="B", valid_from=b.old)
        b.send(0.1)
        assert still(b), k
    b.T = b.wall
    to(b, 95)
    assert still(b)
    to(b, 105)                                               # over at T + 100 ms; first seen now, by the cycle
    b.lease()
    assert still(b)
    to(b, 110)
    deliver(b, 90 * MS)
    to(b, 115)
    assert still(b) and resumes(b)


def test_a_hold_and_its_release_with_a_context_that_follows_late():
    """A new interval: the context of the old one binds nothing, and the new one counts from its arrival."""
    b = bound()
    b.T = b.wall
    b.interruption += 1
    b.lease()
    assert still(b)
    to(b, 30)
    b.context(valid_from=b.T + 1)
    to(b, 50)
    deliver(b, 10 * MS)
    to(b, 60)
    assert still(b) and resumes(b)


@pytest.mark.parametrize("step", [-0.5, -0.01, 0.01, 0.5])
def test_a_clock_step_during_the_gap_lets_nothing_through(step):
    b = bound()
    b.T = b.wall
    b.context(instance_id="")
    to(b, 10)
    published = b.wall
    b.pass_time(0.010)
    b.wall += round(step * 1e9)
    b.lease()
    b.context(valid_from=b.old, stamp=b.wall)
    for _ in range(4):
        b.pass_time(0.010)
        b.a.on_navigation(0.1, 0.0, published, b.t, b.wall)
        assert still(b)
    for _ in range(20):                                      # set back: refused until the clock has caught up
        b.pass_time(0.1)
        b.lease()
        b.context(valid_from=b.old)
        b.pass_time(0.001)
        b.send(0.1)
        o = b.out()
    assert not zero(o)


# --------------------------------------------------------------------------------------- what must not change
def test_renewals_of_a_binding_in_force_move_no_boundary():
    """A Twist published before a renewal of the same context and delivered after it is used, as before."""
    b = bound()
    for _ in range(30):
        b.T = b.wall
        to(b, 10)
        b.lease()
        b.context(valid_from=b.old)
        to(b, 20)
        deliver(b, 5 * MS)
        to(b, 33)
        assert moves(b)


def test_a_reordered_or_repeated_context_ends_and_renews_nothing():
    b = bound()
    stamp = b.stamp
    b.T = b.wall
    to(b, 10)
    b.context(instance_id="nav", output_bound=False, stamp=stamp)
    to(b, 20)
    deliver(b, 5 * MS)
    assert moves(b)


def test_manual_motion_does_not_depend_on_any_of_it():
    b = Pair(source=MAN)
    b.moving()
    for k in range(10):
        b.pass_time(DT)
        b.lease()
        b.context(instance_id="" if k % 2 else "nav", valid_from=1)
        b.send(0.1)
        assert moves(b)
