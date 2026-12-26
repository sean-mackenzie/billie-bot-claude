"""E1: motion arbiter (SW §23.3; SVO-SAF-003, -004, -005, -016 parts, SVO-MOB-004; #89, OD-INC4-01).

One controlled monotonic clock and one system clock that a test can set. Leases come from a scripted supervisor.
"""

import math
import random

import pytest

from billiebot_base.authorization import (ENV_MANUAL, ENV_NEAR_DOG, ENV_NORMAL, ENV_ZERO, AuthorizationGate, Command,
                                          Envelope, Lease)
from billiebot_interfaces.msg import ManualCommand, NavigationCommandContext
from billiebot_safety.arbiter_core import Arbiter, ArbiterConfiguration
from world import ENVELOPES, HOST, MAN, NAV

B, DT = 0.31, 1 / 30
NONE = Envelope(0, 0.0, 0.0, 0.0, 0.0, 0.0)
ZERO = Envelope(ENV_ZERO, 0.0, 0.0, 0.0, 0.0, 0.0)


class Bench:
    def __init__(self, envelopes=ENVELOPES, source=NAV):
        self.a = Arbiter(ArbiterConfiguration(0.25, 0.30, 3.0, envelopes, B, HOST))
        self.t, self.wall = 50.0, 1_800_000_000_000_000_000
        self.epoch, self.seq, self.interruption, self.source = 7, 0, 1, source
        self.envelope = ENVELOPES[ENV_NORMAL if source == NAV else ENV_MANUAL]
        self.stamp = 0

    def pass_time(self, s):
        self.t += s
        self.wall += round(s * 1e9)

    def lease(self, **kw):
        self.seq += 1
        f = dict(epoch=self.epoch, sequence=self.seq, source=self.source, validity=0.30, envelope=self.envelope, session_id="s",
                 mission_id="m" if self.source == NAV else "", interruption=self.interruption)
        f.update(kw)
        return self.a.on_lease(Lease(**f), self.t, self.wall)

    def standby(self):
        return self.lease(source=0, validity=0.0, envelope=NONE, session_id="", mission_id="")

    def context(self, valid_from=None, **kw):
        self.stamp += 1
        f = dict(host=HOST, instance_id="nav", mission_id="m", lease_epoch=self.epoch, interruption=self.interruption, output_bound=True)
        f.update(kw)
        m = NavigationCommandContext(**f)
        m.header.stamp.sec = self.stamp
        m.output_valid_from.sec, m.output_valid_from.nanosec = divmod(self.wall if valid_from is None else valid_from, 10**9)
        self.a.on_context(m, self.t)

    def send(self, v=0.1, w=0.0, delay=0.0, **kw):
        """One command published `delay` seconds ago."""
        at = self.wall - round(delay * 1e9)
        if self.source == NAV:
            self.a.on_navigation(v, w, at, self.t, self.wall)
        else:
            self.stamp += 1
            f = dict(session_id="s", lease_epoch=self.epoch, interruption=self.interruption, linear_velocity=v, angular_velocity=w)
            f.update(kw)
            m = ManualCommand(**f)
            m.header.stamp.sec = self.stamp
            self.a.on_manual(m, at, self.t, self.wall)

    def out(self):
        return self.a.cycle(self.t, self.wall)

    def moving(self, v=0.1, w=0.0, cycles=15):
        self.standby()
        self.lease()
        if self.source == NAV:
            self.context()
        for k in range(cycles):
            self.pass_time(DT)
            if k % 3 == 0:
                self.lease()
            self.send(v, w)
            o = self.out()
        assert (o.v, o.w) == pytest.approx((v, w)) and o.lease.sequence == self.seq
        return o


def zero(o):
    return (o.v, o.w) == (0.0, 0.0)


@pytest.mark.parametrize("source", [NAV, MAN])
def test_control(source):
    o = Bench(source=source).moving()
    assert o.input is not None and o.input_age == pytest.approx(0.0, abs=1e-6) and not o.scaled


