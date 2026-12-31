"""INC-5B2 regressions of INC5-F04 (#44; V2-PWR-008, -011, -012; OD-INC5B2-01, -03): the duty to shut down after a critical battery.

`h1_*` failed on the unmodified code of 6dab631. Three programs run on one controlled clock and one directory: the production node of the battery
monitor (`Host`, `Monitor` of test_inc5b_battery), the supervisor core with its record, and the shutdown coordinator. A crash ends one of them with whatever
is on the disk at that moment. Every number is a test number; nothing is shut down."""

import json
from dataclasses import replace

import pytest

from billiebot_interfaces.msg import OperatorHeartbeat
from billiebot_safety import power_history as ph
from billiebot_safety import shutdown_core as sc
from billiebot_safety import supervisor_core as core
from billiebot_safety.battery_core import CRITICAL, NO_DATA, NORMAL, SHUTDOWN
from billiebot_safety.compatibility import Compatibility
from billiebot_safety.latches import Latch, LatchStore, State, StoreError
from test_inc5b_battery import EMPTY, GOOD, Host
from world import GW, HOST, OWN, PEER, World, configuration

HOLD = 60.0
POWER = core.FLT_POWER
DEEP = 860.0
OLD = not hasattr(core.Supervisor, "_critical_duty")      # H1: no hold time and no host clock to give


def critical_event(directory):
    """What a verified service names: the critical battery in the supervisor's record, as nobody can name it before it happened."""
    x, = (x for x in json.loads((directory / "safety_latches.json").read_text())["latches"] if x["code"] == POWER)
    return f"{x['code']}@{x['time_ns']}"


@pytest.fixture
def host(tmp_path, monkeypatch):
    h = Host(tmp_path, monkeypatch).service()
    yield h
    if h.m is not None:
        h.crash()
    with h.io:
        h.io.notify_all()


class Robot:
    """The three programs. `run` lets time pass in steps of 0.2 s and carries every message of the monitor to the supervisor, and the supervisor's state to the
    coordinator, whose owners answer at once."""

    def __init__(self, host, monitor=True, coordinator=True):
        self.host, self.w, self.k, self.asked, self.names, self.numbers = host, None, None, [], 0, []
        cfg = configuration()
        self.cfg = cfg if OLD else replace(cfg, power_hold=HOLD)
        LatchStore(host.dir).save(State({}, 5))
        self.taken = 0
        if monitor:
            self.monitor()
        self.supervisor()
        if coordinator:
            self.coordinator()

    def monitor(self):
        self.host.start()
        self.taken = 0

    def store(self):
        s = LatchStore(self.host.dir)
        if not OLD:
            s.clock, s.since_start, s.host_start = lambda: self.host.t, lambda: self.host.t + 7.0, lambda: self.host.boot
        return s

    def supervisor(self):
        self.names += 1
        self.name = f"supervisor-{self.names}"
        self.s = core.Supervisor(self.cfg, Compatibility(OWN, HOST, PEER), self.store(), self.host.t, lambda: self.host.date + self.host.t, lambda: self.name)

    def session(self):
        ok, sid, why = self.s.open_session(GW, "click", self.host.t)
        assert ok, why
        self.s.on_heartbeat(OperatorHeartbeat(session_id=sid, heartbeat_sequence=1), self.host.t)
        return sid

    def coordinator(self):
        self.k = sc.Shutdown(3.0)

    def deliver(self):
        """What has been published since the last time; the supervisor writes its record after it has decided."""
        if self.host.m is not None and self.s is not None:
            for m in self.host.m.sent[self.taken:]:
                self.s.on_power(m, self.host.t)
            self.taken = len(self.host.m.sent)
        if self.s is not None:
            self.s.step(self.host.t)
            self.s.lease()
            _ = self.requested

    def run(self, seconds, count=None, save=True):
        for _ in range(round(seconds / 0.2)):
            if self.host.m is None:
                self.host.t = round(self.host.t + 0.2, 6)
            else:
                self.host.run(0.2, count)
            self.deliver()
            if self.s is not None and save:
                self.s.save()
            self.coordinate()
        return self

    def coordinate(self):
        t = self.host.t
        if self.k is None:
            return
        if self.s is not None:
            self.k.on_status(self.name, self.s.shutdown_id, self.s.shutdown_reason, sc.Stop(True, True), t)
        while (p := self.k.step(t)) is not None:
            self.asked.append((t, p))
            self.k.answer(p, self.k.key, True, [], t)

    def crash(self, *what):
        for x in what:
            if x == "monitor":
                self.host.crash()
            else:
                setattr(self, {"supervisor": "s", "coordinator": "k"}[x], None)

    @property
    def requested(self):
        """The how-manieth shutdown the supervisor asks for: 0 none; the number itself is an identity and no count (INC-5B3)."""
        if self.s is None:
            return None
        n = self.s.shutdown_id
        if n and n not in self.numbers:
            self.numbers.append(n)
        return self.numbers.index(n) + 1 if n else 0


