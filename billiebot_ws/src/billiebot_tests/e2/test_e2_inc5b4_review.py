"""E2: one shutdown for one critical battery, whichever record of it survives, through the installed processes (INC-5B4; INC5-F04-D, -E, -F; #44).

`h3_*` failed with the installed code of 8526503. The monitor is stopped from outside between the flush of its record and the message about it (e2/host_faults: hold_power), the save
of the supervisor hangs in the storage (disk). A trial in which the instant was not met shows nothing and fails as invalid. Every session, record, threshold, date and boundary is synthetic;
the owners of the shutdown steps are substitutes with a ledger, and nothing is shut down. `records/` has the files at each instant, `timeline.json` the times and identities."""

from __future__ import annotations

import json
import time

import pytest

from billiebot_safety.latches import LatchStore, State
from billiebot_tests.e2_harness import battery
from billiebot_tests.e2_harness.chain import MANUAL, stamp_s
from billiebot_tests.e2_harness.drivers import HostFaults
from billiebot_tests.e2_harness.processes import wait_for
from test_e2_battery_chain import ORDER, owners, shutdown                       # noqa: F401  (fixture)
from test_e2_inc5b2_review import revoked
from test_e2_inc5b3_review import HOLD, P, S, records, restart
from test_e2_inc5b_review import CRITICAL, POWER, chain, ended, normal           # noqa: F401  (fixture)

FOUND = 1.0                                                  # [s] from a record on the disk to the published decision: a look every 0.25 s, an evaluation every 0.1 s, and the machine
SERVICE = "e2-battery-service-2"


class Timeline:
    """What happened when, for the judgement and for the auditor: system time [s], instant, details."""

    made: list = []

    def __init__(self, c):
        self.c, self.rows = c, []
        self.made.append(self)

    def add(self, what: str, t: float | None = None, **more) -> float:
        t = time.time() if t is None else t
        self.rows.append({"t": t, "what": what, "monotonic": time.monotonic(), "since_start": time.clock_gettime(time.CLOCK_BOOTTIME), "noted": time.time(), **more})
        self.rows.sort(key=lambda r: r["t"])
        (self.c.run_dir / "timeline.json").write_text(json.dumps(self.rows, indent=1))
        return t

    def files(self, name: str) -> dict:
        """The files of all processes, with those of the witness and of unfinished writes."""
        got = records(self.c, name)
        there = sorted(f.name for f in self.c.state_dir.iterdir())
        w = self.c.state_dir / "safety_latches.revision"
        self.add("records", name=name, present=there, witness=w.read_text() if w.is_file() else None, files={k: v for k, v in got.items()})
        return got


@pytest.fixture(autouse=True)
def traces():
    """What the processes published, also of a test that fails: chain.json is written at the end of one that passes."""
    Timeline.made.clear()
    yield
    for x in Timeline.made:
        seen = x.c.up.seen
        (x.c.run_dir / "trace.json").write_text(json.dumps({
            "requests": [[stamp_s(m.header), m.instance_id, m.shutdown_request, m.shutdown_reason, m.system_mode] for _, m in seen["/safety/status"]],
            "latches": [[stamp_s(m.header), m.instance_id, sorted(f.code for f in m.latched_faults), m.latch_record_current] for _, m in seen["/safety/status"]],
            "shutdown": [[stamp_s(m.header), m.instance_id, m.shutdown_request, m.phase, m.records_flushed, m.clean_marker_written, m.operator_notified, list(m.failures)]
                         for _, m in seen["/safety/shutdown_status"]],
            "power": [[m.status_stamp.sec + m.status_stamp.nanosec * 1e-9, m.instance_id, m.policy_state, m.critical_latched, m.history_established, m.validity, m.status_sequence,
                       getattr(m, "critical_event", None)] for _, m in seen[POWER]]}))


def held(c, host, line, policy: int) -> dict:
    """The monitor stands between record and message. Nobody has heard of this policy state, and it is on the disk: otherwise the trial is invalid."""
    rows = wait_for(lambda: [x for x in host.log() if x.get("fault") == "hold_power"], 15.0, "INVALID TRIAL: the monitor in front of the message", 0.005)
    x = rows[0]
    line.add("record flushed", x["flushed_at"], instance=x["instance"], pid=x["pid"], file=x["file"])
    line.add("message withheld", x["t"], instance=x["instance"], sequence=x["sequence"], policy=x["policy"], measured=x["measured"], held_monotonic=x["monotonic"])
    unheard(c, policy)
    return x