def test_nothing_without_a_lease():
    b = Bench()
    b.context()
    b.send()
    o = b.out()
    assert zero(o) and o.lease is None and o.envelope.envelope_id == 0 and math.isnan(o.input_age)


def test_no_grant_is_picked_up_after_a_restart():
    b = Bench()
    for _ in range(20):
        b.lease()
        b.context()
        b.pass_time(DT)
        b.send()
        assert zero(b.out())
    b.moving()


# ----------------------------------------------------------------------------- source selection
def test_the_unselected_source_never_reaches_the_output():
    b = Bench(source=NAV)
    b.moving(0.1)
    b.source = MAN
    b.send(-0.15)
    b.source = NAV
    assert b.out().v == pytest.approx(0.1) and b.a.refused["manual not selected"] == 1
    b = Bench(source=MAN)
    b.moving(0.1)
    b.a.on_navigation(-0.2, 0.0, b.wall, b.t, b.wall)
    assert b.out().v == pytest.approx(0.1) and b.a.refused["navigation not selected"] == 1


@pytest.mark.parametrize("change", [dict(session_id="old"), dict(lease_epoch=6), dict(interruption=0), dict(interruption=2)])
def test_a_manual_command_of_another_context_is_refused(change):
    b = Bench(source=MAN)
    b.moving(0.1)
    b.pass_time(DT)
    b.send(0.15, **change)
    assert b.out().v == pytest.approx(0.1)
    b.pass_time(0.25)
    b.lease()
    b.send(0.15, **change)
    assert zero(b.out())


@pytest.mark.parametrize("change", [dict(host="pi"), dict(host=""), dict(mission_id="x"), dict(lease_epoch=6), dict(interruption=0), dict(output_bound=False),
                                    dict(valid_from=0)])
def test_a_navigation_command_without_a_matching_context_is_refused(change):
    b = Bench()
    b.moving()
    b.pass_time(DT)
    b.lease()
    b.context(**change)
    b.send()
    assert zero(b.out()) and b.a.refused


def test_an_absent_or_old_context_is_refused():
    b = Bench()
    b.standby()
    b.lease()
    b.pass_time(DT)
    b.send()
    assert zero(b.out()) and b.a.refused == {"no current navigation context": 1}
    b.moving()
    for _ in range(31):
        b.pass_time(0.1)
        b.lease()
        b.send()
        o = b.out()
    assert zero(o) and o.lease is not None


@pytest.mark.parametrize("v, w", [(math.nan, 0.0), (0.0, math.inf)])
@pytest.mark.parametrize("source", [NAV, MAN])
def test_non_finite_input_is_refused(source, v, w):
    b = Bench(source=source)
    b.moving()
    b.pass_time(0.26)
    b.lease()
    b.send(v, w)
    assert zero(b.out())


# --------------------------------------------------------------------------------------- time
@pytest.mark.parametrize("age, passes", [(0.249, True), (0.25, False), (0.251, False)])
def test_input_freshness_boundary(age, passes):
    b = Bench()
    b.moving()
    b.pass_time(age / 2)
    b.lease()
    b.pass_time(age / 2)
    assert zero(b.out()) != passes


@pytest.mark.parametrize("age, passes", [(0.299, True), (0.30, False), (0.301, False)])
def test_lease_validity_boundary(age, passes):
    b = Bench()
    b.moving()
    b.lease()
    b.pass_time(age - 0.05)
    b.send()
    b.pass_time(0.05)
    assert (b.out().lease is not None) == passes


def test_time_in_the_queue_counts_as_age():
    b = Bench()
    b.moving()
    for _ in range(2):
        b.pass_time(0.15)
        b.lease()
    b.send(delay=0.26)
    assert zero(b.out())
    b.send(delay=0.10)
    b.pass_time(0.01)
    assert not zero(b.out())
    b.pass_time(0.15)
    assert zero(b.out())