STEPS = [sc.FLUSH, sc.MARKER, sc.NOTIFY, sc.STOP_PI, sc.STOP_JETSON]


def steps(r):
    return [p for _, p in r.asked]


def healthy(host, **kw):
    r = Robot(host, **kw).run(16.0)
    assert host.m.last.policy_state == NORMAL and host.m.last.history_established and r.requested == 0
    assert json.loads((host.dir / ph.FILE).read_text())["open"]
    return r


def lost(r, count, seconds=5.0):
    """The monitor reaches its state while its own file cannot be written: the older healthy one stays. The supervisor's disk is another matter."""
    disk, write = r.host.disk, ph.HistoryStore.write
    r.host.mp.setattr(ph.HistoryStore, "write", lambda self, body: "power history not written: the test")
    if r.host.m is not None:
        r.host.m.recorder.store.write = lambda body: "power history not written: the test"
    r.run(seconds, count)
    r.host.mp.setattr(ph.HistoryStore, "write", write)
    r.host.disk = disk
    assert not json.loads((r.host.dir / ph.FILE).read_text())["critical"], "the stimulus did not occur"
    return r


# ------------------------------------------------------------------ the reported cases
@pytest.mark.parametrize("count, state", [(DEEP, CRITICAL), (EMPTY, SHUTDOWN)], ids=["critical", "requested"])
@pytest.mark.parametrize("killed", [("monitor",), ("supervisor",), ("monitor", "supervisor"), ("monitor", "supervisor", "coordinator")], ids="+".join)
def test_h1_a_critical_battery_is_not_forgotten_by_the_shutdown(host, count, state, killed):
    """860 counts for 5 s: CRITICAL; 840: SHUTDOWN_REQUESTED. The file of the monitor is still the older one when it ends. Then 65 s of healthy readings. H1 stayed at
    request number 0: the supervisor had the latch and no duty. Nothing may be NORMAL or cleared meanwhile."""
    r = lost(healthy(host), count)
    assert host.m.last.policy_state == state and POWER in r.s.state.latches
    before, t0 = len(r.asked), host.t
    r.crash(*killed)
    r.run(0.4)
    for x in killed:
        getattr(r, x)()
    r.run(65.0, GOOD)
    assert r.requested, "the duty was lost"
    if "monitor" in killed:
        assert host.m.last.policy_state == NO_DATA and not host.m.last.history_established and not host.m.last.critical_latched, "the monitor alone cannot know"
    assert steps(r) == STEPS * (2 if before and "coordinator" in killed else 1), (before, r.asked)
    assert r.s.mode == core.SHUTTING_DOWN and POWER in r.s.state.latches and r.k.clean
    assert max(t for t, _ in r.asked) <= t0 + HOLD + 1.0


