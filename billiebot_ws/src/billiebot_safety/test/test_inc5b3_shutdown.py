"""INC-5B3 regressions of INC5-F04 (#44; V2-PWR-008, -011; OD-INC5B3-01, -02): when the duty to shut down begins and what ends it.

`h2_*` failed on the unmodified code of 7bafce4 by what it did; the others need the evidence of a service that did not exist there, or are controls. A: a critical battery on record whose time nobody knows leads to the request in the first evaluation, whoever else runs.
B: only a verified service AFTER the event ends the duty or permits the clearance; an older healthy file that is readable, marked and established again does not. Doubles:
the production node of the monitor on a controlled clock and the supervisor core on one directory (test_inc5b_battery, test_inc5b2_shutdown). Every number is a test number."""

import json
import os
import threading
import time as real_time
from dataclasses import replace

import pytest

from billiebot_safety import power_history as ph
from billiebot_safety import supervisor_core as core
from billiebot_safety.battery_core import CRITICAL, NO_DATA, NORMAL, SHUTDOWN
from billiebot_safety.compatibility import Compatibility
from billiebot_safety.latches import Inhibited, Latch, LatchStore, State
from test_inc5b2_shutdown import DEEP, GOOD, GW, HOLD, POWER, STEPS, Robot, critical_event, healthy, host, lost, steps  # noqa: F401
from world import HOST, OWN, PEER, configuration

try:
    from billiebot_safety import power_record as pr
except ImportError:                                          # 7bafce4: the cases that need no evidence of a service run there all the same
    pr = None

EVENT = f"{POWER}@1"


class Alone:
    """The supervisor core with its record; nobody else runs. Every step is saved."""

    def __init__(self, directory, t=0.0, boot="boot-1", power_record=None):
        self.dir, self.t, self.boot, self.record, self.n, self.first = directory, t, boot, power_record, 0, None
        self.start()

    def start(self):
        store = LatchStore(self.dir)
        store.clock, store.since_start, store.host_start = lambda: self.t, lambda: self.t + 7.0, lambda: self.boot
        self.n += 1
        extra = {} if self.record is None else {"power_record": self.record}
        self.s = core.Supervisor(replace(configuration(), power_hold=HOLD), Compatibility(OWN, HOST, PEER), store, self.t, lambda: 1.8e9 + self.t, lambda: f"s{self.n}", **extra)

    def step(self):
        self.s.step(self.t)
        self.s.save()
        if self.s.shutdown_id and self.first is None:
            self.first = self.t
        return self.s.shutdown_id


def unresolved(directory, since=None, boot="boot-1", **state):
    """What a former supervisor left: the latch of a critical battery."""
    store = LatchStore(directory)
    store.clock, store.since_start, store.host_start = lambda: 0.0, lambda: 7.0, lambda: boot
    store.save(State({POWER: Latch(POWER, 1, "battery state critical", "policy state 3")}, 5, critical_since=since, **state))
    return directory


def service(directory, boundary="service-2", resolves=EVENT, **flags):
    """The isolated representation of a verified service, as the monitor's own store writes it."""
    assert ph.HistoryStore(directory).save(ph.History(boundary, resolves=resolves, **flags)) == ""


# ------------------------------------------------------------------------------------ A: a time that nobody knows
@pytest.mark.parametrize("every", [None, 9.0, 0.1], ids=["uninterrupted", "every 9 s", "every step"])
def test_h2_the_request_comes_in_the_first_evaluation_and_stays_through_every_restart(tmp_path, every):
    """7bafce4 requested at 10.0 s without a restart and never within 72 s with one every 9 s."""
    a, born, seen = Alone(unresolved(tmp_path)), 0.0, set()
    for k in range(721):
        a.t = round(k * 0.1, 6)
        if every and k and a.t - born >= every - 1e-9:
            a.start()
            born = a.t
        seen.add(a.step())
        assert a.s.mode == core.SHUTTING_DOWN and not a.s.lease().grants_motion()
    assert a.first == 0.0 and len(seen) == 1 and seen.pop() > 0, "one request, with one identity"


