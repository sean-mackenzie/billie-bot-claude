"""E2: the shutdown after restarts (INC5-F04) and the short interval of INC5-F05 through the installed processes (INC-5B3; #44, #90, #91).

`h2_*` failed with the installed code of 7bafce4. Every session, record, threshold, date and boundary is synthetic (e2_harness); the owners of the shutdown steps are substitutes
with a ledger (e2_harness/owners.py), and nothing is shut down. What each process had on record at a crash is copied to `records/` of the run."""

from __future__ import annotations

import json
import os
import shutil
import time

from billiebot_interfaces.msg import PowerStatus, SafetyStatus
from billiebot_safety.latches import Latch, LatchStore, State
from billiebot_tests.e2_harness import battery
from billiebot_tests.e2_harness.chain import MANUAL, NAVIGATION, stamp_s
from billiebot_tests.e2_harness.drivers import HostFaults
from billiebot_tests.e2_harness.processes import wait_for
from test_e2_battery_chain import ORDER, owners, shutdown                       # noqa: F401  (fixture)
from test_e2_inc5b2_review import INVALID, ROLE, revoked
from test_e2_inc5b_review import CRITICAL, POWER, chain, ended, normal           # noqa: F401  (fixture)

P, S = PowerStatus, SafetyStatus
HOLD = 60.0                                                  # [s] power.policy.shutdown_hold_time of the synthetic configuration


# --------------------------------------------------------------------------------- F05: within two evaluation periods
def test_h2_a_role_that_fails_within_two_periods_of_the_end_is_not_its_cause(chain, run_dir, evidence):          # noqa: F811
    """The battery reading becomes impossible under a mission: class B. The Sensor Nano driver then publishes its status, with records taken after the end, and 0.12 s after the end it finds
    a failed role, inside the 0.2 s in which 7bafce4 called every failure a cause. The role latches at once; the account of the mission stays. A trial in which the scheduling moved the
    failure out of that interval, or the record in front of the end, shows nothing: it is recorded as invalid and made again. The control with a device that was lost before the end is
    test_e2_battery_chain.py::test_a_lost_device_is_class_a_although_its_battery_goes_first."""
    host = HostFaults(run_dir, "sensor", watch_role=True)
    c = chain(battery_chain=True, env={"sensor_nano_driver": host.env},
              sensor_faults=[{"fault": "adc_out_of_range", "trigger": {"at_signal": n}, "clear": {"duration_us": 2_000_000}} for n in (1, 2, 3)])
    trials = []
    for _ in range(3):
        normal(c, after=time.time() - 0.5)
        c.drive(NAVIGATION)
        at = c.signal_sensor()
        s = ended(c, at)
        end = revoked(s)
        c.forbid(end + 0.30)
        host.role(end + 0.05, end + 0.12)
        e = s.stop_evidence
        first = (list(e.cause_codes), e.loss_class, e.required_outcome.value, e.cancellation_request)
        latched, _ = c.until(lambda s: ROLE in {f.code for f in s.latched_faults}, 3.0, "the latch of the failed role", after=at)
        statuses = [(stamp_s(m.header), m) for _, m in c.up.seen["/sensor_nano/status"] if stamp_s(m.header) > end]
        healthy = [(t, max(t - x.age for x in m.streams if x.age >= 0.0), m.status_sequence) for t, m in statuses
                   if m.role_verification.value == m.role_verification.VERIFIED and m.link_state == m.LINK_STREAMING]
        failed = next((t, m.status_sequence) for t, m in statuses if m.role_verification.value == m.role_verification.FAILED)
        between = [x for x in healthy if x[2] < failed[1] and x[1] > end]
        trials.append({"valid": bool(between) and latched - end <= 0.2, "end": end, "statuses_after_end_s": [(round(t - end, 4), round(d - end, 4), q) for t, d, q in healthy],
                       "failed_status_after_end_s": (round(failed[0] - end, 4), failed[1]), "latch_published_after_end_s": round(latched - end, 4), "first": first})
        if trials[-1]["valid"]:
            break
        c.running["sensor_nano_driver"].stop()
        c.start("sensor_nano_driver")
        normal(c, after=time.time() + 1.0)
        c.clear()
        c.new_mission()
        c.settle()
    evidence.set(trials=json.dumps(trials))
    assert trials[-1]["valid"], f"no valid trial: {trials}"
    time.sleep(1.5)
    after = [m.stop_evidence for q, m in c.up.seen["/safety/status"] if q >= latched]
    want = ([INVALID], S().stop_evidence.CLASS_B_CONDITION, e.required_outcome.ABORTED_SYSTEM_FAILURE)
    evidence.set(outcomes=json.dumps(sorted({x.required_outcome.value for x in after})), codes=json.dumps(sorted({",".join(x.cause_codes) for x in after})))
    assert first[:3] == want and first[3]
    assert {(tuple(x.cause_codes), x.loss_class, x.required_outcome.value, x.cancellation_request, stamp_s(type("H", (), {"stamp": x.revoked_at})) - end < 0.002) for x in after} \
        == {((INVALID,), *want[1:], first[3], True)}
    assert c.status().system_mode == S.MODE_FAULT_LATCHED and not c.request(NAVIGATION).accepted
    c.finish()