@pytest.mark.parametrize("source", [NAV, MAN])
def test_a_command_from_before_or_during_a_hold_never_passes_after_it(source):
    """The delayed sample is offered at every later instant, with the context already renewed for the new interval."""
    for published in ("before", "during"):
        b = Bench(source=source)
        b.moving()
        old = b.wall
        b.pass_time(0.02)
        b.interruption += 1
        assert b.lease(envelope=ZERO) and zero(b.out())
        b.pass_time(0.02)
        if published == "during":
            old = b.wall
        b.pass_time(0.02)
        b.interruption += 1
        b.lease()
        if source == NAV:
            b.context()
        for _ in range(4):
            b.pass_time(0.01)
            b.send(delay=(b.wall - old) * 1e-9)
            assert zero(b.out()) and b.out().input is None
        b.send()
        b.pass_time(0.01)
        assert not zero(b.out())


def test_a_hold_that_was_never_received_has_the_same_effect():
    b = Bench()
    b.moving()
    old = b.wall
    b.seq += 1
    b.interruption += 2
    b.pass_time(0.1)
    assert b.lease()
    b.context(valid_from=b.wall)
    b.send(delay=(b.wall - old) * 1e-9)
    assert zero(b.out())
    b.pass_time(0.01)
    b.send()
    b.pass_time(0.01)
    assert not zero(b.out())


def test_the_producer_boundary_counts_as_well():
    """Published after the new lease arrived, but computed by a pipeline that still worked on older intent."""
    b = Bench()
    b.moving()
    b.interruption += 1
    b.standby()
    b.lease()
    b.pass_time(0.05)
    b.context(valid_from=b.wall + 10**8)
    b.send()
    assert zero(b.out())
    b.pass_time(0.1)
    b.send()
    assert not zero(b.out())


@pytest.mark.parametrize("step", [-3600, -0.05, 0.05, 3600])
def test_a_clock_step_cannot_make_an_old_command_new(step):
    b = Bench()
    b.moving()
    old = b.wall
    b.pass_time(0.02)
    b.wall += round(step * 1e9)
    b.interruption += 1
    b.standby()
    b.lease()
    b.context(valid_from=1)
    for _ in range(10):
        b.pass_time(0.02)
        b.a.on_navigation(0.1, 0.0, old, b.t, b.wall)
        b.a.on_navigation(0.1, 0.0, b.wall + 10**9, b.t, b.wall)
        b.lease()
        assert zero(b.out())


def test_duplicates_refresh_nothing():
    b = Bench()
    b.moving()
    at = b.wall
    for _ in range(9):
        b.pass_time(DT)
        b.lease()
        b.a.on_navigation(0.1, 0.0, at, b.t, b.wall)
        o = b.out()
    assert zero(o)


# ------------------------------------------------------------------------------------ authority
@pytest.mark.parametrize("how", ["revoke", "new epoch", "malformed", "conflict", "source"])
def test_loss_of_authority_is_zero_in_the_same_cycle(how):
    b = Bench()
    b.moving(0.2)
    if how == "revoke":
        assert b.standby()
    elif how == "new epoch":
        b.epoch, b.seq = 8, 0
        b.lease()
    elif how == "malformed":
        b.lease(validity=math.nan)
    elif how == "conflict":
        b.a.gate.set_publishers(1, 2)
    else:
        b.lease(source=MAN, mission_id="", envelope=ENVELOPES[ENV_MANUAL])
    assert zero(b.out())
    b.pass_time(DT)
    b.send()
    assert zero(b.out())


def test_equal_and_older_leases_extend_nothing():
    b = Bench()
    b.moving()
    b.lease()
    newest = b.seq
    for k in range(1, 10):
        for old in (newest, newest - 1):
            b.seq = old - 1
            b.lease()
        b.pass_time(DT)
        b.send()
        assert (b.out().lease is not None) == (k < 9), k                         # 0.30 s after the newest one's receipt