def unheard(c, policy: int) -> None:
    heard = [m for _, m in c.up.seen[POWER]]
    assert heard and all(m.policy_state < policy for m in heard), "INVALID TRIAL: the status with this policy state was received"


def onset(file: dict) -> float:
    """The beginning of the critical state in the record of the monitor, as system time."""
    return time.time() - (time.clock_gettime(time.CLOCK_BOOTTIME) - file["critical_since"])


def requested(c, line, after: float, timeout_s: float, instance: str = "") -> tuple[float, object]:
    t, s = c.until(lambda s: s.shutdown_request and instance in ("", s.instance_id), timeout_s, "the request", after=after)
    line.add("request published", t, instance=s.instance_id, epoch=s.epoch, request=s.shutdown_request, reason=s.shutdown_reason)
    at, _ = c.until(lambda m: m.shutdown_request == s.shutdown_request, 5.0, "the coordinator with the request", "/safety/shutdown_status")
    line.add("request received by the coordinator", at, request=s.shutdown_request)
    return t, s


def ledger(o, number: int) -> tuple[list[str], list[str]]:
    return tuple([x["owner"] for x in rows if x["request"] == number] for rows in (o.calls, o.effects))


# --------------------------------------------------------------------------------- D
def test_h3_the_last_record_of_a_monitor_that_dies_unheard_is_found(chain, owners, run_dir, evidence):              # noqa: F811
    """Manual motion. The battery becomes critical, the monitor has flushed that and dies before its message. The supervisor, which has read a healthy record and goes on, finds this one: it
    ends the motion, latches, and requests the shutdown 60 s after the original beginning, with no message of the monitor and no restart. 8526503 never did."""
    o, host = owners(), HostFaults(run_dir, "battery")
    c = chain(battery_chain=True, coordinator=True, env={"battery_monitor": host.env}, sensor_faults=[battery.level(9.55, 1)])
    line = Timeline(c)
    normal(c)
    c.drive(MANUAL)
    line.files("0-healthy")
    supervisor = c.status().instance_id
    host.hold_power(P.POLICY_CRITICAL, c.state_dir / "power_history.json")
    line.add("battery critical at the converter", c.signal_sensor())
    x = held(c, host, line, P.POLICY_CRITICAL)
    c.forbid(x["flushed_at"] + FOUND + 0.30)
    killed = line.add("monitor killed", c.kill("battery_monitor"))
    began = line.add("original beginning, from the record", onset(x["file"]))
    line.files("1-monitor-dead")
    latched, s = c.until(lambda s: CRITICAL in {f.code for f in s.latched_faults}, 5.0, "the latch, from the record alone", after=x["flushed_at"])
    line.add("latch published", latched, instance=s.instance_id)
    assert latched - x["flushed_at"] <= FOUND and s.shutdown_request == 0 and s.system_mode == S.MODE_FAULT_LATCHED and s.active_source.value == 0
    e = ended(c, x["flushed_at"]).stop_evidence
    assert CRITICAL in e.cause_codes and not c.request(MANUAL).accepted
    c.until(lambda s: s.latch_record_current, 3.0, "the latch on record", after=latched)
    assert line.files("2-latched")["safety_latches"]["shutdown_reason"] == ""
    at, s = requested(c, line, killed, HOLD + 10.0)
    done = shutdown(c)
    unheard(c, P.POLICY_CRITICAL)
    assert s.instance_id == supervisor and abs(at - began - HOLD) < 0.5, at - began
    calls, effects = ledger(o, s.shutdown_request)
    assert calls == effects == ORDER and len(o.calls) == 5 and done.clean_marker_written and "The battery bus remains energized" in done.notice
    line.files("3-requested")
    evidence.set(flush_to_kill_s=round(killed - x["flushed_at"], 4), flush_to_latch_s=round(latched - x["flushed_at"], 4), onset_to_request_s=round(at - began, 4),
                 motion_ended_after_flush_s=round(revoked(c.status()) - x["flushed_at"], 4), request=s.shutdown_request)
    c.finish()


