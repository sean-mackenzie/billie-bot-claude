"""INC-5B4 regressions of INC5-F04-D, -E and -F (#44; V2-PWR-008, -011): one shutdown for one critical battery, whichever record of it survives.

`h3_*` failed on the unmodified code of 8526503 by what it did; the others are controls or need a record that did not exist there. D: the monitor's last record is found by a
supervisor that goes on running. E: the monitor's own request for the shutdown outweighs an older latch with a time. F: one battery event has one identity, also when the
supervisor's record of it never landed. Doubles: the production node of the monitor on a controlled clock, the supervisor core and the coordinator core with their real records in
one directory, and owners that keep the contract of ShutdownStep.srv. A crash leaves what is on the disk. Every number is a test number; nothing is shut down."""

import hashlib
import json
import threading
import time as real_time
from dataclasses import replace

import pytest

from billiebot_safety import latches as la
from billiebot_safety import power_history as ph
from billiebot_safety import power_record as pr
from billiebot_safety import shutdown_core as sc
from billiebot_safety import shutdown_record as rec
from billiebot_safety import supervisor_core as core
from billiebot_safety.battery_core import CRITICAL, NORMAL, SHUTDOWN
from billiebot_safety.latches import Inhibited, Latch, LatchStore, State
from test_inc5b2_shutdown import DEEP, GOOD, GW, HOLD, POWER, Robot, critical_event, host      # noqa: F401
from test_inc5b3_coordinator import ORDER, Owners
from test_inc5b3_shutdown import Alone, unresolved
from test_inc5b_battery import EMPTY

LATCHES = "safety_latches*"


class Crew(Robot):
    """The three programs with the coordinator's record and a ledger of the owners. What the supervisor hears and what reaches its disk can be lost."""

    def __init__(self, host, **kw):                                                # noqa: F811
        self.o, self.ids = Owners(), []
        super().__init__(host, **kw)

    def coordinator(self):
        self.k = sc.Shutdown(3.0, host_start=self.host.boot, recorded=0)
        self.p = rec.Progress.__new__(rec.Progress)          # without its thread
        self.p.path = self.host.dir / rec.FILE
        former, problem = self.p._load()
        assert not problem
        if former is not None:
            self.k.restore(former, self.host.t)

    def _record(self):
        if self.k.revision and self.k.recorded != self.k.revision:
            assert self.p.write(self.k.body()) == ""
            self.k.recorded = self.k.revision

    def coordinate(self, most=99):
        """most: this many owners are asked, then the coordinator is gone; the last answer is lost."""
        n = self.s.shutdown_id if self.s is not None else 0
        if n and n not in self.ids:
            self.ids.append(n)
        if self.k is None:
            return
        if self.s is not None:
            self.k.on_status(self.name, n, self.s.shutdown_reason, sc.Stop(True, True), self.host.t)
        idle = 0
        while idle < 2:                                      # a step is put on record first and asked for in the next cycle
            self._record()
            p = self.k.step(self.host.t)
            self._record()
            idle = idle + 1 if p is None else 0
            if p is None:
                continue
            answer = self.o.ask(self.k.key[1], p)
            most -= 1
            if most <= 0:
                self.k = None
                return
            self.k.answer(p, self.k.key, answer, [], self.host.t)
            self._record()

    def until(self, state, count, lost=True):
        """The monitor reaches the state and has it on record. lost: this status never arrives."""
        for _ in range(60):
            self.host.run(0.2, count)
            if self.host.m.last.policy_state == state:
                break
            self.deliver()
            if self.s is not None:
                self.s.save()
        assert self.host.m.last.policy_state == state and (body := self.file())["critical"] and body["shutdown"] is (state == SHUTDOWN), "the stimulus did not occur"
        if lost:
            self.taken = len(self.host.m.sent)
        else:
            self.deliver()
            self.s.save()
        return self

    def file(self):
        return json.loads((self.host.dir / ph.FILE).read_text())

    def onset(self):
        return self.file()["critical_since"] - 7.0           # since_start of the fixture is 7 s ahead of its clock

    def evaluate(self):
        self.s.step(self.host.t)
        return self.s.shutdown_id

    def kept(self):
        return {f: f.read_bytes() for f in self.host.dir.glob(LATCHES)}

    def put_back(self, kept):
        """The writes since then never landed."""
        for f in self.host.dir.glob(LATCHES):
            f.unlink()
        for f, x in kept.items():
            f.write_bytes(x)

    def first_request(self, seconds):
        """Time of the first request within that time, in steps of 0.1 s; None."""
        for _ in range(round(seconds / 0.1)):
            if self.s.shutdown_id:
                return self.host.t
            self.host.t = round(self.host.t + 0.1, 6)
            self.evaluate()
            self.s.save()
        return self.host.t if self.s.shutdown_id else None