def test_renewals_do_not_interrupt():
    b = Bench()
    b.moving()
    for _ in range(50):
        b.pass_time(DT)
        assert not b.lease()
        b.send()
        assert b.out().v == pytest.approx(0.1)


# -------------------------------------------------------------------------------------- limits
def test_tightened_limits_hold_at_once_and_relaxed_ones_are_ramped():
    b = Bench()
    b.moving(0.2)
    b.envelope = ENVELOPES[ENV_NEAR_DOG]
    b.pass_time(DT)
    b.lease()
    b.send(0.2)
    assert b.out().v == pytest.approx(0.10)
    b.envelope = ENVELOPES[ENV_NORMAL]
    b.pass_time(DT)
    b.lease()
    b.send(0.2)
    assert b.out().v == pytest.approx(0.10 + 0.5 * DT)


def test_acceleration_and_immediate_zero():
    b = Bench()
    b.standby()
    b.lease()
    b.context()
    b.out()
    speeds = []
    for _ in range(20):
        b.pass_time(DT)
        b.lease()
        b.send(0.2, 0.3)
        o = b.out()
        speeds.append((o.v, o.w))
    for (v0, w0), (v1, w1) in zip([(0.0, 0.0)] + speeds, speeds):
        assert v1 - v0 <= 0.5 * DT + 1e-9 and w1 - w0 <= 1.5 * DT + 1e-9
    assert speeds[-1] == pytest.approx((0.2, 0.3)) and all(w == pytest.approx(1.5 * v) for v, w in speeds)
    b.pass_time(DT)
    b.send(0.0, 0.0)
    assert zero(b.out())


@pytest.mark.parametrize("v, w", [(0.2, 0.8), (-0.2, 0.8), (0.2, -0.79), (0.15, 0.7), (0.5, 2.0), (3.0, 1.0)])
def test_over_limit_commands_keep_their_curvature(v, w):
    """SVO-MOB-004, AN-03: one factor for both values; the faster wheel, or the body speed, is exactly at its limit."""
    b = Bench()
    b.standby()
    b.lease()
    for k in range(40):
        b.context()
        b.pass_time(DT)
        b.lease()
        b.send(v, w)
        o = b.out()
    assert o.w / o.v == pytest.approx(w / v, rel=0.01) and o.scaled
    use = (abs(o.v) / 0.20, abs(o.w) / 0.80, (abs(o.v) + B / 2 * abs(o.w)) / 0.25)
    assert max(use) == pytest.approx(1.0, abs=1e-9)
    if abs(v) + B / 2 * abs(w) > 0.25 and abs(v) <= 0.20 and abs(w) <= 0.80:
        assert use[2] == pytest.approx(1.0, abs=1e-9)


def test_randomized_inputs_never_exceed_any_limit():
    """SVO-SAF-016: independent check of body, wheel and acceleration limits, qualified limits below the configured ones."""
    rng = random.Random(16)
    own = {i: Envelope(i, e.linear * 0.8, e.angular * 0.7, 0.2, 0.4, 1.0) for i, e in ENVELOPES.items()}
    for source in (NAV, MAN):
        b = Bench(own, source)
        b.standby()
        b.lease()
        last = (0.0, 0.0)
        for k in range(6000):
            b.pass_time(DT)
            if k % 3 == 0:
                e = rng.choice([ENVELOPES[ENV_NORMAL if source == NAV else ENV_MANUAL], ENVELOPES[ENV_NEAR_DOG], ZERO])
                b.interruption += (e is ZERO) != (b.envelope is ZERO)
                b.envelope = e
                b.lease()
                if source == NAV:
                    b.context(valid_from=1)
            b.send(rng.uniform(-3, 3) * rng.choice((0, 0.1, 1)), rng.uniform(-9, 9) * rng.choice((0, 0.1, 1)))
            o = b.out()
            cap = own.get(b.envelope.envelope_id, ZERO)
            assert abs(o.v) <= cap.linear + 1e-9 and abs(o.w) <= cap.angular + 1e-9 and abs(o.v) + B / 2 * abs(o.w) <= cap.wheel + 1e-9
            if b.envelope is ZERO:
                assert zero(o)
            for new, old, a in ((o.v, last[0], 0.4), (o.w, last[1], 1.0)):
                if abs(new) > abs(old) and new * old >= 0:
                    assert abs(new) - abs(old) <= a * DT + 1e-9
            last = (o.v, o.w)