# ------------------------------------------------------------------ the time that is left
@pytest.mark.parametrize("killed", [(), ("supervisor",), ("monitor", "supervisor")], ids=lambda x: "+".join(x) or "nobody")
def test_h1_the_deadline_is_that_of_the_uninterrupted_control(host, killed):
    """60 s hold. Restart at 59 s, seen at 61 s; the file of the monitor is lost, the supervisor's record has the time."""
    r = lost(healthy(host), DEEP, 1.2)
    t0 = host.t
    r.run(57.8, GOOD)
    assert r.requested == 0 and host.m.last.policy_state == CRITICAL
    r.crash(*killed)
    r.run(0.4)
    for x in killed:
        getattr(r, x)()
    r.run(HOLD - (host.t - t0) - 0.6)
    assert r.requested == 0, "not before its time either"
    r.run(1.0)
    assert r.requested == 1 and steps(r) == STEPS
    assert r.asked[0][0] - t0 == pytest.approx(HOLD, abs=0.5)


def test_h1_after_the_monitor_is_gone_for_good_the_supervisor_keeps_the_deadline(host):
    r = lost(healthy(host), DEEP, 1.2)
    t0 = host.t
    r.run(10.0)
    r.crash("monitor")
    r.run(HOLD - 10.0 - 0.6)
    assert r.requested == 0
    r.run(1.0)
    assert r.requested == 1 and r.asked[0][0] - t0 == pytest.approx(HOLD, abs=0.5)


def test_h1_repeated_crashes_give_no_new_hold_time(host):
    r = lost(healthy(host), DEEP, 1.2)
    t0 = host.t
    while r.requested == 0 and host.t < t0 + 2 * HOLD:
        r.crash("monitor", "supervisor")
        r.run(0.4)
        r.monitor()
        r.supervisor()
        r.run(7.0, GOOD)
    assert r.requested == 1 and host.t - t0 <= HOLD + 7.6


@pytest.mark.parametrize("what", ["another start of the host", "no time in the record"])
def test_h1_a_time_that_is_not_known_has_passed(host, what):
    """OD-INC5B2-03: at once, and not after another hold."""
    r = lost(healthy(host), DEEP, 1.2)
    r.crash("monitor", "supervisor")
    if what == "another start of the host":
        host.boot = "start-2"
    else:
        s = r.store()
        state, _ = s.load()
        s.save(State(state.latches, state.epoch))
    r.run(0.4)
    r.monitor()
    r.supervisor()
    t = host.t
    r.run(2.0, GOOD)
    assert r.requested and r.asked[0][0] - t <= 1.0 and steps(r) == STEPS


def test_h1_a_latch_that_only_the_record_has_leads_to_the_request(host):
    """A record with nothing but the latch: what INC-5B wrote."""
    r = healthy(host)
    r.crash("monitor", "supervisor")
    r.store().save(State({POWER: Latch(POWER, 1, "", "")}, 9))
    r.monitor()
    r.supervisor()
    r.s.step(host.t)
    assert r.requested == 1, "in the first evaluation (OD-INC5B3-02)"
    assert steps(r.run(2.0, GOOD)) == STEPS


def test_h1_without_any_monitor_the_duty_does_not_wait_for_one(host):
    """7bafce4 waited 10 s for a word of the monitor; the owner has rejected that (OD-INC5B3-02)."""
    r = lost(healthy(host), DEEP, 1.2)
    r.crash("monitor", "supervisor")
    host.boot = "start-2"
    r.supervisor()
    r.s.step(host.t)
    assert r.requested == 1


# ------------------------------------------------------------------ what is not a duty
def test_a_verified_service_ends_the_duty_and_the_operator_clears(host):
    """The synthetic boundary. The history is known and has no critical battery: nothing is requested, and the latch stays until the operator clears it."""
    r = lost(healthy(host), DEEP, 1.2)
    r.crash("monitor", "supervisor")
    host.boot = "start-2"
    host.service("service-2", resolves=critical_event(host.dir))
    r.monitor()
    r.supervisor()
    r.run(HOLD + 20.0, GOOD)
    assert r.requested == 0 and POWER in r.s.state.latches and host.m.last.policy_state == NORMAL and r.asked == []
    sid = r.session()
    assert r.s.clear(GW, sid, [POWER], host.t)[0] == [POWER]
    r.crash("supervisor")
    r.supervisor()
    assert r.run(HOLD + 5.0, GOOD).requested == 0 and not r.s.state.latches