def crew(host, **kw):                                                              # noqa: F811
    r = Crew(host, **kw).run(16.0)
    assert host.m.last.policy_state == NORMAL and not r.s.state.latches and r.s.power_record(0.0).known, "a healthy history that this supervisor has read"
    return r


def write(directory, **changes):
    """A record of the monitor as another process of it would write it: whole, with its digest."""
    f = directory / ph.FILE
    body = {k: v for k, v in json.loads(f.read_text()).items() if k != "sha256"}
    body.update(changes)
    f.write_text(json.dumps({**body, "sha256": pr.digest(body)}))


# ------------------------------------------------------------------------------------ D: the last record of the monitor
@pytest.mark.parametrize("supervisor", ["survives", "restarted", "restarted before the write lands"])
def test_h3_the_last_critical_record_of_a_dead_monitor_is_found(host, supervisor):              # noqa: F811
    """The status of the transition is lost and the monitor is gone. 8526503: a supervisor that goes on has no latch and never requests; one that is started again requests in time."""
    r = crew(host)
    healthy = (host.dir / ph.FILE).read_bytes()
    r.until(CRITICAL, DEEP)
    late, onset = (host.dir / ph.FILE).read_bytes(), r.onset()
    r.crash("monitor")
    assert not r.s.state.latches
    if supervisor != "survives":
        if "before" in supervisor:
            (host.dir / ph.FILE).write_bytes(healthy)
        r.crash("supervisor")
        r.supervisor()
        r.evaluate()
        if "before" in supervisor:
            assert not r.s.state.latches and r.first_request(3.0) is None
            (host.dir / ph.FILE).write_bytes(late)
    host.t = round(host.t + 0.1, 6)
    r.evaluate()
    assert POWER in r.s.state.latches and r.s.mode == core.FAULT_LATCHED and r.s.shutdown_id == 0
    assert r.first_request(HOLD + 5.0) == pytest.approx(onset + HOLD, abs=0.1 + 1e-6)


@pytest.mark.parametrize("before", ["missing", "damaged", "a directory", "format of the future"])
def test_h3_an_unsuccessful_reading_is_not_the_last_one(host, before):              # noqa: F811
    """At the start there is no file that can be used, later a healthy one, and then the critical one. 8526503 took only the first that it could read."""
    r = crew(host)
    healthy = (host.dir / ph.FILE).read_bytes()
    r.until(CRITICAL, DEEP)
    late, onset, f = (host.dir / ph.FILE).read_bytes(), r.onset(), host.dir / ph.FILE
    r.crash("monitor", "supervisor")
    f.unlink()
    if before == "damaged":
        f.write_bytes(late.replace(b"true", b"false", 1))
    elif before == "a directory":
        f.mkdir()
    elif before == "format of the future":
        f.write_bytes(late.replace(b"power_history/", b"power_history/9"))
    r.supervisor()
    assert r.evaluate() == 0 and not r.s.state.latches and r.first_request(2.0) is None
    f.rmdir() if f.is_dir() else f.unlink(missing_ok=True)
    f.write_bytes(healthy)
    assert r.first_request(2.0) is None and not r.s.state.latches
    f.write_bytes(late)
    assert r.first_request(HOLD) == pytest.approx(onset + HOLD, abs=0.1 + 1e-6)


@pytest.mark.parametrize("offset, asks", [(-0.01, False), (0.0, True), (0.01, True), (30.0, True)])
def test_h3_a_deadline_that_has_passed_when_the_record_is_found(host, offset, asks):            # noqa: F811
    """Found just before, at, just after and long after the original deadline: at once in the evaluation that finds it, and never a new hold time."""
    r = crew(host)
    healthy = (host.dir / ph.FILE).read_bytes()
    r.until(CRITICAL, DEEP)
    late, onset = (host.dir / ph.FILE).read_bytes(), r.onset()
    r.crash("monitor")
    (host.dir / ph.FILE).write_bytes(healthy)
    host.t = round(onset + HOLD + offset, 6)
    r.evaluate()
    assert not r.s.state.latches
    (host.dir / ph.FILE).write_bytes(late)
    assert bool(r.evaluate()) is asks and POWER in r.s.state.latches
    if not asks:
        host.t = round(onset + HOLD, 6)
        assert r.evaluate()


