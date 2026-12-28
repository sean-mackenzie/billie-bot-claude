"""The arbiter between a scripted supervisor and scripted command producers (E1). One controlled monotonic clock and one system
clock that a test can set. Stamps are what the real producers write: the time of the operator's input, the time of a context."""

import pytest

from billiebot_base.authorization import ENV_MANUAL, ENV_NORMAL, ENV_ZERO, AuthorizationGate, Command, Envelope, Lease
from billiebot_interfaces.msg import ManualCommand, NavigationCommandContext
from billiebot_safety.arbiter_core import Arbiter, ArbiterConfiguration
from world import ENVELOPES, HOST, MAN, NAV

B, DT = 0.31, 1 / 30
NONE = Envelope(0, 0.0, 0.0, 0.0, 0.0, 0.0)
ZERO = Envelope(ENV_ZERO, 0.0, 0.0, 0.0, 0.0, 0.0)


def put(stamp, ns):
    stamp.sec, stamp.nanosec = divmod(ns, 10**9)


def zero(o):
    return (o.v, o.w) == (0.0, 0.0)


def origin(o):
    """The time the output's input counts from, whatever the revision under test calls it."""
    i = vars(o.input)
    return i.get("origin_ns", i.get("published_ns"))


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

    def context(self, valid_from=None, stamp=None, **kw):
        f = dict(host=HOST, instance_id="nav", mission_id="m", lease_epoch=self.epoch, interruption=self.interruption, output_bound=True)
        f.update(kw)
        m = NavigationCommandContext(**f)
        self.stamp = max(self.stamp + 1, self.wall)      # a producer's own stamps increase
        put(m.header.stamp, self.stamp if stamp is None else stamp)
        put(m.output_valid_from, self.wall if valid_from is None else valid_from)
        return self.a.on_context(m, self.t)

    def send(self, v=0.1, w=0.0, delay=0.0, held=0.0, stamp=None, **kw):
        """One command published `delay` seconds ago; a manual one is stamped `held` seconds before that, when the operator's
        input reached the gateway (or at `stamp`)."""
        at = self.wall - round(delay * 1e9)
        if self.source == NAV:
            self.a.on_navigation(v, w, at, self.t, self.wall)
        else:
            f = dict(session_id="s", lease_epoch=self.epoch, interruption=self.interruption, linear_velocity=v, angular_velocity=w)
            f.update(kw)
            m = ManualCommand(**f)
            put(m.header.stamp, at - round(held * 1e9) if stamp is None else stamp)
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
