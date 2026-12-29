"""E1: decisions are made at the present time, evidence is dated conservatively (INC4B-F02; SW §23.4 C1; V2-SAF-015; #88).

The callbacks, services and timers are those of the production node: `Node` runs SafetySupervisor's own code on a controlled
clock; only the ROS endpoints below it are replaced. The order in which a waiting heartbeat and the overdue timer run is
chosen by the test. In E2 the executor chooses, and the test there reports what it saw."""

from types import SimpleNamespace

import pytest

from billiebot_interfaces import srv
from billiebot_interfaces.msg import BaseStatus, OperatorHeartbeat
from billiebot_safety import supervisor_core as core
from billiebot_safety import supervisor_node as node
from billiebot_safety.evidence import ReceiptClock
from billiebot_safety.spaced import Spaced
from world import GW, MAN, NAV, World

BOTH = pytest.mark.parametrize("source", [MAN, NAV], ids=["manual", "navigation"])


class Node(node.SafetySupervisor):
    def __init__(self, w, monkeypatch):                      # not rclpy's: there is no graph
        self.w, self.core, self.invalid, self._last = w, w.s, "", None
        self.topics, self.services_, self.leases, self.beat = {}, {}, [], 10**6
        self.receipts, self._spaced = ReceiptClock(w.t, node.TICK), Spaced(lambda: w.t)
        monkeypatch.setattr(node, "time", SimpleNamespace(monotonic=lambda: self.w.t))
        self._listen()
        self._offer_services()
        self.leases.clear()

    def create_subscription(self, kind, topic, callback, qos):
        self.topics[topic] = callback

    def create_service(self, kind, name, call):
        self.services_[name] = kind, call

    def get_logger(self):
        return SimpleNamespace(info=lambda *a: None, warning=lambda *a: None, error=lambda *a, **k: None)

    def _map_transform(self):
        return round(self.w.t * 1e9)

    def _latency_ns(self, ns):
        return 0.0

    def _publish_lease(self, lease):
        self.leases.append(lease)

    def _publish_status(self, t):
        pass

    # -- the world around it
    def heartbeat(self, sid=None):
        self.beat += 1
        self.topics["/operator/heartbeat"](OperatorHeartbeat(session_id=self.w.sid if sid is None else sid, heartbeat_sequence=self.beat))

    def call(self, name, **fields):
        kind, call = self.services_[name]
        return call(kind.Request(**fields), kind.Response())

    def tick(self):
        self._tick()


def held_up(tmp_path, monkeypatch, source, last_tick, now):
    """Authorized. The last heartbeat is `last_tick` old at the last timer call and `now` old at present, when the process runs
    again and everything that waited is still in the queues."""
    w = World(tmp_path)
    w.moving(source)
    n = Node(w, monkeypatch)
    w.silent.add("heartbeat")
    n.heartbeat()
    t0 = w.t
    w.run(last_tick, dt=0.01)
    w._renew = w.t + 100.0                                   # from here on only the node evaluates
    w.t = round(t0 + last_tick, 6)
    n.tick()
    assert w.s.authorized
    n.leases.clear()
    n.interruption = w.s.interruption
    w.t = round(t0 + now, 6)
    return w, n


def lost(w, n):
    """Latched, revoked now and not at an earlier time, and the first lease that went out grants nothing."""
    s = w.s
    return (core.FLT_SUP_LOSS in s.state.latches and s.mode == core.FAULT_LATCHED and not s.authorized and s.stop.revoked == w.t
            and s.interruption == n.interruption + 1 and [x.source for x in n.leases[:1]] == [0])


@BOTH
@pytest.mark.parametrize("order", ["callback first", "timer first"])
def test_a_waiting_heartbeat_does_not_hide_the_loss(tmp_path, monkeypatch, source, order):
    """INC4B-F02, as reviewed: 1.85 s old at the last tick, then held up for 180 ms, and an advancing heartbeat is waiting."""
    w, n = held_up(tmp_path, monkeypatch, source, 1.85, 2.03)
    first, second = (n.heartbeat, n.tick) if order == "callback first" else (n.tick, n.heartbeat)
    first()
    assert lost(w, n)
    second()
    for _ in range(40):
        w.t = round(w.t + 0.05, 6)
        n.heartbeat()
        n.tick()
    assert not w.s.authorized and w.s.mode == core.FAULT_LATCHED and all(x.source == 0 for x in n.leases)


@BOTH
@pytest.mark.parametrize("last_tick", [1.84, 1.86, 1.96])
@pytest.mark.parametrize("age, valid", [(1.999, True), (2.0, True), (2.001, False)])
def test_the_limit_is_exact_whether_or_not_the_process_was_held_up(tmp_path, monkeypatch, source, last_tick, age, valid):
    w, n = held_up(tmp_path, monkeypatch, source, last_tick, age)
    n.heartbeat()
    assert w.s.authorized == valid and lost(w, n) != valid
    n.tick()
    assert w.s.authorized == valid