@pytest.mark.parametrize("why", ["no time", "another start of the host"])
def test_h3_an_event_without_a_usable_time_is_requested_when_it_is_found(host, why):            # noqa: F811
    r = crew(host)
    r.until(CRITICAL, DEEP)
    r.crash("monitor")
    write(host.dir, **({"critical_since": None} if why == "no time" else {"host_start": "start-0"}))
    assert r.evaluate() and r.s.state.critical_since is None


def test_h3_motion_ends_when_the_record_is_found(host):                            # noqa: F811
    """Manual motion is authorized; the lost status would have ended it. The record does, in the evaluation that finds it."""
    r = crew(host)
    r.until(CRITICAL, DEEP)
    r.crash("monitor")
    r.s.mode, r.s.source = core.MANUAL, core.SOURCE_MANUAL
    r.s._judge = lambda *a: None                             # the other conditions of this bare supervisor are no part of the case
    r.evaluate()
    assert not r.s.authorized and r.s.mode == core.FAULT_LATCHED and r.s.stop.codes[0] == POWER and not r.s.lease().grants_motion()


def test_without_a_record_of_an_event_nothing_is_begun(host):                      # noqa: F811
    """Controls: the monitor crashed healthy, and one whose critical state reached neither the disk nor the supervisor. The two leave the same (OD-INC5B3-01)."""
    r = crew(host)
    host.disk = "hanging"
    host.run(1.4, DEEP)
    assert host.m.last.policy_state == CRITICAL and not r.file()["critical"]
    r.crash("monitor")
    with host.io:
        host.io.notify_all()
    host.disk = "good"
    assert r.first_request(HOLD + 20.0) is None and not r.s.state.latches
    c5 = next(c for c in r.s.conditions(core.SOURCE_MANUAL, host.t) if c.cid == "C5")
    assert not c5.met, "and no motion"
    r.monitor()
    r.run(20.0, GOOD)
    assert r.requested == 0 and not host.m.last.history_established
    t = host.t
    r.run(1.6, DEEP)
    assert r.requested == 1 and host.t - t <= 1.7, "critical now, after an unknown history: at once"


def test_the_returning_monitor_speaks_of_the_same_event(host):                    # noqa: F811
    r = crew(host)
    r.until(CRITICAL, DEEP)
    r.crash("monitor")
    r.evaluate()
    r.s.save()
    event, since = critical_event(host.dir), r.s.state.critical_since
    r.run(4.0)
    r.monitor()
    r.run(4.0, GOOD)
    assert critical_event(host.dir) == event and r.s.state.critical_since == since and r.requested == 1 and host.m.last.policy_state == SHUTDOWN
    assert r.o.of("effects", r.ids[0]) == ORDER and len(r.ids) == 1, "a critical history that was not closed counts as requested, by the monitor (OD-INC5B2-03)"


def test_the_reader_goes_on_by_itself_and_no_evaluation_waits_for_it(tmp_path):
    """The disk hangs, fails and comes back while the supervisor runs. An evaluation takes the newest reading there is; the first one alone may wait, for LOOK."""
    gate, now, reads = threading.Event(), [pr.Reading(True)], [0]
    gate.set()

    def look():
        reads[0] += 1
        gate.wait(20.0)
        if isinstance(now[0], Exception):
            raise now[0]
        return now[0]
    a = Alone(tmp_path, power_record=pr.Reader(look, 0.02))
    LatchStore(tmp_path).save(State({}, 5))
    a.start()
    a.step()
    slowest = 0.0

    def spend(seconds, until=lambda: False):
        nonlocal slowest
        t0 = real_time.monotonic()
        while (t := real_time.monotonic()) - t0 < seconds and not until():
            a.t = round(a.t + 0.01, 6)
            a.s.step(a.t)
            slowest = max(slowest, real_time.monotonic() - t)
            real_time.sleep(0.005)
        return real_time.monotonic() - t0
    gate.clear()
    now[0] = pr.Reading(True, critical=True, critical_since=a.t, event="FLT-PWR-CRITICAL in x")
    hung = reads[0] + 1
    spend(0.3)
    a.s.request_stop("operator_gateway", "test", "", a.t)
    assert "FLT-OP-STOP" in a.s.state.latches and not a.s.lease().grants_motion() and reads[0] <= hung and POWER not in a.s.state.latches, "stop and lease go on"
    good, now[0] = now[0], RuntimeError("anything")
    gate.set()
    spend(0.1)
    assert POWER not in a.s.state.latches and a.s.power_record(0.0).problem.startswith("RuntimeError")
    now[0] = good
    assert spend(5.0, lambda: POWER in a.s.state.latches) < 2.0 and slowest < core.LOOK, "found without a request, a start or a wait"