# --------------------------------------------------------------------------------- F04: the shutdown and the crashes
def records(c, name: str) -> dict:
    """What the processes have on record now; a copy stays in the evidence. A rename may leave a gap on the shared directory of a container on macOS."""
    to = c.run_dir / "records" / name
    to.mkdir(parents=True)
    for f in c.state_dir.glob("*.json"):
        if f.is_file():
            shutil.copy(f, to)
    return {f.stem: json.loads(f.read_text()) for f in to.iterdir()}


def logged(c, text: str, after: float = 0.0) -> float:
    """System time of the first decision of a supervisor with this text. Its log reaches this process later than its status may."""
    def found():
        return [t for t, r in c.decisions("supervisor") if text in r["decision"] and t >= after]
    wait_for(found, 5.0, f"the logged decision {text!r}", 0.05)
    return min(found())


def restart(c, name: str) -> float:
    c.kill(name)
    t = time.time()
    c.start(name)
    return t


def test_h2_a_critical_battery_of_unknown_age_is_requested_in_the_first_evaluation(chain, owners, evidence):        # noqa: F811
    """The record of a former supervisor has the latch of a critical battery and no time. There is no monitor, and its file cannot even be opened: it hangs. 7bafce4 waited 10 s for a monitor
    and began anew with every restart. The first status of the installed supervisor has the request; it stays the same through two crashes, and through a monitor that then finds an older
    healthy file and says NORMAL."""
    o = owners()
    c = chain(battery_chain=True, coordinator=True, wait=False, absent=("supervisor", "battery_monitor"))
    healthy = (c.state_dir / "power_history.json").read_bytes()
    LatchStore(c.state_dir).save(State({CRITICAL: Latch(CRITICAL, 1, "battery state critical", "policy state 3")}, 5))
    (c.state_dir / "power_history.json").unlink()
    os.mkfifo(c.state_dir / "power_history.json")
    records(c, "0-before")
    c.until(lambda m: m.phase == m.PHASE_NONE, 30.0, "the coordinator", "/safety/shutdown_status")
    c.start("supervisor")
    published, first = c.until(lambda s: True, 30.0, "the first status")
    requested, s = c.until(lambda s: s.shutdown_request, 5.0, "the request")
    number = s.shutdown_request
    begun, _ = c.until(lambda m: m.shutdown_request == number, 5.0, "the coordinator with the request", "/safety/shutdown_status")
    c.clock.append(time.time() - time.monotonic())
    decided = logged(c, "shutdown requested")
    evidence.set(first_status_after_decision_s=round(published - decided, 4), request_published_after_decision_s=round(requested - decided, 4),
                 coordinator_after_decision_s=round(begun - decided, 4), statuses_without_the_request=len([1 for t, m in c.up.seen["/safety/status"] if not m.shutdown_request]))
    assert first.shutdown_request == number and first.system_mode == S.MODE_SHUTTING_DOWN, "no status without it"
    assert "no verified service" in s.shutdown_reason
    done = shutdown(c)
    for n in range(2):
        old = c.status().instance_id
        t = restart(c, "supervisor")
        _, again = c.until(lambda s: s.instance_id != old, 30.0, "the restarted supervisor", after=t)
        assert (again.system_mode, again.shutdown_request) == (S.MODE_SHUTTING_DOWN, number)
    (c.state_dir / "power_history.json").unlink()
    (c.state_dir / "power_history.json").write_bytes(healthy)
    c.start("battery_monitor")
    c.until(lambda m: m.history_established and m.validity == P.VALIDITY_VALID, 25.0, "a monitor that knows nothing", POWER)
    time.sleep(1.5)
    assert {m.shutdown_request for _, m in c.up.seen["/safety/status"]} == {number} and CRITICAL in c.latched()
    assert [x["owner"] for x in o.calls] == [x["owner"] for x in o.effects] == ORDER and done.clean_marker_written
    records(c, "1-after")
    c.finish()