def test_the_output_names_the_newest_lease_and_its_limits():
    b = Bench({**ENVELOPES, ENV_NORMAL: Envelope(ENV_NORMAL, 0.12, 0.8, 0.25, 0.5, 1.5)})
    b.standby()
    b.lease()
    b.context()
    for _ in range(12):
        b.pass_time(DT)
        b.lease()
        b.send(0.2, 0.4)
        o = b.out()
    assert o.envelope.linear == 0.12 and (o.v, o.w) == pytest.approx((0.12, 0.24)) and o.scaled and o.lease.sequence == b.seq


# ------------------------------------------------------------------------ arbiter and driver together
class Pair(Bench):
    """The arbiter and the driver's own gate behind it, on one clock. Every output is judged by the driver as it would arrive."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.driver = AuthorizationGate(0.25, 0.30)
        self.outputs = 0

    def lease(self, **kw):
        super().lease(**kw)
        f = dict(epoch=self.epoch, sequence=self.seq, source=self.source, validity=0.30, envelope=self.envelope, session_id="s",
                 mission_id="m" if self.source == NAV else "", interruption=self.interruption)
        self.driver.on_lease(Lease(**{**f, **kw}), self.t)

    def out(self):
        o = super().out()
        self.outputs += 1
        self.driver.on_command(Command(o.v, o.w, o.lease.source if o.lease else 0, o.lease is not None, o.lease.epoch if o.lease else 0,
                                       o.lease.sequence if o.lease else 0, o.envelope, o.input is not None, o.input_age, self.outputs), self.t)
        return o


@pytest.mark.parametrize("source", [NAV, MAN])
def test_the_driver_accepts_every_output_of_the_arbiter(source):
    """Motion, zero under a lease, a hold and no lease at all are well formed for the receiver; only motion moves it."""
    b = Pair(source=source)
    b.moving()
    d = b.driver.evaluate(b.t)
    assert d.permitted and d.v == pytest.approx(0.1)
    b.pass_time(DT)
    b.send(0.0, 0.0)
    assert zero(b.out()) and b.driver.evaluate(b.t).v == 0.0
    b.interruption += 1
    b.lease(envelope=ZERO)
    b.pass_time(DT)
    assert zero(b.out()) and b.driver.evaluate(b.t).v == 0.0
    b.standby()
    b.pass_time(DT)
    assert b.out().lease is None and not b.driver.evaluate(b.t).permitted
    assert b.driver.counters.malformed_commands == b.driver.counters.malformed_leases == 0


@pytest.mark.parametrize("waited", [0.0, 0.1, 5.0])
def test_the_residual_delay_of_the_newest_queued_lease(waited):
    """What receipt-timed validity does not prevent (DFR-01): the supervisor dies, its last lease waits in the queue of depth one, and is
    valid for 0.30 s from the moment it is taken, however long it waited. It is one lease, once: the same or an older one adds nothing."""
    b = Pair(source=MAN)
    b.moving()
    b.pass_time(waited)
    b.lease()                                                                # taken now, published `waited` ago
    taken, ended = b.t, None
    for _ in range(20):
        b.pass_time(DT)
        b.send()
        b.seq -= 1
        b.lease()                                                            # the same sequence again
        b.out()
        if ended is None and not b.driver.evaluate(b.t).permitted:
            ended = b.t - taken
    assert ended == pytest.approx(0.30, abs=DT + 1e-6)