# ------------------------------------------------------------------------------------ E: the monitor's own request
def explicit(host, delivered=False):                                               # noqa: F811
    """Both records are critical with a time; then the monitor records its request at 840 counts. Returns (crew, onset)."""
    r = crew(host)
    r.until(CRITICAL, DEEP, lost=False)
    r.run(0.4, DEEP)
    assert POWER in r.store().load()[0].latches and r.s.shutdown_id == 0 and r.s.state.critical_since is not None
    onset = r.onset()
    r.until(SHUTDOWN, EMPTY)
    if delivered:
        r.taken -= 1
    assert host.t < onset + HOLD - 30.0 and r.s.shutdown_id == 0
    return r, onset


@pytest.mark.parametrize("order", ["restarted, no monitor", "goes on, no monitor", "supervisor first", "monitor first"])
def test_h3_the_recorded_request_is_not_demoted_to_a_pending_hold(host, order):    # noqa: F811
    """8526503 requested at the end of the hold time, 56.9 s late, as its latch had a time."""
    r, onset = explicit(host)
    t = host.t
    r.crash("monitor")
    if order != "goes on, no monitor":
        r.crash("supervisor")
        r.monitor() if order == "monitor first" else None
        r.supervisor()
    assert r.evaluate(), "in the first evaluation"
    assert host.t == t < onset + HOLD - 30.0
    r.s.save()
    if order == "supervisor first":
        r.monitor()
    assert len(r.run(5.0, GOOD).ids) == 1 and r.o.of("effects", r.ids[0]) == ORDER


@pytest.mark.parametrize("first", ["status", "record"])
def test_both_ways_of_the_request_make_one(host, first):                           # noqa: F811
    r, _ = explicit(host, delivered=first == "status")
    if first == "status":
        r.s.on_power(host.m.last, host.t)
        number = r.s.shutdown_id
        r.evaluate()
    else:
        number = r.evaluate()
        r.s.on_power(host.m.last, host.t)
    assert number and r.s.shutdown_id == number and len(r.run(2.0, GOOD).ids) == 1 and r.o.calls == [(number, n) for n in ORDER]


def test_a_known_hold_without_the_request_runs_to_its_end(host):                   # noqa: F811
    """Control of E: critical in both records, no escalation. Neither the restart nor the file brings the request forward or delays it."""
    r = crew(host)
    r.until(CRITICAL, DEEP, lost=False)
    r.run(0.4, DEEP)
    onset = r.onset()
    r.crash("monitor", "supervisor")
    r.supervisor()
    assert r.evaluate() == 0 and r.first_request(HOLD) == pytest.approx(onset + HOLD, abs=0.1 + 1e-6)


@pytest.mark.parametrize("stale", ["healthy", "critical without the request", "critical, later", "missing", "damaged"])
@pytest.mark.parametrize("supervisor", ["goes on", "restarted", "restarted, its last writes lost"])
def test_no_later_or_lesser_file_demotes_the_request_or_moves_the_deadline(host, stale, supervisor):         # noqa: F811
    r = crew(host)
    files = {"healthy": (host.dir / ph.FILE).read_bytes()}
    r.until(CRITICAL, DEEP, lost=False)
    r.run(0.4, DEEP)
    onset, former = r.onset(), r.kept()
    files["critical without the request"] = (host.dir / ph.FILE).read_bytes()
    r.until(SHUTDOWN, EMPTY)
    r.crash("monitor")
    number = r.evaluate()
    r.s.save()
    r.coordinate(most=2)
    write(host.dir, shutdown=False, critical_since=onset + 7.0 + 20.0)
    files["critical, later"] = (host.dir / ph.FILE).read_bytes()
    files["damaged"] = files["healthy"].replace(b"false", b"true", 1)
    (host.dir / ph.FILE).unlink() if stale == "missing" else (host.dir / ph.FILE).write_bytes(files[stale])
    if supervisor != "goes on":
        r.crash("supervisor")
        r.put_back(former) if "lost" in supervisor else None
        r.supervisor()
    if "lost" in supervisor:                                 # nothing that is left has the request: the latch and its time hold, to the original deadline
        assert r.evaluate() == 0 and r.first_request(HOLD) == pytest.approx(onset + HOLD, abs=0.1 + 1e-6)
    r.coordinator()
    r.run(3.0)
    assert r.evaluate() == number and r.ids == [number] and r.o.of("effects", number) == ORDER