def test_h2_an_older_healthy_file_neither_stops_nor_delays_the_shutdown(chain, owners, run_dir, evidence):          # noqa: F811
    """The very first mark of the monitor hangs in the storage. A deep excursion makes the battery critical, the supervisor's record is written, the monitor is killed: its file is the closed
    healthy one from before its start. The next monitor marks it, says that the history is known, and NORMAL. No service took place. 7bafce4 had no duty any more and let the operator clear. Then the
    supervisor crashes as well. The request comes 60 s after the event, and every owner is asked once, in order."""
    o = owners()
    host = HostFaults(run_dir, "battery")
    host.disk(1000.0)
    c = chain(battery_chain=True, coordinator=True, env={"battery_monitor": host.env}, sensor_faults=[battery.level(9.55, 1, 3.0)])
    c.until(lambda m: m.validity == P.VALIDITY_VALID and m.filtered_voltage > 11.5, 25.0, "a valid voltage", POWER)
    assert any("not marked as in use yet" in r or "not written within" in r for r in c.up.seen[POWER][-1][1].reasons), "the first mark is on the disk"
    at = c.signal_sensor()
    began, _ = c.until(lambda m: m.critical_latched, 8.0, "critical", POWER, at)
    c.until(lambda s: CRITICAL in {f.code for f in s.latched_faults} and s.latch_record_current, 3.0, "the latch on record", after=at)
    before = records(c, "0-critical")
    c.kill("battery_monitor")
    left = records(c, "1-monitor-killed")
    assert not left["power_history"]["critical"] and not left["power_history"]["open"], "the stimulus did not occur"
    assert before["safety_latches"]["critical_since"] is not None and before["safety_latches"]["latches"][0]["code"] == CRITICAL
    host.disk()
    time.sleep(max(0.0, at + 3.0 + 1.5 - time.time()))       # the excursion is over, and so is the last record of it: the next monitor must not see it
    t = time.time()
    c.start("battery_monitor")
    normal_at, m = normal(c, after=t)
    assert m.history_established and not m.critical_latched, "the monitor cannot know"
    time.sleep(1.2)
    r = c.up.call("clear", caller="operator_gateway", session_id=c.up.session, fault_codes=[CRITICAL])
    assert not r.accepted and "no verified service after it" in r.refused[0].reason and CRITICAL in c.latched(), r
    c5 = c.condition("C5")
    assert c5.state == c5.STATE_NOT_SATISFIED and "no verified service after it" in c5.reason
    c.up.mission, c.up.session = (c.up.mission[0], False), ""
    c.up.emit("mission")
    records(c, "2-normal")
    old, t = c.status().instance_id, restart(c, "supervisor")
    _, s = c.until(lambda s: s.instance_id != old, 30.0, "the restarted supervisor", after=t)
    assert s.shutdown_request == 0 and time.time() < began + HOLD - 5.0
    requested, s = c.until(lambda s: s.shutdown_request, HOLD + 10.0, "the request", after=t)
    done = shutdown(c)
    evidence.set(critical_to_request_s=round(requested - began, 3), critical_to_normal_s=round(normal_at - began, 3), supervisor_restarted_after_s=round(t - began, 3))
    assert abs(requested - began - HOLD) < 1.0
    assert [x["owner"] for x in o.calls] == [x["owner"] for x in o.effects] == ORDER and "The battery bus remains energized" in done.notice and done.clean_marker_written
    s = c.status()
    assert s.system_mode == S.MODE_SHUTTING_DOWN and CRITICAL in c.latched() and not c.request(NAVIGATION).accepted and not c.request(MANUAL).accepted
    records(c, "3-requested")
    c.finish()