@BOTH
def test_the_limit_passes_just_after_the_timer_noticed_the_gap(tmp_path, monkeypatch, source):
    """The timer ran at 1.99 s and dates what still waits to the beginning of the gap; the heartbeat is looked at 20 ms later. (For
    navigation the pause must stay below 0.2 s, the age limit of the state estimate, or that ends the authority first.)"""
    w, n = held_up(tmp_path, monkeypatch, source, 1.83, 1.99)
    n.tick()
    assert w.s.authorized
    n.leases.clear()
    w.t = round(w.t + 0.020, 6)
    n.heartbeat()
    assert lost(w, n)


def test_any_waiting_message_finds_the_loss_and_none_undoes_it(tmp_path, monkeypatch):
    w, n = held_up(tmp_path, monkeypatch, MAN, 1.85, 2.03)
    n.topics["/base/status"](w.stamp(BaseStatus(instance_id=w.driver, status_sequence=w.statuses + 1,
                                                driver_state=core.B_ACTIVE, measured_valid=True, measurement_age=0.1, measured_cpf=[9.0, 9.0])))
    assert lost(w, n)
    for _ in range(3):
        n.heartbeat()
    n.tick()
    assert not w.s.authorized and w.s.mode == core.FAULT_LATCHED


CALLS = {"/operator/open_session": dict(caller=GW, operator_action_evidence="click"), "/safety/confirm_area_clear": dict(caller=GW, operator_action_evidence="x"),
         "/operator/close_session": dict(caller=GW, reason="x"), "/safety/release_motion": dict(reason="x"), "/safety/request_motion": dict(caller=GW),
         "/safety/clear_fault": dict(caller=GW, fault_codes=[core.FLT_STOP]), "/safety/stop": dict(caller=GW, reason="x")}


@pytest.mark.parametrize("name", CALLS)
def test_a_service_called_first_finds_the_loss(tmp_path, monkeypatch, name):
    w, n = held_up(tmp_path, monkeypatch, MAN, 1.85, 2.03)
    fields = dict(CALLS[name])
    if name not in ("/operator/open_session", "/safety/stop"):
        fields["session_id"] = w.sid
    a = n.call(name, **fields)
    assert core.FLT_SUP_LOSS in w.s.state.latches and not w.s.authorized and w.s.stop.revoked == w.t and n.leases[0].source == 0
    if name == "/operator/open_session":                     # the new session inherits nothing
        assert a.accepted
        n.heartbeat(a.session_id)
        assert not w.s.authorized and core.FLT_SUP_LOSS in w.s.state.latches


@BOTH
def test_recovery_needs_an_operator_and_a_new_request(tmp_path, monkeypatch, source):
    w, n = held_up(tmp_path, monkeypatch, source, 1.85, 2.03)
    n.heartbeat()
    assert lost(w, n) and w.s.save()
    clear = lambda sid, caller=GW: n.call("/safety/clear_fault", caller=caller, session_id=sid, fault_codes=[core.FLT_SUP_LOSS])      # noqa: E731
    a = n.call("/operator/open_session", caller=GW, operator_action_evidence="click")
    assert not clear(a.session_id).accepted                  # no heartbeat of that session yet
    n.w.start()                                              # a restart of the supervisor keeps the latch
    n.core = w.s
    assert core.FLT_SUP_LOSS in w.s.state.latches and w.s.mode == core.FAULT_LATCHED
    w.sid = ""
    w._renew = 0.0
    w.run(1.0)
    w.identity("jetson")
    w.identity("pi")
    n.receipts = ReceiptClock(w.t, node.TICK)
    w.sid = n.call("/operator/open_session", caller=GW, operator_action_evidence="click").session_id
    w.silent.discard("heartbeat")
    w.run(1.2)
    n.receipts = ReceiptClock(w.t, node.TICK)
    assert not clear(w.sid, "someone").accepted and w.s.mode == core.FAULT_LATCHED
    assert clear(w.sid).accepted and w.s.mode == core.MONITORING and not w.s.authorized
    w.run(1.0)
    assert not w.s.authorized                                # nothing resumes by itself
    assert w.request(source)[0] and w.s.authorized


def test_what_waited_is_still_dated_to_the_beginning_of_the_gap(tmp_path, monkeypatch):
    """The other half: the present is used for decisions only. A status that may have waited 0.18 s is that much older."""
    w, n = held_up(tmp_path, monkeypatch, MAN, 0.50, 0.68)
    n.heartbeat()
    assert w.s.authorized and w.s.session.heartbeat.age(w.t) == pytest.approx(0.18)
    n.tick()                                                 # the gap is noticed; the queue may not be empty yet
    w.t = round(w.t + 0.010, 6)
    n.heartbeat()
    assert w.s.session.heartbeat.age(w.t) == pytest.approx(0.19)
    w.t = round(w.t + 0.040, 6)
    n.tick()                                                 # a regular call: what arrives from here on is new
    n.heartbeat()
    assert w.s.session.heartbeat.age(w.t) == 0.0


def test_the_messages_used_here_are_the_ones_the_node_serves():
    assert srv.OpenSession.Request().get_fields_and_field_types().keys() >= {"caller", "operator_action_evidence"}