def test_the_earlier_of_two_times_counts(tmp_path):
    """Two records of one battery with different times, in either order. A second beginning, found by a monitor that had forgotten the first, extends nothing."""
    for latch, file, first in ((10.0, 4.0, 64.0), (4.0, 10.0, 64.0), (4.0, 4.004, 64.0)):
        d = tmp_path / f"{latch}-{file}"
        a = Alone(unresolved(d, since=latch - 20.0), t=0.0)  # `unresolved` writes at clock 0
        a.s.state.critical_since = latch
        ph.HistoryStore(d).write(ph.HistoryStore(d, lambda: 0.0, lambda: 7.0, lambda: "boot-1").body(ph.History("service-1", critical=True, critical_since=file), True))
        for k in range(300, 720):
            a.t = k * 0.1
            a.step()
        assert a.first == pytest.approx(first, abs=0.1 + 1e-6)


@pytest.mark.parametrize("when", ["before", "after"])
def test_a_service_ends_the_recorded_request_only_before_it_is_made(host, when):   # noqa: F811
    r, _ = explicit(host)
    r.crash("monitor")
    if when == "after":
        number = r.evaluate()
        r.s.save()
    else:
        r.crash("supervisor")
    event = critical_event(host.dir)
    host.service("service-2", resolves=event)
    if when == "before":
        r.supervisor()
    r.run(2.0)
    if when == "after":
        assert r.s.shutdown_id == number and r.s.mode == core.SHUTTING_DOWN and r.o.of("effects", number) == ORDER
        return
    assert r.requested == 0 and r.s.state.serviced()
    r.monitor()
    r.run(16.0, GOOD)
    assert r.requested == 0 and r.s.clear(GW, r.session(), [POWER], host.t)[0] == [POWER] and r.s.mode == core.MONITORING and not r.s.authorized


@pytest.mark.parametrize("what", ["healthy file", "another boundary", "rebound", "new monitor", "service of another event"])
def test_h3_nothing_but_a_service_after_the_event_retires_the_recorded_request(host, what):     # noqa: F811
    r, _ = explicit(host)
    r.crash("monitor", "supervisor")
    if what in ("rebound", "new monitor"):
        r.monitor()
        host.run(3.0, GOOD) if what == "rebound" else None
        r.taken = len(host.m.sent)
        r.crash("monitor")
    r.supervisor()
    assert r.evaluate() if what in ("rebound", "new monitor") else not r.s.shutdown_id
    number = r.evaluate()
    r.s.save()
    if what == "healthy file":
        write(host.dir, critical=False, shutdown=False, critical_since=None)
    elif what == "another boundary":
        host.service("service-2")
    elif what == "service of another event":
        host.service("service-2", resolves=f"{POWER}@1")
    r.s.step(host.t)
    assert number and r.s.shutdown_id == number and not r.s.state.serviced()
    assert r.s.clear(GW, "", [POWER], host.t)[0] == []


# ------------------------------------------------------------------------------------ F: one identity
@pytest.mark.parametrize("evidence", ["record", "status", "both"])
@pytest.mark.parametrize("crash", ["before the publication", "after the publication", "after the save"])
def test_h3_one_event_has_one_identity_whatever_the_supervisor_had_saved(host, crash, evidence):             # noqa: F811
    """The supervisor starts after the monitor has recorded its request, finds it, and dies around its first save. The coordinator finishes. Then two more supervisors, the first of
    which loses its save as well. `status`: the file cannot be read while the first ones run, and then it can: a disk that stood still for a while."""
    r = crew(host)
    r.crash("supervisor")
    former = r.kept()
    for _ in range(40):
        host.run(0.2, EMPTY)
    assert host.m.last.policy_state == SHUTDOWN and r.file()["shutdown"]
    status, record = host.m.last, (host.dir / ph.FILE).read_bytes()
    r.crash("monitor")

    def supervisor(hidden):
        (host.dir / ph.FILE).unlink(missing_ok=True)
        if not hidden:
            (host.dir / ph.FILE).write_bytes(record)
        host.t = round(host.t + 1.7, 6)
        r.supervisor()
        if evidence != "record":
            r.s.on_power(status, host.t)
        assert r.evaluate(), "requested in the first evaluation"
    supervisor(evidence == "status")
    if crash != "before the publication":
        r.coordinate()
    if crash == "after the save":
        r.s.save()
    r.crash("supervisor")
    if crash != "after the save":
        r.put_back(former)
    for lost in (True, False):
        r.coordinator()
        supervisor(evidence == "status" and lost and crash == "before the publication")
        kept = r.kept()
        r.coordinate()
        r.s.save()
        r.crash("supervisor")
        if lost and crash != "after the save":
            r.put_back(kept if POWER in kept else former)
    assert len(r.ids) == 1 and r.ids[0] > 0 and r.o.of("effects", r.ids[0]) == r.o.of("calls", r.ids[0]) == ORDER and len(r.o.calls) == 5
    assert (host.dir / ph.FILE).read_bytes() == record


