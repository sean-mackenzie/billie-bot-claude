"""E1: the end of supervision is enforced before anything replaces or refreshes the session (INC4-F04; SW §23.4 C1, §25.4; #88).

The supervisor evaluates its conditions every 0.1 s. Between two evaluations a session can be over the limit already;
each test puts a service call or a heartbeat into that interval. `Chain` is the supervisor with the real arbiter and the
driver's own gate behind it.
"""

import pytest

from billiebot_base.authorization import AuthorizationGate, Command, Lease
from billiebot_interfaces.msg import ManualCommand, OperatorHeartbeat
from billiebot_safety import supervisor_core as core
from billiebot_safety.arbiter_core import Arbiter, ArbiterConfiguration
from world import ENVELOPES, GW, HOST, MAN, NAV, World

LIMIT = 2.0


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def beat(w, sid, n=None):
    w.n += 1
    w.s.on_heartbeat(OperatorHeartbeat(session_id=sid, heartbeat_sequence=w.n if n is None else n), w.t)


def last_beat(w, source=MAN):
    """Authorized; the operator's last heartbeat is now."""
    w.moving(source)
    w.silent.add("heartbeat")
    w.t = round(w.t + 0.001, 6)
    beat(w, w.sid)
    return w.t


def to(w, t):
    """Time without an evaluation: everything else has just been published, the next cycle has not begun."""
    w.run(max(0.0, t - 0.09 - w.t))
    w._renew = t + 0.0901
    w.run(round(t - w.t, 6), dt=0.001)
    assert w.t == pytest.approx(t, abs=2e-3)
    w.t = t


def opened(w):
    ok, sid, why = w.s.open_session(GW, "click", w.t)
    assert ok, why
    return sid


def lost(w):
    return core.FLT_SUP_LOSS in w.s.state.latches and not w.s.authorized and w.s.mode == core.FAULT_LATCHED


# ------------------------------------------------------------------------------- as reviewed, with the real gates
class Chain:
    def __init__(self, w):
        self.w = w
        self.arbiter = Arbiter(ArbiterConfiguration(0.25, 0.30, 3.0, ENVELOPES, 0.31, HOST))
        self.driver = AuthorizationGate(0.25, 0.30)
        self.n = 0
        self.lease()

    @property
    def wall(self):
        return round((self.w.wall0 + self.w.t) * 1e9)

    def lease(self):
        lease = self.w.s.lease()
        self.arbiter.on_lease(lease, self.w.t, self.wall)
        self.driver.on_lease(lease, self.w.t)
        return lease

    def cycle(self, sid):
        """The operator holds the control: a fresh input of session `sid`. Returns whether a wheel would turn."""
        s = self.w.s
        m = ManualCommand(session_id=sid, lease_epoch=s.epoch, interruption=s.interruption, linear_velocity=0.1)
        m.header.stamp.sec, m.header.stamp.nanosec = divmod(self.wall, 10**9)
        self.arbiter.on_manual(m, self.wall, self.w.t, self.wall)
        o, self.n = self.arbiter.cycle(self.w.t, self.wall), self.n + 1
        held = o.lease or Lease(0, 0, 0, 0.0, o.envelope)
        self.driver.on_command(Command(o.v, o.w, held.source, o.lease is not None, held.epoch, held.sequence, o.envelope, o.input is not None,
                                       o.input_age, self.n), self.w.t)
        d = self.driver.evaluate(self.w.t)
        return o.v != 0.0 or (d.permitted and d.v != 0.0)

    def seconds(self, sid, t):
        """Whether anything would have moved during the next t seconds."""
        moved = False
        for _ in range(round(t / 0.02)):
            self.w.run(0.02)
            self.lease()
            moved = self.cycle(sid) or moved
        return moved


def test_a_new_session_never_inherits_the_grant_of_an_expired_one(w):
    """INC4-F04, as reviewed: B opens 2.03 s after the last heartbeat of A, before the next evaluation."""
    w.ready()
    c = Chain(w)
    for _ in range(4):
        c.lease()
    assert w.request(MAN)[0]
    assert c.seconds(w.sid, 0.5)                                                    # positive control: A moves the robot
    w.silent.add("heartbeat")
    beat(w, w.sid)
    to(w, w.t + 2.03)
    before = w.s.interruption
    b = opened(w)
    beat(w, b)
    assert lost(w) and w.s.interruption == before + 1 and w.s.lease().source == 0
    assert not w.s.stop.revoked is None and not w.s.state.authority
    w.silent.discard("heartbeat")
    assert not c.seconds(b, 1.5)

    ok, why = w.request(MAN, sid=b)                                                 # recovery, step by step
    assert not ok and lost(w)
    assert w.s.clear(GW, b, [core.FLT_SUP_LOSS], w.t)[0] == [core.FLT_SUP_LOSS] and w.s.mode == core.MONITORING
    assert not c.seconds(b, 0.5) and w.s.mode == core.MONITORING                     # clearing authorizes nothing
    assert not w.request(MAN)[0]                                                     # nor does the old identifier
    assert w.request(MAN, sid=b)[0] and c.seconds(b, 0.5)