@pytest.mark.parametrize("monitor", ["absent", "late", "restarting", "still marking"])
def test_h2_no_monitor_delays_the_request_or_ends_it(host, monitor):              # noqa: F811
    """The file is the healthy one of the boundary before; the latch of the supervisor has no date."""
    r = healthy(host)
    r.crash("monitor", "supervisor")
    host.service("service-1")
    unresolved(host.dir, boot=host.boot)
    if monitor == "still marking":
        host.disk = "hanging"
        r.monitor()
        host.disk = "good"
    r.supervisor()
    r.s.step(host.t)
    number, t0 = r.s.shutdown_id, host.t
    assert number, "in the first evaluation"
    for _ in range(3):
        r.run(4.0, GOOD)
        if monitor in ("late", "restarting") and host.m is None:
            r.monitor()
        elif monitor == "restarting":
            r.crash("monitor")
    assert r.s.shutdown_id == number and steps(r) == STEPS and r.asked[0][0] - t0 <= 0.3


@pytest.mark.parametrize("first", ["the status of a healthy monitor", "the evaluation"])
def test_h2_the_order_of_the_callbacks_does_not_matter(host, first):               # noqa: F811
    r = healthy(host)
    status = host.m.last
    r.crash("supervisor")
    unresolved(host.dir, boot=host.boot)
    r.supervisor()
    r.s.on_power(status, host.t) if first.startswith("the status") else r.s.step(host.t)
    assert r.requested == 1


def test_h2_a_date_of_another_start_of_the_host_is_no_date(tmp_path):
    a = Alone(unresolved(tmp_path, since=-3.0), boot="boot-2")
    assert a.s.state.critical_since is None and a.step() and a.first == 0.0


def test_an_existing_request_is_repeated_as_it_is(tmp_path):
    """Also the counted number of a record that 7bafce4 has written."""
    a = Alone(unresolved(tmp_path, shutdown_number=1, shutdown_reason="battery policy: shutdown requested"))
    assert (a.s.shutdown_id, a.s.shutdown_reason) == (1, "battery policy: shutdown requested") and a.step() == 1
    service(tmp_path)
    a.t = 5.0
    assert a.step() == 1, "a service on record later withdraws no request"
    a.start()
    assert a.step() == 1
    a.boot = "boot-2"
    a.start()
    assert a.step() == 0 and POWER in a.s.state.latches, "after another start of the host the service counts"


def test_h2_a_disk_that_does_not_write_delays_no_request(tmp_path, monkeypatch):
    a = Alone(unresolved(tmp_path))
    monkeypatch.setattr(LatchStore, "save", lambda *_: (_ for _ in ()).throw(core.StoreError("latch record not written: the test")))
    number = a.step()
    assert number and a.s.store_problem and a.first == 0.0
    monkeypatch.undo()
    a.start()
    assert a.step() == number, "the request was never on record, and the next supervisor finds the same identity"


def test_a_disk_that_hangs_costs_the_request_no_more_than_the_time_of_a_look(tmp_path):
    unresolved(tmp_path)
    os.mkfifo(tmp_path / pr.FILE)                            # to open it waits for a writer that never comes
    a = Alone(tmp_path, power_record=pr.Reader(lambda: pr.read(tmp_path / pr.FILE, lambda: 0.0, lambda: 7.0, lambda: "boot-1")))
    t = real_time.monotonic()
    assert a.step() and real_time.monotonic() - t < 3 * core.LOOK
    os.close(os.open(tmp_path / pr.FILE, os.O_RDWR | os.O_NONBLOCK))


def test_a_stop_that_only_names_a_battery_makes_no_battery(tmp_path):
    LatchStore(tmp_path).save(State({}, 5))
    a = Alone(tmp_path)
    a.s.request_stop("some_node", "test", POWER, a.t)
    for a.t in (0.0, 0.1, 20.0, 80.0):
        assert not a.step() and POWER in a.s.state.latches
    a.start()
    a.t = 90.0
    assert not a.step() and POWER in a.s.state.latches and "no power status" in a.s.cause(POWER, a.t), "and no service is asked for its clearance"


def test_a_supervisor_without_a_valid_configuration_requests_as_well(tmp_path):
    """It evaluates nothing and knows no hold time (OD-INC5B3-02: a time that is not known has passed)."""
    nothing = pr.Reading()
    r = Inhibited(unresolved(tmp_path), "FLT-CFG", "text", "no snapshot", 7)
    r.critical_duty(nothing)
    first = r.state.shutdown_number
    assert first and "battery" in r.state.shutdown_reason and r.save()
    again = Inhibited(tmp_path, "FLT-CFG", "text", "no snapshot", 8)
    again.critical_duty(nothing)
    assert again.state.shutdown_number == first
    for reading, asks in ((pr.Reading(True, resolves=EVENT), False), (pr.Reading(True, resolves=EVENT, critical=True), True), (pr.Reading(True, resolves="x"), True)):
        d = tmp_path / f"{reading.resolves[-1]}{reading.critical}"
        d.mkdir()
        r = Inhibited(unresolved(d), "FLT-CFG", "text", "no snapshot", 7)
        r.critical_duty(reading)
        assert bool(r.state.shutdown_reason) is asks, reading