def test_h3_a_supervisor_speaks_before_it_writes(host, monkeypatch):               # noqa: F811
    """Installed, the first publication follows the first evaluation. 8526503 wrote its record before that, when it was made: a disk that hung then kept the request from everybody."""
    r, _ = explicit(host)
    r.crash("monitor", "supervisor")
    monkeypatch.setattr(LatchStore, "save", lambda *a: pytest.fail("written before the first evaluation"))
    r.supervisor()
    assert r.evaluate() and r.s.mode == core.SHUTTING_DOWN and r.s.unsaved


@pytest.mark.parametrize("asked", range(1, 6))
def test_h3_the_identity_holds_while_supervisor_and_coordinator_both_die(host, asked):          # noqa: F811
    """The reply to each step in turn is lost with the coordinator, and the supervisor dies without its save. The step is asked again under the same identity and has one effect."""
    r = crew(host)
    former = r.kept()
    r.crash("supervisor")
    r.until(SHUTDOWN, EMPTY)
    r.crash("monitor")
    r.supervisor()
    r.evaluate()
    r.coordinate(most=asked)
    assert r.k is None and r.o.of("calls", r.ids[0]) == ORDER[:asked]
    for _ in range(2):
        r.crash("supervisor")
        r.put_back(former)
        host.t = round(host.t + 0.7, 6)
        r.supervisor()
        r.coordinator()
        r.evaluate()
        r.coordinate()
    assert len(r.ids) == 1 and r.o.of("effects", r.ids[0]) == ORDER and r.o.of("calls", r.ids[0]) == ORDER[:asked] + ORDER[asked - 1:]
    assert r.k.clean and sc.NOTICE in r.k.notice


def test_h3_the_battery_found_critical_again_after_both_records_were_lost_is_the_same(host):    # noqa: F811
    """Only the coordinator has it on record: the disk hung for the monitor, and the supervisor's save never landed. The battery is still low, and the next monitor finds it again. Nothing was
    serviced, so it is the same battery event, and its shutdown has been carried out."""
    r = crew(host)
    former = r.kept()
    healthy = (host.dir / ph.FILE).read_bytes()
    host.disk = "hanging"
    for _ in range(40):
        host.run(0.2, EMPTY)
    r.s.on_power(host.m.last, host.t)
    with host.io:
        host.disk = "good"
    r.coordinate()
    assert r.o.of("effects", r.ids[0]) == ORDER and r.p.path.exists()
    r.crash("monitor", "supervisor", "coordinator")
    r.put_back(former)
    (host.dir / ph.FILE).write_bytes(healthy)
    r.monitor()
    r.supervisor()
    r.coordinator()
    r.run(12.0, EMPTY)
    assert host.m.last.policy_state == SHUTDOWN and r.s.shutdown_id == r.ids[0] and len(r.ids) == 1 and len(r.o.calls) == 5


@pytest.mark.parametrize("recorded", ["by the supervisor", "never by the supervisor"])
@pytest.mark.parametrize("history", ["whole", "found open", "lost after the service"])
def test_every_later_event_is_carried_out(host, recorded, history):                # noqa: F811
    """Three events on one start of the host, each with a service before the next: three identities, five effects each. The service names the event where the supervisor has it on
    record; where it never had, only the boundary is new. The file may lose its boundary, or be lost altogether, between the service and the next event."""
    r = crew(host)
    for n in range(3):
        former = r.kept()
        r.crash("supervisor")
        r.until(SHUTDOWN, EMPTY)
        r.crash("monitor")
        r.supervisor()
        r.evaluate()
        if recorded == "by the supervisor":
            r.s.save()
        r.coordinate()
        assert len(r.ids) == n + 1 and r.o.of("effects", r.ids[n]) == ORDER
        event = critical_event(host.dir) if recorded == "by the supervisor" else ""
        r.crash("supervisor")
        if not event:
            r.put_back(former)
        host.service(f"service-{n + 2}", resolves=event)
        if history == "found open":
            r.monitor()
            r.crash("monitor")
        elif history == "lost after the service":
            if event:
                r.supervisor()                               # it has seen the service; otherwise the duty would go on
                r.evaluate()
                r.s.save()
                r.crash("supervisor")
            (host.dir / ph.FILE).unlink()
        r.monitor()
        r.supervisor()
        r.coordinator()
        r.run(16.0, GOOD)
        assert len(r.ids) == n + 1 and len(r.o.calls) == 5 * (n + 1), "the service ended the duty"
    assert len(set(r.ids)) == 3 and len(r.o.effects) == len(r.o.calls) == 15