def test_the_start_of_the_monitor_does_not_matter_after_a_service(host):
    """Between its first status and the mark in its file the history does not count as established. The service is on record all the same, and the supervisor reads it."""
    r = healthy(host)
    r.crash("monitor", "supervisor")
    r.store().save(State({POWER: Latch(POWER, 1, "", "")}, 9))
    host.boot = "start-2"
    host.service("service-2", resolves=critical_event(host.dir))
    r.supervisor()
    host.disk = "hanging"
    r.monitor()
    assert any("not marked as in use yet" in x for x in host.m.last.reasons)
    assert r.run(1.0, GOOD, save=False).requested == 0       # the supervisor's own write would hang here as well: it has a service to note (INC-5B4)
    host.disk = "good"


def test_a_stop_by_name_is_no_battery(tmp_path):
    """Any node may ask for a stop and name any code. It latches as such; no hosts are shut down on that word, now or after a restart."""
    w = World(tmp_path, configuration() if OLD else configuration(power_hold=HOLD)).ready()
    w.over["power"].update(history_established=False, policy_state=0)
    w.s.request_stop("some_node", "test", POWER, w.t)
    w.run(20.0)
    assert POWER in w.s.state.latches and w.s.shutdown_id == 0
    w.start()
    w.run(20.0)
    assert POWER in w.s.state.latches and w.s.shutdown_id == 0


# ------------------------------------------------------------------ one request, one sequence
def test_h1_a_request_outlives_the_supervisor_and_is_not_carried_out_twice(host):
    """The sequence has ended; the supervisor restarts. Its request is the same one: same number, SHUTTING_DOWN from its first message on, and no owner is asked again."""
    r = lost(healthy(host), EMPTY).run(2.0)
    assert r.requested == 1 and steps(r) == STEPS and r.k.phase == sc.ENDED
    for _ in range(3):
        r.crash("supervisor")
        r.run(0.4)
        r.supervisor()
        assert r.s.mode == core.SHUTTING_DOWN and r.requested == 1 and "battery" in r.s.shutdown_reason
        r.run(5.0, GOOD)
    assert steps(r) == STEPS, "no step is repeated"


def test_h1_a_supervisor_that_restarts_during_the_sequence_continues_it(host):
    r = lost(healthy(host, coordinator=False), EMPTY)
    r.coordinator()
    r.k.on_status(r.name, r.s.shutdown_id, r.s.shutdown_reason, sc.Stop(True, True), host.t)
    assert r.k.step(host.t) == sc.FLUSH
    r.asked.append((host.t, sc.FLUSH))
    r.crash("supervisor")
    r.supervisor()
    r.k.on_status(r.name, r.s.shutdown_id, r.s.shutdown_reason, sc.Stop(True, True), host.t)
    r.k.answer(sc.FLUSH, r.k.key, True, [], host.t)
    r.run(5.0)
    assert r.requested == 1 and steps(r) == STEPS and r.k.clean


def test_a_coordinator_that_comes_later_finds_the_request(host):
    r = lost(healthy(host, coordinator=False), EMPTY).run(5.0)
    assert r.requested == 1 and r.asked == []
    r.coordinator()
    assert steps(r.run(1.0)) == STEPS and sc.NOTICE in r.k.notice


def test_h1_the_request_of_the_operator_outlives_the_supervisor_and_not_the_host(host):
    r = healthy(host)
    sid = r.session()
    assert r.s.request_shutdown(GW, sid, "click", "end of work", host.t)[0]
    r.run(1.0)
    r.crash("supervisor")
    r.supervisor()
    assert (r.requested, r.s.mode) == (1, core.SHUTTING_DOWN) and "operator" in r.s.shutdown_reason and steps(r.run(2.0)) == STEPS
    r.crash("supervisor")
    host.boot = "start-2"
    r.supervisor()
    assert r.requested == 0 and r.s.mode != core.SHUTTING_DOWN, "the hosts were started again since"


def test_h1_the_request_after_another_start_of_the_host_is_another_one(host):
    """After another start of the hosts with the battery still critical: the duty again, and a coordinator that knew the former one sees that it is another."""
    r = lost(healthy(host), EMPTY).run(2.0)
    r.crash("monitor", "supervisor")
    host.boot = "start-2"
    r.monitor()
    r.supervisor()
    r.run(2.0, GOOD)
    assert r.requested == 2 and steps(r) == STEPS * 2