def test_without_a_policy_no_deadline_is_known_and_the_reason_says_so(tmp_path):
    """The time of the event is on record, but the configuration has no resolved battery policy and so no hold time: there is no deadline to wait for, and what is missing is named."""
    a = Alone(unresolved(tmp_path, since=0.0), t=5.0)
    a.s.cfg = replace(a.s.cfg, power_hold=None)
    number = a.step()
    assert number and a.first == 5.0 and "no hold time is known" in a.s.state.shutdown_reason and "how long" not in a.s.state.shutdown_reason
    a.start()
    assert a.step() == number, "the same request, also with a policy again"


# ------------------------------------------------------------------------------------ the known time: the control
@pytest.mark.parametrize("restarts", [(), (5.0,), (30.0,), (59.0,), (5.0, 30.0, 59.0), (59.9, 60.0)], ids=str)
def test_the_known_deadline_is_kept_exactly(tmp_path, restarts):
    """Critical since 0.0 s on this start of the host; hold 60 s."""
    a = Alone(unresolved(tmp_path, since=0.0))
    numbers = set()
    for k in range(0, 6200):
        a.t = round(k * 0.01, 6)
        if a.t in restarts:
            a.start()
        numbers.add(a.step())
    assert a.first == pytest.approx(HOLD, abs=1e-9) and len(numbers) == 2, "59.99 s: none; 60.00 s: the one request, seen until 61.99 s"


@pytest.mark.parametrize("says", ["critical", "normal"])
def test_h2_what_a_monitor_says_moves_no_deadline(host, says):                     # noqa: F811
    """The monitor that forgot starts again on the healthy file. It says NORMAL, or finds the battery critical once more 30 s later and counts a new hold of its own. The time runs from the first."""
    r = forgotten(host)
    since = r.s.state.critical_since
    r.run(28.0, GOOD)
    r.run(HOLD - (host.t - since) - 0.4, DEEP if says == "critical" else GOOD)
    assert r.requested == 0 and host.m.last.policy_state == (CRITICAL if says == "critical" else NORMAL)
    r.run(0.8)
    assert r.requested == 1 and r.asked[0][0] - since == pytest.approx(HOLD, abs=0.25) and steps(r) == STEPS


# ------------------------------------------------------------------------------------ B: an older healthy file
def forgotten(host, joint=False, dated=True):                                      # noqa: F811
    """The reported case. The very first mark of the monitor hangs, the battery becomes critical, the supervisor's record is written, the monitor crashes. What it left is the closed
    healthy file from before its start."""
    write, settle = ph.HistoryStore.write, host.settle
    host.mp.setattr(ph.HistoryStore, "write", lambda self, body: host.io.wait_for(lambda: False))
    host.settle = lambda *_: None
    r = Robot(host)
    r.run(16.0, GOOD)
    r.run(2.4, DEEP)
    assert host.m.last.policy_state == CRITICAL and POWER in r.s.state.latches and r.s.state.critical_since is not None
    r.crash("monitor", *(["supervisor"] if joint else []))
    host.mp.setattr(ph.HistoryStore, "write", write)
    host.settle = settle
    left = json.loads((host.dir / ph.FILE).read_text())
    assert (left["boundary"], left["open"], left["critical"], left.get("resolves", "")) == ("service-1", False, False, ""), "the stimulus did not occur"
    if not dated:
        s = r.store()
        state, _ = s.load()
        state.critical_since = None
        s.save(state)
    host.t = round(host.t + 0.1, 6)
    r.monitor()
    if joint:
        r.supervisor()
    return r