def test_a_superseded_record_that_turns_up_again_begins_nothing(host):            # noqa: F811
    """A write of the former monitor lands after the service and after the operator's clear. Also a supervisor that is started later knows that this event is over; and a battery that a
    monitor reports critical now is another event, whatever that monitor calls it."""
    r, _ = explicit(host)
    r.crash("monitor", "supervisor")
    old = (host.dir / ph.FILE).read_bytes()
    host.service("service-2", resolves=critical_event(host.dir))
    r.supervisor()
    r.monitor()
    r.run(16.0, GOOD)
    assert r.s.clear(GW, r.session(), [POWER], host.t)[0] == [POWER]
    over = r.s.state.critical_over
    r.crash("monitor")
    (host.dir / ph.FILE).write_bytes(old)
    assert r.first_request(5.0) is None and not r.s.state.latches
    r.crash("supervisor")
    r.supervisor()
    assert r.first_request(HOLD + 5.0) is None and not r.s.state.latches and r.s.state.critical_over == over
    r.monitor()                                              # it loads the old record and says SHUTDOWN_REQUESTED
    assert host.m.last.critical_event == over
    r.run(1.0, GOOD)
    assert r.s.shutdown_id not in (0, pr.request_number(over, host.boot)), "requested, and not under the name that counts as done"


def test_an_operator_request_and_another_start_of_the_host_are_other_shutdowns(host):           # noqa: F811
    r = crew(host)
    assert r.s.request_shutdown(GW, r.session(), "click", "end of work", host.t)[0]
    r.s.save()
    r.coordinate()
    operator = r.ids[0]
    r.until(CRITICAL, DEEP)
    assert r.evaluate() == operator, "one that is in force stays"
    r.crash("monitor", "supervisor")
    for f in host.dir.glob(LATCHES):
        f.unlink()
    LatchStore(host.dir).save(State({}, 5))
    r.supervisor()
    r.first_request(HOLD)
    r.coordinate()
    battery = r.s.shutdown_id
    r.s.save()
    r.crash("supervisor")
    host.boot = "start-2"
    r.supervisor()
    r.coordinator()
    again = r.evaluate()
    r.coordinate()
    assert len({operator, battery, again}) == 3 and 0 not in (operator, battery, again)
    assert all(r.o.of("effects", n) == ORDER for n in (operator, battery, again))


# ------------------------------------------------------------------------------------ records of 8526503 and earlier
def test_a_record_of_format_4_keeps_its_event_its_number_and_its_request(tmp_path):
    """The number must be the one that 8526503 has given: it may have been published and carried out."""
    f = unresolved(tmp_path) / la.FILE

    def as_format_4(**more):
        body = {k: v for k, v in json.loads(f.read_text()).items() if k not in ("critical_event", "critical_over", "sha256")}
        body.update(format="billiebot.safety_latches/4", **more)
        f.write_text(json.dumps({**body, "sha256": hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}))
    as_format_4()
    former = int.from_bytes(hashlib.sha256(f"{POWER}@1|boot-1".encode()).digest()[:8], "big") >> 1
    ph.HistoryStore(tmp_path).save(ph.History("service-1", critical=True, shutdown=True), True)
    a = Alone(tmp_path)
    assert a.s.state.latches and not a.s.log and a.step() == former and a.s.state.critical_event == ""
    assert json.loads(f.read_text())["format"] == la.FORMAT
    a.start()
    assert a.step() == former
    as_format_4(shutdown_number=7, shutdown_reason="counted")
    a.start()
    assert a.step() == 7
    f.write_text(f.read_text().replace("latches/5", "latches/6"))
    assert "not trusted" in LatchStore(tmp_path).load()[1]


def test_an_upgrade_that_is_cut_off_leaves_the_former_record(tmp_path, monkeypatch):
    """The first write in the new format fails, or lands without its witness. The latch and its event stay in both cases."""
    d = unresolved(tmp_path, since=0.0)
    before = (d / la.FILE).read_bytes()
    real = la._replace
    for broken in (la.FILE, la.WITNESS):
        monkeypatch.setattr(la, "_replace", lambda path, doc: (_ for _ in ()).throw(OSError(5, "the test")) if path.name == broken else real(path, doc))
        store = LatchStore(d)
        state, problem = store.load()
        state.critical_over = "x"
        with pytest.raises(la.StoreError):
            store.save(state)
        assert ((d / la.FILE).read_bytes() == before) is (broken == la.FILE)
        monkeypatch.setattr(la, "_replace", real)
        again, problem = LatchStore(d).load()
        assert not problem and critical_event(d) == again.battery_latch() == f"{POWER}@1"