def test_h3_a_healthy_end_begins_nothing_and_a_late_record_is_requested_at_once(chain, owners, evidence):            # noqa: F811
    """The monitor crashes healthy: nothing follows, but no motion either. Then a write of it lands after all: critical, with a time on another start of the host, so nobody can tell how
    long ago. The same supervisor requests at once. 8526503 had looked at the file for the last time."""
    o = owners()
    c = chain(battery_chain=True, coordinator=True)
    line = Timeline(c)
    normal(c)
    supervisor = c.status().instance_id
    line.files("0-healthy")
    killed = line.add("monitor killed", c.kill("battery_monitor"))
    time.sleep(6.0)
    assert not c.latched() and {m.shutdown_request for _, m in c.up.seen["/safety/status"]} == {0} and o.calls == []
    c5 = c.condition("C5")
    assert c5.state == c5.STATE_NOT_SATISFIED and not c.request(MANUAL).accepted
    battery.write_history(c.state_dir, critical=True)
    landed = line.add("record flushed", file=json.loads((c.state_dir / "power_history.json").read_text()))
    at, s = requested(c, line, killed, 10.0)
    assert 0.0 <= at - landed <= FOUND and s.instance_id == supervisor and CRITICAL in {f.code for f in s.latched_faults} and "how long is not known" in s.shutdown_reason
    shutdown(c)
    assert ledger(o, s.shutdown_request) == (ORDER, ORDER)
    line.files("1-requested")
    evidence.set(landed_to_request_s=round(at - landed, 4), healthy_seconds_without_effect=6.0)
    c.finish()


# --------------------------------------------------------------------------------- E
@pytest.mark.parametrize("supervisor", ["goes on", "restarted"])
def test_h3_the_recorded_request_outweighs_an_older_time(chain, owners, run_dir, evidence, supervisor):             # noqa: F811
    """Both records are critical with a time. The battery falls further, the monitor has flushed its own request for the shutdown and dies before its message. No monitor returns. The first
    evaluation with that record requests; 8526503 waited for the end of the 60 s."""
    o, host = owners(), HostFaults(run_dir, "battery")
    c = chain(battery_chain=True, coordinator=True, env={"battery_monitor": host.env}, sensor_faults=[battery.level(9.2, 2), battery.level(9.55, 1)])
    line = Timeline(c)
    normal(c)
    at = line.add("battery critical at the converter", c.signal_sensor())
    c.until(lambda s: CRITICAL in {f.code for f in s.latched_faults} and s.latch_record_current, 8.0, "the latch on record", after=at)
    both = line.files("0-both-critical")
    assert both["power_history"]["critical"] and not both["power_history"]["shutdown"] and both["safety_latches"]["critical_since"] is not None and not both["safety_latches"]["shutdown_reason"]
    began = line.add("original beginning, from the record", onset(both["power_history"]))
    old = c.status().instance_id
    if supervisor == "restarted":
        line.add("supervisor killed", c.kill("supervisor"))
    host.hold_power(P.POLICY_SHUTDOWN_REQUESTED, c.state_dir / "power_history.json")
    line.add("battery at the shutdown threshold", c.signal_sensor())
    x = held(c, host, line, P.POLICY_SHUTDOWN_REQUESTED)
    line.add("monitor killed", c.kill("battery_monitor"))
    if supervisor == "restarted":
        files = line.files("1-monitor-dead")
        assert files["power_history"]["shutdown"] and files["safety_latches"] == both["safety_latches"], "INVALID TRIAL: the records are not those of the case"
        since = line.add("supervisor started")
        c.start("supervisor")
        first_at, first = c.until(lambda s: s.instance_id != old, 30.0, "the restarted supervisor", after=since)
        line.add("first status", first_at, instance=first.instance_id, request=first.shutdown_request)
        assert first.shutdown_request and first.system_mode == S.MODE_SHUTTING_DOWN, "in the first evaluation"
    t, s = requested(c, line, x["flushed_at"], 10.0)
    unheard(c, P.POLICY_SHUTDOWN_REQUESTED)
    assert t < began + HOLD - 5.0 and (supervisor == "restarted" or t - x["flushed_at"] <= FOUND) and "on the record of the battery monitor" in s.shutdown_reason
    shutdown(c)
    assert ledger(o, s.shutdown_request) == (ORDER, ORDER) and {m.shutdown_request for _, m in c.up.seen["/safety/status"]} == {0, s.shutdown_request}
    line.files("2-requested")
    evidence.set(flush_to_request_s=round(t - x["flushed_at"], 4), before_the_deadline_s=round(began + HOLD - t, 3), request=s.shutdown_request)
    c.finish()