def test_h2_a_coordinator_that_is_killed_at_every_critical_instant_does_nothing_twice(chain, owners, run_dir, evidence):       # noqa: F811
    """One shutdown at the operator's request, five crashes of the coordinator: the flush is done and its answer is lost; the marker is asked for and nothing is done yet; the notice is confirmed
    and the record of that hangs; the stop of the Pi is on record as confirmed; the sequence has ended. What has no result is asked again under the same identity, and each step has one
    effect. Then the record of the supervisor is lost and the operator asks again: another shutdown, whatever was counted before, with all its steps. 7bafce4 began anew after every start."""
    o = owners()
    host = HostFaults(run_dir, "coordinator")
    c = chain(coordinator=True, env={"shutdown_coordinator": host.env})
    progress = c.state_dir / "shutdown_progress.json"

    def step(n: int) -> str:
        try:
            return json.loads(progress.read_text())["steps"].get(str(n), {}).get("state", "")
        except (FileNotFoundError, ValueError):
            return ""

    def on_record(*steps: tuple[int, str]):
        """Compared at the end, so that what the coordinator did is judged first."""
        end = time.monotonic() + 2.0
        while (now := [(n, step(n)) for n, _ in steps]) != list(steps) and time.monotonic() < end:
            time.sleep(0.002)
        kept.append((now, list(steps)))

    def asked(name: str, k: int):
        wait_for(lambda: len([x for x in o.calls if x["owner"] == name]) >= k, 20.0, f"call {k} of {name}", 0.002)

    def crash(name: str):
        records(c, name)
        crashes.append((name, c.kill("shutdown_coordinator")))
    crashes: list = []
    kept: list = []
    flush, marker = o.hold("flush_records", "after"), o.hold("clean_marker", "before")
    r = c.up.call("shutdown", caller="operator_gateway", session_id=c.up.session, operator_action_evidence="e2", reason="end of work")
    number = r.shutdown_request
    wait_for(lambda: o.effects, 15.0, "the flush", 0.002)
    on_record((1, "asked"))
    crash("1-flush-done-answer-lost")
    c.start("shutdown_coordinator")
    asked("clean_marker", 1)
    on_record((1, "done"), (2, "asked"))
    assert not [x for x in o.effects if x["owner"] == "clean_marker"]
    crash("2-marker-asked-nothing-done")
    notice, pi = o.hold("notify_operator", "after"), o.hold("stop_pi", "after")
    c.start("shutdown_coordinator")
    asked("notify_operator", 1)
    host.disk(1000.0)                                        # from now on the coordinator writes nothing
    notice.set()
    wait_for(lambda: [x for x in o.answered if x["owner"] == "notify_operator"], 5.0, "the answer of the gateway", 0.002)
    time.sleep(0.3)
    on_record((3, "asked"))                                  # the answer is known and not on record
    crash("3-notice-confirmed-record-hangs")
    host.disk()
    jetson = o.hold("stop_jetson", "before")
    pi.set()
    c.start("shutdown_coordinator")
    asked("stop_jetson", 1)
    on_record((4, "done"), (5, "asked"))
    crash("4-pi-on-record")
    c.start("shutdown_coordinator")
    done = shutdown(c)
    on_record(*((n, "done") for n in range(1, 6)))
    crash("5-ended")
    for gate in (flush, marker, jetson):                     # what still hung in an owner is let go: the answers find nobody, and nothing is done a second time
        gate.set()
    t = time.time()
    c.start("shutdown_coordinator")
    c.until(lambda m: m.phase == m.PHASE_ENDED and m.shutdown_request == number, 20.0, "the restarted coordinator knows the end", "/safety/shutdown_status", t)
    time.sleep(1.5)
    calls, effects = ([x["owner"] for x in rows if x["request"] == number] for rows in (o.calls, o.effects))
    evidence.set(calls=json.dumps(calls), effects=json.dumps(effects), crashes=json.dumps([x for x, _ in crashes]))
    assert effects == ORDER, "one effect for each step, in order"
    assert calls == ["flush_records"] * 2 + ["clean_marker"] * 2 + ["notify_operator"] * 2 + ["stop_pi", "stop_jetson", "stop_jetson"]
    assert all(found == expected for found, expected in kept), kept
    assert done.records_flushed and done.clean_marker_written and done.operator_notified and list(done.failures) == [] and "The battery bus remains energized" in done.notice
    c.kill("supervisor")
    for f in c.state_dir.glob("safety_latches*"):
        f.unlink()
    c.up.session, c.up.mission = "", (c.up.mission[0], False)
    t = time.time()
    c.start("supervisor")
    c.until(lambda s: s.system_mode != S.MODE_SHUTTING_DOWN and s.epoch > 0, 30.0, "a supervisor without its record", after=t + 0.3)
    c.open()
    accepted: list = []                                      # refused until the supervisor has a heartbeat of the new session

    def again():
        r = c.up.call("shutdown", caller="operator_gateway", session_id=c.up.session, operator_action_evidence="e2", reason="once more")
        accepted.extend([r] if r.accepted else [])
        return accepted
    wait_for(again, 5.0, "the accepted request", 0.1)
    r = accepted[0]
    assert r.shutdown_request not in (0, number)
    c.until(lambda m: m.phase == m.PHASE_ENDED and m.shutdown_request == r.shutdown_request, 30.0, "the end of the other shutdown", "/safety/shutdown_status", t)
    for rows in (o.calls, o.effects):
        assert [x["owner"] for x in rows if x["request"] == r.shutdown_request] == ORDER
    assert [x["owner"] for x in o.effects if x["request"] == number] == ORDER
    c.finish()