@pytest.mark.parametrize("fmt", ["billiebot.power_history/2", "billiebot.power_history/3"])
def test_an_older_history_gives_every_reader_the_same_name(host, fmt):             # noqa: F811
    """The supervisor reads the old file, the monitor writes it on in the new format, and the name is the same before and after, through a file that is found open."""
    f = host.dir / ph.FILE
    body = {k: v for k, v in json.loads(f.read_text()).items() if k not in ("interval", "sha256", *(["resolves"] if fmt[-1] == "2" else []))}
    body.update(format=fmt, critical=True, open=True, critical_since=5.0)
    f.write_text(json.dumps({**body, "sha256": pr.digest(body)}))

    def reads():
        return pr.read(f, lambda: host.t, lambda: host.t + 7.0, lambda: host.boot)
    name = reads().event
    assert name
    for end in (host.crash, host.stop, host.crash):
        host.start()
        assert host.run(1.0, GOOD).critical_event == name == reads().event and json.loads(f.read_text())["format"] == pr.FORMAT
        end()


def test_the_interval_outlives_its_boundary_and_a_lost_file_begins_another(host):  # noqa: F811
    names = []
    for damage in (None, None, "missing", None, "damaged", None):
        f = host.dir / ph.FILE
        if damage == "missing":
            f.unlink()
        elif damage:
            f.write_text(f.read_text().replace("false", "true", 1))
        host.start()
        host.run(0.4, GOOD)
        names.append(json.loads(f.read_text())["interval"])
        host.crash()
    a, b, c = names[0], names[2], names[4]
    assert names == [a, a, b, b, c, c] and len({a, b, c}) == 3
    host.service("service-1")                                # the same name of a boundary by the service after another event
    host.service("service-1", resolves=f"{POWER}@1")
    assert json.loads(f.read_text())["interval"] not in names


def test_a_supervisor_without_a_configuration_looks_on(tmp_path):
    """It reads a healthy record at its start. The critical one that appears later is requested in that cycle, also when only the word of a node had latched the code before."""
    LatchStore(tmp_path).save(State({}, 5))
    r = Inhibited(tmp_path, "FLT-CFG", "text", "no snapshot", 7)
    r.latch(POWER, "text", "some_node: test", 8)
    late = pr.Reading(True, critical=True, critical_since=1.0, event="FLT-PWR-CRITICAL in a")
    for reading in (None, pr.Reading(problem="x"), pr.Reading(True)):
        r.critical_duty(reading)
        assert not r.state.shutdown_reason
    r.critical_duty(late)
    number = r.state.shutdown_number
    assert r.state.shutdown_reason and number == pr.request_number(late.event, r.store.host_start()) if r.store.host_start() else number
    for reading in (pr.Reading(True), None, replace(late, shutdown=True)):
        r.critical_duty(reading)
        assert r.state.shutdown_number == number
    assert r.save() and LatchStore(tmp_path).load()[0].critical_event == late.event


def test_a_time_that_was_lost_is_not_replaced_by_a_later_one(tmp_path):
    """The latch has no time any more. The file has one for the same battery, but its monitor may have found it for the second time: requested at once, as before."""
    d = unresolved(tmp_path)
    ph.HistoryStore(d).write(ph.HistoryStore(d, lambda: 0.0, lambda: 7.0, lambda: "boot-1").body(ph.History("service-1", critical=True, critical_since=-1.0), True))
    a = Alone(d)
    assert a.step() and a.first == 0.0 and a.s.state.critical_since is None


def test_statuses_that_were_lost_for_a_while_cost_no_deadline(host):               # noqa: F811
    """The transition and 3 s of statuses are lost, then they come again, and then the monitor dies. The record has dated the event meanwhile."""
    r = crew(host)
    r.until(CRITICAL, DEEP)
    onset = r.onset()
    for _ in range(15):
        host.run(0.2, DEEP)
        r.taken = len(host.m.sent)
        r.evaluate()
    r.run(0.4, DEEP)
    r.crash("monitor")
    assert r.first_request(HOLD + 5.0) == pytest.approx(onset + HOLD, abs=0.1 + 1e-6)
