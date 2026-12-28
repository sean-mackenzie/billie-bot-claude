"""Independent offline regressions for BillieBot PR #121, reviewed at 7170c1e.

In an isolated checkout built and sourced for E1, place this file beside
billiebot_ws/src/billiebot_safety/test/bench.py, then from the repository root run

python3 -m pytest -p no:anyio -q billiebot_ws/src/billiebot_safety/test/test_inc4b3_review.py

These tests use the project's controlled clocks, actual core logic and test doubles.
No hardware, live graph, firmware changes or commissioning data are needed.
"""

import pytest

from bench import Pair
from billiebot_safety import supervisor_core as core
from test_stop_confirmation import status, stopped
from world import World


@pytest.mark.parametrize(
    "age, producer, evaluate_gap, expect_old",
    [
        pytest.param(2.995, "nav", False, True, id="uninterrupted-renewal"),
        pytest.param(3.005, "nav", False, False, id="expired-between-output-cycles"),
        pytest.param(3.005, "nav", True, False, id="expiry-observed-by-output-cycle"),
        pytest.param(3.005, "B", False, False, id="changed-producer"),
    ],
)
def test_cached_twist_across_context_expiry(age, producer, evaluate_gap, expect_old):
    """A recent Twist can outlive the context under which it was accepted."""
    b = Pair()
    b.standby()
    b.lease()
    b.context()
    original_boundary = b.wall
    period = 0.03325
    for k in range(1, 91):
        b.pass_time(period)
        if k % 3 == 0:
            b.lease()
        if k < 90:
            b.out()

    # At 2.9925 s, the navigation context and lease are still valid.
    b.send(0.10)
    assert b.out().v > 0
    assert b.driver.evaluate(b.t).permitted

    # The new context vouches for the old boundary. No new Twist arrives.
    b.pass_time(age - 90 * period)
    if evaluate_gap:
        assert b.out().v == 0.0
    b.context(instance_id=producer, valid_from=original_boundary)
    b.pass_time(91 * period - age)
    result = b.out()
    decision = b.driver.evaluate(b.t)
    observed = (result.v, result.w, decision.permitted, decision.v, decision.w)
    if expect_old:
        assert result.v > 0 and decision.permitted and decision.v > 0, observed
    else:
        assert (result.v, result.w) == (0.0, 0.0), observed
        assert not decision.permitted or (decision.v, decision.w) == (0.0, 0.0), observed

    # A new eligible command must still work.
    b.pass_time(period)
    b.lease()
    b.send(0.10)
    assert b.out().v > 0
    renewed = b.driver.evaluate(b.t)
    assert renewed.permitted and renewed.v > 0


@pytest.mark.parametrize(
    "age, can_join",
    [
        pytest.param(0.038, True, id="consistent-reported-missed-poll"),
        pytest.param(0.120, False, id="age-exceeds-stamp-elapsed-time"),
        pytest.param(0.600, False, id="age-exceeds-freshness-and-elapsed-time"),
    ],
)
def test_missed_poll_requires_consistent_age(tmp_path, age, can_join):
    """The middle status refers to a 38 ms old sample, with no new measurement."""
    w = World(tmp_path)
    t = stopped(w)
    assert status(w, t + 0.050, t + 0.055) == core.CESS_PENDING
    # Same instance, consecutive sequence, same stamp, both values NaN,
    # unchanged reset and rejection counters. Only the stated age varies.
    assert status(w, t + 0.050, t + 0.088, valid=False, age=age) != core.CESS_CONFIRMED
    third = status(w, t + 0.116, t + 0.121)
    if can_join:
        assert third == core.CESS_CONFIRMED
    else:
        assert third != core.CESS_CONFIRMED, (age, third, w.s.stop.delay)
        assert w.s.wheels_stand(w.t) is not True
    assert status(w, t + 0.149, t + 0.154) == core.CESS_CONFIRMED