@pytest.mark.parametrize("joint", [False, True], ids=["monitor", "monitor and supervisor"])
def test_h2_a_healthy_file_from_before_the_event_ends_no_duty(host, joint):       # noqa: F811
    """7bafce4 said after 71.4 s: NORMAL, C5 satisfied, no request, and the operator could clear."""
    r = forgotten(host, joint)
    since = r.s.state.critical_since
    r.run(20.0, GOOD)
    m = host.m.last
    assert m.policy_state == NORMAL and m.history_established, "the monitor cannot know"
    c5 = next(c for c in r.s.conditions(core.SOURCE_MANUAL, host.t) if c.cid == "C5")
    assert not c5.met and "no verified service after it" in c5.reason
    sid = r.session()
    cleared, refused, _ = r.s.clear(GW, sid, [POWER], host.t)
    assert cleared == [] and "no verified service after it" in dict(refused)[POWER] and r.s.mode == core.FAULT_LATCHED
    assert not r.s.request_motion(GW, core.SOURCE_MANUAL, sid, "", host.t, lambda: host.t)[0]
    r.run(HOLD + 11.4 - (host.t - since), GOOD)
    assert r.requested == 1 and steps(r) == STEPS and r.asked[0][0] - since == pytest.approx(HOLD, abs=0.25)
    assert "no verified service" in r.s.shutdown_reason and r.s.clear(GW, sid, [POWER], host.t)[0] == []


def test_h2_without_a_date_the_request_does_not_wait_for_the_forgetful_monitor(host):         # noqa: F811
    r = forgotten(host, joint=True, dated=False)
    r.s.step(host.t)
    assert r.requested == 1
    assert steps(r.run(20.0, GOOD)) == STEPS and host.m.last.policy_state == NORMAL


@pytest.mark.parametrize("what", ["the same boundary", "another boundary", "resolves an older event", "resolves nothing", "format 2", "critical again", "damaged", "missing", "a directory"])
@pytest.mark.parametrize("since", [None, 0.0], ids=["no date", "dated"])
def test_what_is_no_service_after_the_event(tmp_path, what, since):
    a_dir = unresolved(tmp_path, since=since)
    f = a_dir / pr.FILE
    if what == "the same boundary":
        service(a_dir, "service-1", "")
    elif what in ("another boundary", "resolves nothing"):
        service(a_dir, "service-2", "")
    elif what == "resolves an older event":
        service(a_dir, "service-2", f"{POWER}@0")
    elif what == "format 2":
        body = {"format": "billiebot.power_history/2", "boundary": "service-2", "warning": False, "critical": False, "shutdown": False, "open": False, "critical_since": None,
                "host_start": "boot-1"}
        f.write_text(json.dumps({**body, "sha256": pr.digest(body)}))
    elif what == "critical again":
        service(a_dir, critical=True)
    elif what == "damaged":
        service(a_dir)
        f.write_text(f.read_text().replace("service-2", "service-3"))
    elif what == "a directory":
        f.mkdir()
    a = Alone(a_dir)
    for a.t in (0.0, 1.0, 59.0, 60.0):
        a.step()
        assert not a.s.cause(POWER, a.t) == ""
    assert a.first == (0.0 if since is None or what == "critical again" else 60.0)


@pytest.mark.parametrize("since", [None, 0.0], ids=["no date", "dated"])
@pytest.mark.parametrize("when", ["before the start", "before the decision"])
def test_a_service_on_record_before_the_decision_leads_to_no_request(tmp_path, since, when):
    """Positive control, without any monitor and without a time of grace. An undated event leaves no time between start and decision."""
    a_dir = unresolved(tmp_path, since=since)
    if when == "before the start" or since is None:
        service(a_dir)
    a = Alone(a_dir)
    for k in range(700):
        a.t = round(k * 0.1, 6)
        if k == 599:
            service(a_dir)
        a.step()
    assert a.first is None and POWER in a.s.state.latches and a.s.mode == core.FAULT_LATCHED


@pytest.mark.parametrize("order", ["supervisor first", "monitor first"])
def test_after_the_service_fresh_evidence_the_operator_and_a_new_request_are_needed(host, order):         # noqa: F811
    r = forgotten(host)
    r.crash("monitor", "supervisor")
    host.service("service-2", resolves=critical_event(host.dir))
    for x in ("supervisor", "monitor") if order == "supervisor first" else ("monitor", "supervisor"):
        getattr(r, x)()
        r.run(0.4, GOOD)
    sid = r.session()
    assert r.s.clear(GW, sid, [POWER], host.t)[0] == [], "no filtered voltage yet"
    r.run(1.0, GOOD)
    r.s.session = None
    r.run(16.0, GOOD)
    assert host.m.last.policy_state == NORMAL and r.requested == 0 and r.s.mode == core.FAULT_LATCHED, "nothing clears by itself"
    sid = r.session()
    assert r.s.clear(GW, sid, [POWER], host.t)[0] == [POWER] and r.s.mode == core.MONITORING and not r.s.authorized
    r.crash("supervisor", "monitor")
    r.supervisor()
    r.monitor()
    assert r.run(HOLD + 5.0, GOOD).requested == 0 and not r.s.state.latches and r.asked == []