def test_a_supervisor_that_cannot_write_still_requests(host):
    """No duty waits for a disk: with a record that cannot be written the request comes all the same, once."""
    r = healthy(host)

    def broken(state):
        raise StoreError("latch record not written: the test")
    r.s.store.save = broken
    r.run(5.0, EMPTY)
    assert r.requested == 1 and steps(r) == STEPS


# ------------------------------------------------------------------ what cannot be told apart (open: an owner decision)
def after_a_crash(host, before, count):
    """Monitor and supervisor crash; the next ones find a history that is not known. Then the battery measures `count`."""
    r = healthy(host)
    if before == "critical":
        lost(r, count)
        r.s.store.path.unlink()                              # nor does the supervisor's record show it
    r.crash("monitor", "supervisor")
    if before == "no file":
        (host.dir / ph.FILE).unlink()
    r.supervisor()
    r.monitor()
    if before != "critical":
        r.run(20.0, GOOD)
        assert host.m.last.policy_state == NO_DATA
    assert not host.m.last or not host.m.last.history_established
    assert r.requested == 0
    r.run(7.0, count)
    assert host.m.last.critical_latched and not host.m.last.history_established
    return r


@pytest.mark.parametrize("before", ["critical", "healthy", "no file"])
def test_h1_a_battery_found_critical_after_an_unknown_history_has_no_new_hold_time(host, before):
    """No record shows whether it was critical before the crash, but the running monitor measures it now, at 860 counts. Since when is not known, so the request comes
    with the latch (OD-INC5B2-03). H1 waited another 60 s."""
    r = after_a_crash(host, before, DEEP)
    assert host.m.last.policy_state == SHUTDOWN and r.requested == 1 and steps(r) == STEPS


@pytest.mark.parametrize("before", ["healthy", "no file"])
def test_below_the_shutdown_threshold_the_request_never_waited(host, before):
    """Control: at 840 counts the threshold decides, whatever is known of the time."""
    r = after_a_crash(host, before, EMPTY)
    assert host.m.last.policy_state == SHUTDOWN and r.requested == 1 and steps(r) == STEPS


def test_two_histories_that_leave_the_same_records(host, tmp_path_factory, monkeypatch):
    """A: a healthy monitor and supervisor crash. B: the battery becomes critical, neither record is on the disk yet (the storage stands still, or both end within the
    time of one write), and both crash. What the next processes find is the same, byte for byte but for the time marks of the supervisor's record. So they do the
    same: motion stays inhibited and no shutdown is requested. This is NOT a recovery of the shutdown in B; it is the open part of INC5-F04."""
    left = {}
    for name, count in (("healthy", GOOD), ("critical", DEEP)):
        h = Host(tmp_path_factory.mktemp(name), monkeypatch).service()
        r = healthy(h)
        before = {p.name: p.read_bytes() for p in h.dir.iterdir()}
        h.disk = "hanging"
        r.run(5.0, count, save=False)
        assert (POWER in r.s.state.latches) is (count == DEEP) and (h.m.last.policy_state == CRITICAL) is (count == DEEP)
        h.crash()
        with h.io:
            h.io.notify_all()
        assert {p.name: p.read_bytes() for p in h.dir.iterdir() if not p.name.endswith(".tmp")} == before
        h.disk = "good"
        r.supervisor()
        r.monitor()
        r.run(HOLD + 5.0, GOOD)
        m = h.m.last
        left[name] = (m.policy_state, m.history_established, m.critical_latched, r.requested, sorted(r.s.state.latches), json.loads(before[ph.FILE])["critical"],
                      [x for x in m.reasons if "not known" in x])
        assert not m.history_established and m.policy_state == NO_DATA and r.requested == 0
        assert "C5" in {c.cid for c in r.s.conditions(core.SOURCE_MANUAL, h.t) if not c.met}, "inhibited"
        h.crash()
    assert left["healthy"] == left["critical"]