@pytest.mark.parametrize("source", [MAN, NAV])
@pytest.mark.parametrize("after", [2.001, 2.03, 2.09])
def test_opening_after_the_limit_latches_first(w, source, after):
    t0 = last_beat(w, source)
    to(w, t0 + after)
    assert w.s.authorized                                                           # the cycle has not run yet
    b = opened(w)
    assert lost(w) and w.s.session.sid == b


@pytest.mark.parametrize("after", [0.5, 1.9, 2.0])
def test_up_to_and_at_the_limit_the_session_is_active_and_not_replaced(w, after):
    """An age of exactly 2.0 s is still valid (SW §23.4 "max age")."""
    t0 = last_beat(w)
    to(w, t0 + after)
    ok, _, why = w.s.open_session(GW, "click", w.t)
    assert not ok and why == ["another session is active"] and w.s.authorized
    beat(w, w.sid)
    w.s.step(w.t)
    assert w.s.authorized


# ---------------------------------------------------------------------------------------- late heartbeats
@pytest.mark.parametrize("source", [MAN, NAV])
def test_a_late_heartbeat_does_not_save_the_authorization(w, source):
    t0 = last_beat(w, source)
    to(w, t0 + 2.03)
    beat(w, w.sid)
    assert lost(w)
    w.silent.discard("heartbeat")
    w.run(3.0)
    assert lost(w)


def test_two_late_heartbeats_before_the_evaluation_do_not_either(w):
    """The second one refreshes the watchdog: a check in the cycle alone would find a healthy session."""
    t0 = last_beat(w)
    to(w, t0 + 2.03)
    beat(w, w.sid)
    w.t += 0.01
    beat(w, w.sid)
    w.s.step(w.t)
    assert lost(w)


def test_heartbeats_of_another_or_an_old_session_refresh_nothing(w):
    t0 = last_beat(w)
    for k in range(1, 20):
        to(w, t0 + 0.1 * k)
        beat(w, "someone-else")
        beat(w, "")
        beat(w, w.sid, n=1)
    to(w, t0 + 2.03)
    a, b = w.sid, opened(w)
    assert lost(w)
    beat(w, a)
    assert w.s.session.sid == b and not w.s.clear(GW, a, [core.FLT_SUP_LOSS], w.t)[0] and lost(w)


# ----------------------------------------------------------------------------- other calls in the same interval
def test_a_release_after_the_limit_is_a_loss_and_not_an_orderly_end(w):
    t0 = last_beat(w)
    to(w, t0 + 2.03)
    ok, why = w.s.release_motion(MAN, w.sid, "", "released", w.t)
    assert not ok and why and lost(w)


def test_closing_after_the_limit_latches_the_loss(w):
    t0 = last_beat(w)
    to(w, t0 + 2.03)
    w.s.close_session(GW, w.sid, "closed", w.t)
    assert lost(w) and w.s.session is None and "heartbeat" in w.s.state.latches[core.FLT_SUP_LOSS].detail


def test_an_orderly_release_before_closing_latches_nothing(w):
    t0 = last_beat(w)
    to(w, t0 + 1.95)
    assert w.s.release_motion(MAN, w.sid, "", "released", w.t)[0]
    assert w.s.close_session(GW, w.sid, "closed", w.t)[0]
    w.run(1.0)
    assert not w.s.state.latches and w.s.mode == core.MONITORING
    w.sid = opened(w)
    w.silent.discard("heartbeat")
    w.run(0.6)
    assert w.request(MAN)[0]


def test_closing_a_live_session_under_authority_latches(w):
    t0 = last_beat(w)
    to(w, t0 + 1.0)
    assert w.s.close_session(GW, w.sid, "closed", w.t)[0] and lost(w)


def test_a_stop_request_after_the_limit_records_both(w):
    t0 = last_beat(w)
    to(w, t0 + 2.03)
    w.s.request_stop("x", "stop", "", w.t)
    assert {core.FLT_SUP_LOSS, core.FLT_STOP} <= set(w.s.state.latches)


@pytest.mark.parametrize("what", ["area", "request", "clear"])
def test_no_other_operator_call_continues_an_expired_session(w, what):
    t0 = last_beat(w)
    to(w, t0 + 2.03)
    if what == "area":
        assert w.s.confirm_area_clear(GW, w.sid, "click", w.t)
    elif what == "request":
        assert not w.request(MAN)[0]
    else:
        assert not w.s.clear(GW, w.sid, [core.FLT_STOP], w.t)[0]
    assert lost(w)


def test_without_authority_an_expired_session_is_replaced_without_a_fault(w):
    w.ready()
    w.silent.add("heartbeat")
    w.run(2.7)
    opened(w)
    w.run(0.3)
    assert not w.s.state.latches and w.s.mode == core.MONITORING


def test_the_latch_found_while_opening_survives_a_restart(w):
    t0 = last_beat(w)
    to(w, t0 + 2.03)
    b = opened(w)
    assert w.s.save()
    w.start()
    assert core.FLT_SUP_LOSS in w.s.state.latches and core.FLT_SUP_RESTART not in w.s.state.latches and w.s.mode == core.FAULT_LATCHED
    assert w.s.session is None and not w.s.clear(GW, b, [core.FLT_SUP_LOSS], w.t)[0]