def test_the_battery_that_is_critical_after_a_service_is_another_event(host):   # noqa: F811
    """The former latch is not cleared yet. The service was after that event and not after this one."""
    r = forgotten(host)
    former = critical_event(host.dir)
    r.crash("monitor")
    host.service("service-2", resolves=former)
    r.monitor()
    r.run(16.0, GOOD)
    r.run(1.2, DEEP)
    since = r.s.state.critical_since
    assert critical_event(host.dir) != former and host.t - since < 0.5
    r.crash("monitor", "supervisor")
    r.supervisor()
    r.run(HOLD - 1.0 - (host.t - since))
    assert r.requested == 0
    assert r.run(1.4).requested == 1


@pytest.mark.parametrize("known", [True, False], ids=["with its time", "after another start of the host"])
def test_h2_a_critical_battery_that_only_the_monitor_has_on_record(host, known):   # noqa: F811
    """The supervisor crashed before it wrote its latch, and no monitor comes back. The surviving record is the monitor's."""
    r = healthy(host)
    before = {p: p.read_bytes() for p in host.dir.glob("safety_latches*")}
    r.run(1.4, DEEP)
    onset = r.s.state.critical_since
    r.crash("monitor", "supervisor")
    for p, x in before.items():
        p.write_bytes(x)
    if not known:
        host.boot = "start-2"
    r.supervisor()
    r.s.step(host.t)
    assert POWER in r.s.state.latches and r.requested == (0 if known else 1)
    if known:
        assert r.run(HOLD - 0.4 - (host.t - onset)).requested == 0
        assert r.run(1.0).requested == 1


def test_a_late_write_of_the_former_monitor_makes_no_service(tmp_path):
    """The hanging mark of an old process lands after the service was recorded and takes its place. What is gone is no evidence, and nothing invents it."""
    a_dir = unresolved(tmp_path)
    old = ph.HistoryStore(a_dir)
    body = old.body(ph.History("service-1"), True)
    service(a_dir)
    assert old.write(body) == ""
    assert Alone(a_dir).step()


def test_the_late_status_of_the_former_monitor_is_about_the_former_event(host):    # noqa: F811
    r = forgotten(host)
    r.run(1.2, DEEP)
    late = host.m.last
    assert late.critical_latched
    r.run(0.4, GOOD)
    r.crash("monitor")
    event = critical_event(host.dir)
    host.service("service-2", resolves=event)
    r.monitor()
    r.run(16.0, GOOD)
    r.s.on_power(late, host.t)
    r.run(HOLD, GOOD)
    assert critical_event(host.dir) == event and r.requested == 0


def test_the_monitor_carries_the_name_of_the_event_through_its_files(host):        # noqa: F811
    host.service("service-2", resolves=EVENT)
    for end in (host.stop, host.crash, host.crash):
        host.start()
        host.run(2.0, GOOD)
        assert json.loads((host.dir / ph.FILE).read_text())["resolves"] == EVENT
        end()


def test_a_file_of_format_2_is_read_and_written_on(host):                          # noqa: F811
    """What 7bafce4 left: closed, healthy, without the name of an event. Then the same with a critical battery."""
    f = host.dir / ph.FILE
    for critical in (False, True):
        body = {k: v for k, v in json.loads(f.read_text()).items() if k not in ("resolves", "interval", "sha256")}
        body.update(format="billiebot.power_history/2", critical=critical, open=False)
        f.write_text(json.dumps({**body, "sha256": pr.digest(body)}))
        assert pr.read(f, lambda: host.t, lambda: host.t + 7.0, lambda: host.boot).known
        host.start()
        m = host.run(1.0, GOOD)
        assert m.history_established and m.critical_latched is critical and json.loads(f.read_text())["format"] == pr.FORMAT
        host.stop()