# --------------------------------------------------------------------------------- F
@pytest.mark.parametrize("save", ["hangs", "lands"])
def test_h3_a_request_that_was_never_saved_keeps_its_identity(chain, owners, run_dir, evidence, save):              # noqa: F811
    """The monitor has flushed its request and dies. The supervisor starts, finds it and publishes; its save hangs, and it is killed; three times so. The coordinator is killed as well, with the
    answer to the notice lost. Every process speaks of one shutdown, and each step has one effect. Then a service that names the event, and a battery that is critical once more: another
    shutdown. 8526503 gave each supervisor another identity, and all steps were done again. `lands`: the control, which it passed up to the service."""
    o, host, storage = owners(), HostFaults(run_dir, "battery"), HostFaults(run_dir, "supervisor")
    c = chain(battery_chain=True, coordinator=True, wait=False, absent=("supervisor",), env={"battery_monitor": host.env, "supervisor": storage.env}, sensor_faults=[battery.level(9.2, 1)])
    line, latches = Timeline(c), c.state_dir / "safety_latches.json"
    LatchStore(c.state_dir).save(State({}, 5))

    def unsaved():
        r = json.loads(latches.read_text())
        assert not r["latches"] and not r["shutdown_reason"] and not r["shutdown_number"], "INVALID TRIAL: a save of the supervisor with the event landed"
    normal(c)
    host.hold_power(P.POLICY_SHUTDOWN_REQUESTED, c.state_dir / "power_history.json")
    c.up.silent.add("mission")
    line.add("battery at the shutdown threshold", c.signal_sensor())
    held(c, host, line, P.POLICY_SHUTDOWN_REQUESTED)
    line.add("monitor killed", c.kill("battery_monitor"))
    line.files("0-monitor-dead")
    if save == "hangs":
        storage.disk(1000.0, request=True)
    notice = o.hold("notify_operator", "after")
    line.add("supervisor started")
    c.start("supervisor")
    _, s = requested(c, line, 0.0, 30.0)
    number = s.shutdown_request
    wait_for(lambda: [x for x in o.effects if x["owner"] == "notify_operator"], 15.0, "the notice", 0.002)
    line.add("coordinator killed, answer to the notice lost", c.kill("shutdown_coordinator"))
    c.start("shutdown_coordinator")
    since = time.time()
    shutdown(c, since)
    notice.set()

    def next_supervisor(name: str):
        """Killed and started again; then what everyone said and did so far."""
        line.files(name)
        old, t = c.status().instance_id, line.add("supervisor killed", restart(c, "supervisor"))
        requested(c, line, t, 30.0, c.until(lambda s: s.instance_id != old, 30.0, "the next supervisor", after=t)[1].instance_id)
        time.sleep(1.5)                                      # for the owners, if they are asked once more
        numbers = {m.shutdown_request for _, m in c.up.seen["/safety/status"]}
        evidence.set(requests=json.dumps(sorted(numbers)), calls=json.dumps([x["owner"] for x in o.calls]), effects=json.dumps([x["owner"] for x in o.effects]), answers=len(o.answered))
        assert numbers == {number}, f"one battery, one shutdown: {numbers}, {len(o.calls)} calls, {len(o.effects)} effects"
        assert ledger(o, number) == ([*ORDER[:3], *ORDER[2:]], ORDER) and len(o.effects) == 5 and len(o.calls) == 6
        return t
    if save == "hangs":
        unsaved()
        next_supervisor("1-supervisor-unsaved")
        unsaved()
        storage.disk(1000.0)                                 # nothing at all can be written, from its start
        next_supervisor("2-supervisor-unsaved")
        unsaved()
        storage.disk()
    t = next_supervisor("3-before-the-last-supervisor")
    c.until(lambda s: s.latch_record_current and s.shutdown_request, 5.0, "a saved record", after=t)
    line.files("4-saved")
    if save == "lands":
        c.finish()
        return
    event = battery.critical_event(c.state_dir)
    battery.write_history(c.state_dir, SERVICE, resolves=event)
    t = line.add("verified service", boundary=SERVICE, resolves=event)
    (host.control / "hold_power").unlink()
    c.start("battery_monitor")
    _, later = c.until(lambda s: s.shutdown_request not in (0, number), 30.0, "the shutdown for the next battery", after=t)
    line.add("request published", instance=later.instance_id, epoch=later.epoch, request=later.shutdown_request, reason=later.shutdown_reason)
    c.until(lambda m: m.phase == m.PHASE_ENDED and m.shutdown_request == later.shutdown_request, 30.0, "its end", "/safety/shutdown_status", t)
    assert ledger(o, later.shutdown_request) == (ORDER, ORDER) and ledger(o, number)[1] == ORDER and len(o.effects) == 10
    line.files("5-next-battery")
    c.finish()