def test_an_interrupted_migration_leaves_the_former_file(host):                    # noqa: F811
    f = host.dir / ph.FILE
    before = f.read_bytes()
    host.disk = "failing"
    assert "not written" in host.store().save(ph.History("service-1"), True) and f.read_bytes() == before
    assert not list(host.dir.glob(".*.tmp"))


# ------------------------------------------------------------------------------------ identity of the request
def test_h2_a_request_that_was_lost_is_found_again_and_another_event_has_another(tmp_path):
    """Published, acted on, and never written: the record keeps the latch only. The next supervisor asks under the same identity. After another start of the host it is another shutdown."""
    unresolved(tmp_path)
    before = (tmp_path / "safety_latches.json").read_bytes(), (tmp_path / "safety_latches.revision").read_bytes()
    a = Alone(tmp_path)
    number = a.step()
    (tmp_path / "safety_latches.json").write_bytes(before[0])
    (tmp_path / "safety_latches.revision").write_bytes(before[1])
    a.start()
    assert a.step() == number
    a.boot = "boot-2"
    a.start()
    assert a.step() not in (0, number)
    assert len({pr.request_number(f"{POWER}@{n}", b) for n in range(50) for b in ("boot-1", "boot-2")}) == 100


def test_h2_numbers_are_not_used_again_after_the_record_is_lost(tmp_path):
    a = Alone(tmp_path)
    numbers = []
    for k in range(3):
        sid = a.s.open_session(GW, "click", a.t)[1]
        from billiebot_interfaces.msg import OperatorHeartbeat
        a.s.on_heartbeat(OperatorHeartbeat(session_id=sid, heartbeat_sequence=1), a.t)
        assert a.s.request_shutdown(GW, sid, "click", "end of work", a.t)[0]
        numbers.append(a.step())
        for f in tmp_path.iterdir():
            f.unlink()
        a.t += 1.0
        a.start()
    assert len(set(numbers)) == 3 and all(0 < n < 2**63 for n in numbers)


# ------------------------------------------------------------------------------------ what cannot be told apart (OD-INC5B3-01)
def test_after_the_pair_that_looks_the_same_a_new_critical_state_is_requested_at_once(host, tmp_path_factory, monkeypatch):      # noqa: F811
    """A healthy crash, and a critical battery that neither process had written before both crashed: the next processes find the same (test_inc5b2_shutdown.py::
    test_two_histories_that_leave_the_same_records). In both motion stays inhibited through the rebound and the unknown history is said; no shutdown is begun on that alone. Once
    the battery is found critical, the request comes with it. A and B differ from this pair: there one of the records has the event."""
    seen = {}
    for name, count in (("healthy", GOOD), ("critical", DEEP)):
        h = type(host)(tmp_path_factory.mktemp(name), monkeypatch).service()
        r = healthy(h)
        h.disk = "hanging"
        r.run(5.0, count, save=False)
        assert (POWER in r.s.state.latches) is (count == DEEP)
        h.crash()
        with h.io:
            h.io.notify_all()
        h.disk = "good"
        r.supervisor()
        r.monitor()
        r.run(HOLD + 5.0, GOOD)
        c5 = next(c for c in r.s.conditions(core.SOURCE_MANUAL, h.t) if c.cid == "C5")
        assert r.requested == 0 and h.m.last.policy_state == NO_DATA and "history since the last service boundary not known" in c5.reason
        t = h.t
        r.run(2.0, DEEP)
        assert h.m.last.policy_state == SHUTDOWN and r.requested == 1 and r.asked[0][0] - t <= 1.6 and steps(r) == STEPS
        seen[name] = (c5.reason.split(";")[0], [round(x - t, 1) for x, _ in r.asked])
        h.crash()
    assert seen["healthy"] == seen["critical"]


def test_the_reader_gives_the_newest_reading_and_never_more_than_its_time():
    gate, n = threading.Event(), [0]

    def slow():
        n[0] += 1
        if n[0] > 1:
            gate.wait(5.0)
        return pr.Reading(True, boundary=str(n[0]))
    r = pr.Reader(slow)
    assert r(2.0).boundary == "1"
    t = real_time.monotonic()
    assert r(0.05).boundary == "1" and 0.04 < real_time.monotonic() - t < 1.0, "the former one, after its time"
    assert r(0.0).boundary == "1"
    gate.set()
    assert int(r(2.0).boundary) >= 2
