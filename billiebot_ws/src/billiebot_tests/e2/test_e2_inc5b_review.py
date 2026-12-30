"""E2: the review findings of INC-5 (INC5-F01 to -F06) through the installed processes (#90, #91, #44).

`h0_*` failed with the installed code of 0c25dfe. Every session, record, threshold and boundary is synthetic (e2_harness); the disk fails or hangs by a host fault
(e2/host_faults); nothing here is evidence of a device, a battery or a qualification. F07 is in test_e2_qualification.py (the table of records)."""

from __future__ import annotations

import contextlib
import json
import math
import threading
import time

import pytest

from billiebot_interfaces.msg import MissionStatusV2, PowerStatus, SafetyStatus
from billiebot_tests.e2_harness import battery
from billiebot_tests.e2_harness.chain import MANUAL, NAVIGATION, Chain, stamp_s
from billiebot_tests.e2_harness.drivers import HostFaults, events, synthetic, wire
from billiebot_tests.e2_harness.processes import wait_for
from test_e2_qualification import ZERO, Bench, basic, motor

P, S = PowerStatus, SafetyStatus
POWER = "/power/status"
STOP, CRITICAL, FOREIGN = "FLT-OP-STOP", "FLT-PWR-CRITICAL", "FLT-NAV-FOREIGN"
bc = synthetic.bc


@pytest.fixture
def chain(procs, run_dir, domain, evidence):
    made = []

    def make(**kw):
        c = Chain(procs, run_dir, domain, evidence, **kw)
        made.append(c)
        return c
    yield make
    for c in made:
        c.close()


def normal(c, after=0.0, timeout_s=40.0):
    return c.until(lambda m: m.validity == P.VALIDITY_VALID and m.policy_state == P.POLICY_NORMAL, timeout_s, "NORMAL", POWER, after)


def ended(c, after):
    return c.until(lambda s: s.stop_evidence.authorization_revoked and s.active_source.value == 0
                   and s.stop_evidence.revoked_at.sec + s.stop_evidence.revoked_at.nanosec * 1e-9 >= after, 5.0, "loss of authority", after=after)[1]


# --------------------------------------------------------------------------------- F03: a clear that was not confirmed
def test_h0_a_clear_that_never_was_confirmed_is_undone_by_a_crash(chain, run_dir, evidence):
    """The operator clears the stop. The record without it has replaced the one with it; the flush after that fails, so the clear is refused; the supervisor is killed at
    that moment. The next one must find the latch. Then the disk works, and the operator clears it."""
    host = HostFaults(run_dir, "supervisor")
    c = chain(env={"supervisor": host.env}, durable=True)
    c.drive(MANUAL)
    t = time.time()
    assert c.up.call("stop", caller="e2", reason="before the disk fails").accepted
    c.forbid(t + 0.30)
    record = c.state_dir / "safety_latches.json"

    def stored():
        """None while the record cannot be read: the shared directory of a container on macOS shows a gap during a rename."""
        try:
            return {x["code"] for x in json.loads(record.read_text())["latches"]}
        except (FileNotFoundError, ValueError):
            return None
    wait_for(lambda: STOP in (stored() or ()), 5.0, "the latch on the disk", 0.01)
    c.until(lambda s: s.latch_record_current, 5.0, "a current record", after=t)
    host.disk(0.4, "directory")
    answer: list = []

    def ask():
        with contextlib.suppress(AssertionError):            # no response in time: the process is gone
            answer.append(c.up.call("clear", caller="operator_gateway", session_id=c.up.session, fault_codes=[STOP], timeout_s=2.0))
    asked = threading.Thread(target=ask, daemon=True)
    asked.start()
    wait_for(lambda: (x := stored()) is not None and STOP not in x, 5.0, "the record without the latch", 0.002)
    c.kill("supervisor")
    host.disk()
    left = json.loads(record.read_text())
    assert STOP not in {x["code"] for x in left["latches"]}, "the stimulus did not occur"
    asked.join(3.0)
    assert not answer, "the clear was never confirmed to anybody"
    c.up.session = ""
    t = time.time()
    c.start("supervisor")
    c.until(lambda s: s.epoch > 0, 30.0, "supervisor", after=t + 0.3)
    assert STOP in c.latched(), c.describe()
    c.recover()
    c.settle()
    c.drive(MANUAL)
    c.finish()
    evidence.set(removed_without_confirmation=[x["code"] for x in left.get("removed", [])])


# --------------------------------------------------------------------------------- F04: the history of the battery
def test_h0_a_warning_that_did_not_reach_the_disk_is_not_forgotten(chain, run_dir, evidence):
    """Healthy and on record; then the disk fails, a warning latches, the monitor is killed and the voltage recovers. The file is the old healthy one, without a trace of the
    failure. Under the same boundary nothing becomes NORMAL and no mode is eligible."""
    host = HostFaults(run_dir, "battery")
    c = chain(battery_chain=True, env={"battery_monitor": host.env}, sensor_faults=[battery.level(10.2, 1, 16.5)])
    normal(c)
    healthy = json.loads((c.state_dir / "power_history.json").read_text())
    host.disk(0.0, "file")
    at = c.signal_sensor()
    _, m = c.until(lambda m: m.warning_latched, 18.0, "the warning", POWER, at)
    assert m.policy_state == P.POLICY_WARNING
    c.until(lambda m: m.warning_latched and not m.history_established, 3.0, "the storage problem", POWER, at)
    c.kill("battery_monitor")
    left = json.loads((c.state_dir / "power_history.json").read_text())
    assert not left["warning"] and left["boundary"] == healthy["boundary"], "the stimulus did not occur"
    host.disk()
    t = time.time()
    c.start("battery_monitor")
    c.until(lambda m: m.validity == P.VALIDITY_VALID and m.filtered_voltage > 11.5, 25.0, "a recovered voltage", POWER, t + 1.0)
    time.sleep(11.0)
    m = c.up.seen[POWER][-1][1]
    assert m.validity == P.VALIDITY_VALID and not m.history_established and m.policy_state == P.POLICY_NO_DATA, m
    c.up.speed.update(manual=(0.1, 0.0), navigation=(0.1, 0.0))
    for source in (MANUAL, NAVIGATION):
        r = c.request(source)
        assert not r.accepted and any(x.startswith("C5") and "history" in x for x in r.reasons), list(r.reasons)
    c.finish()
    evidence.set(failed_flushes=len([x for x in host.log() if x.get("fault") == "disk" and x["failed"]]))


@pytest.mark.parametrize("killed", ["monitor", "both"])
def test_critical_outlasts_the_crash_of_monitor_and_supervisor(chain, evidence, killed):
    """A deep excursion under a mission; then one or both processes are killed and the voltage recovers. The restarted monitor counts the shutdown as requested, because it cannot
    know whether it was, and the restarted supervisor inhibits for good. Nothing is granted, and an operator cannot clear it."""
    c = chain(battery_chain=True, sensor_faults=[battery.level(9.55, 1, 3.0)])
    normal(c)
    c.drive(NAVIGATION)
    at = c.signal_sensor()
    s = ended(c, at)
    c.forbid(s.stop_evidence.revoked_at.sec + s.stop_evidence.revoked_at.nanosec * 1e-9 + 0.30)
    assert s.stop_evidence.cause_codes[0] == CRITICAL
    c.until(lambda s: CRITICAL in {f.code for f in s.latched_faults} and s.latch_record_current, 3.0, "the latch on record", after=at)
    time.sleep(0.3)
    c.kill("battery_monitor")
    if killed == "both":
        c.kill("supervisor")
        c.up.mission, c.up.session = (c.up.mission[0], False), ""
        c.up.emit("mission")
    t = time.time()
    c.start("battery_monitor")
    if killed == "both":
        c.start("supervisor")
    _, m = c.until(lambda m: m.policy_state == P.POLICY_SHUTDOWN_REQUESTED, 25.0, "the requested shutdown", POWER, t)
    assert m.critical_latched
    c.until(lambda s: s.system_mode == S.MODE_SHUTTING_DOWN, 25.0, "SHUTTING_DOWN", after=t)
    c.until(lambda m: m.validity == P.VALIDITY_VALID and m.filtered_voltage > 11.5, 25.0, "a recovered voltage", POWER, t + 1.0)
    s = c.status()
    assert s.system_mode == S.MODE_SHUTTING_DOWN and s.shutdown_request == 1 and CRITICAL in c.latched()
    c.up.speed.update(manual=(0.1, 0.0), navigation=(0.1, 0.0))
    assert not c.request(NAVIGATION).accepted and not c.request(MANUAL).accepted
    c.finish()


# --------------------------------------------------------------------------------- F05: causes that coincide
@pytest.mark.parametrize("source", [NAVIGATION, MANUAL], ids=["navigation", "manual"])
@pytest.mark.parametrize("order", ["battery-foreign", "foreign-battery"])
def test_h0_a_battery_gap_and_a_foreign_goal_at_one_time(chain, evidence, order, source):
    """Both messages leave the harness within a few milliseconds, in either order (SUBSTITUTES for battery_monitor and the mission manager). Both causes are kept, class A decides,
    and the cancellation is requested once."""
    c = chain()
    c.drive(source)
    bad = dict(validity=P.VALIDITY_INVALID, policy_state=P.POLICY_NO_DATA, filtered_voltage=math.nan, validity_losses=1)
    goal = dict(foreign_goal=MissionStatusV2.FOREIGN_GOAL_ACTIVE, foreign_goal_id="goal-from-rviz")
    before = c.status().stop_evidence.cancellation_request
    with c.up._lock:
        c.up.over.update(power=bad, mission=goal)
        sent = [c.up.emit({"battery": "power", "foreign": "mission"}[x]) for x in order.split("-")]
    s = ended(c, sent[0])
    c.forbid(sent[0] + 0.17 + 0.05)
    assert sent[1] - sent[0] < 0.05, "the stimulus did not occur"
    c.until(lambda s: len(s.stop_evidence.cause_codes) == 2, 1.0, "both causes", after=sent[0])
    time.sleep(1.5)
    s = c.status()
    e = s.stop_evidence
    assert sorted(e.cause_codes) == ["CND-PWR-INVALID", FOREIGN] and e.loss_class == e.CLASS_A_LATCHING and c.latched() == {FOREIGN}, list(e.cause_codes)
    assert s.system_mode == S.MODE_FAULT_LATCHED
    nav = source == NAVIGATION
    assert e.required_outcome.value == (e.required_outcome.ABORTED_SAFETY if nav else 0) and e.cancellation_request == (before + 1 if nav else 0)
    evidence.set(between_the_messages_ms=round((sent[1] - sent[0]) * 1e3, 2), order_recognized=",".join(e.cause_codes))
    c.finish()


# --------------------------------------------------------------------------------- F06: the filter
def test_h0_records_at_half_the_rate_are_valid_and_never_normal(chain, evidence):
    """The device sends its battery record every 0.4 s. Each is a valid measurement; 13 of them are not the 25 records of the filter: no filtered voltage, no NORMAL, no
    mode. At the nominal rate the filter fills and NORMAL is qualified again in full."""
    c = chain(wait=False, battery_chain=True, sensor_faults=[{"fault": "rate_change", "trigger": {"at_signal": 1}, "params": {"record": "B", "period_us": 400_000},
                                                             "clear": {"duration_us": 20_000_000}}])
    c.ready()
    normal(c)
    at = c.signal_sensor()
    time.sleep(19.0)
    got = [m for t, m in c.up.seen[POWER] if t >= at + 0.7]
    assert len(got) > 60 and all(m.validity == P.VALIDITY_VALID and math.isnan(m.filtered_voltage) and m.policy_state == P.POLICY_NO_DATA for m in got)
    assert got[-1].validity_losses == got[0].validity_losses, "a lower rate is no loss of validity"
    r = c.request(MANUAL)
    assert not r.accepted and any(x.startswith("C5") for x in r.reasons), list(r.reasons)
    t, _ = normal(c, after=at + 20.0)
    evidence.set(nominal_rate_to_normal_s=round(t - at - 20.0, 2), statuses=len(got))
    assert t - at - 20.0 >= 4.8 + 10.0 - 0.5
    c.drive(MANUAL)
    c.finish()


# --------------------------------------------------------------------------------- F01, F02: the commissioning boundary on the wire
@pytest.fixture
def bench(procs, run_dir, evidence):
    return Bench(procs, run_dir, evidence)


INCOMPLETE = {                                               # what is left after narrowing -> (entry, arguments of the session, what the refusal says)
    "AAR and request without the Motor Nano": (lambda: motor(devices=["motor_nano", "sensor_nano"]), dict(aar=dict(devices=["sensor_nano"]), request=dict(devices=["sensor_nano"])),
                                               "but not the device"),
    "request without the Motor Nano": (lambda: motor(devices=["motor_nano", "sensor_nano"]), dict(request=dict(devices=["sensor_nano"])), "leaves out motor_nano"),
    "open loop without the zero m": (lambda: bc.motor_entry("CB-5", [*bc.BASIC, ZERO, bc.command("o", "NONZERO", 60.0, 0.5)], validity__not_before=synthetic.stamp(-12)),
                                     dict(aar=dict(commands=[*bc.BASIC, bc.command("o", "NONZERO", 60.0, 0.5)])), "non-zero output without m")}


def test_h0_a_narrower_authorization_that_lost_what_it_needs_opens_nothing(bench, evidence):
    """INC5-F01. Each set is within the entry, and none can be used safely. Then the control with the complete set: the output ends by a zero of the session."""
    for name, (entry, kw, why) in INCOMPLETE.items():
        r = bench.session(entry(), [["m 1 1", 0.1], ["o 1 0", 0.7]], **kw)
        assert not r["admitted"] and why in "; ".join(r["reasons"]), (name, r["reasons"])
        assert bench.journal()[-1]["decision"] == "REFUSED"
    assert not list(bench.state.glob("*.consumed.json"))
    r = bench.session(INCOMPLETE["open loop without the zero m"][0](), [["o 60 0", 0.8], ["e", 0.05]])
    assert r["admitted"] and [s["sent"] for s in r["steps"]] == [True, True], r
    bench.sim.stop()
    assert bench.audit() == ["o 60 0", "m 0 0", "e"]
    assert len(events(bench.sim, "CONNECT")) == 1, "only the control opened the port"
    evidence.set(refusals=len(INCOMPLETE))


def test_a_device_that_is_not_of_the_session_is_not_opened(bench):
    """The plan names another port role than the session has."""
    r = bench.session(basic(), [["e", 0.1]], plan=dict(device="sensor_nano"), codes=(4,))
    assert r["admitted"] and "not a device of this session" in "; ".join(r["reasons"])
    bench.sim.stop()
    assert bench.audit() == [] and not events(bench.sim, "CONNECT")


def test_h0_a_blocked_disk_delays_no_stop_and_releases_no_late_target(bench, run_dir, evidence):
    """INC5-F02. The wheels turn; then every flush takes 1.5 s. The next target waits for its permission. The burst of 0.5 s ends while the storage is blocked: the zero reaches the
    device in time, and the target that waited is refused and never appears, also when the storage answers again."""
    host = HostFaults(run_dir, "adapter")

    def slow(d):
        wait_for(lambda: (d / "result.json").exists() and "m 10 10" in (d / "result.json").read_text(), 15.0, "the burst", 0.002)
        host.disk(1.5)
    r = bench.session(motor(), [["m 10 10", 0.15], ["m 15 15", 0.05], ["e", 2.0]], during=slow, env=host.env)
    bench.sim.stop()
    trace = [(t, x) for t, cmd, x in wire(bench.sim) if cmd == "m"]
    assert [x for _, x in trace] == [(10, 10), (0, 0)], trace
    burst = trace[1][0] - trace[0][0]
    assert burst <= 0.5 + 0.05, burst
    second = r["steps"][1]
    assert not second["sent"] and second["reasons"] and second["returned"] - second["t"] < 0.5
    delayed = [x for x in host.log() if x.get("fault") == "disk" and x["delay_s"]]
    assert delayed and delayed[-1]["t"] - trace[0][0] > 1.0, "the stimulus did not occur"
    evidence.set(burst_s=round(burst, 3), delayed_flushes=len(delayed), refused=json.dumps(second["reasons"]))


def test_h0_a_target_whose_permission_took_longer_than_the_session(bench, run_dir, evidence):
    """The permission is asked for inside the 1.5 s of the session, and the disk answers after its end."""
    host = HostFaults(run_dir, "adapter")

    def slow(d):
        wait_for(lambda: (d / "result.json").exists(), 15.0, "the open device", 0.002)
        host.disk(1.6)
    r = bench.session(motor(), [["m 10 10", 0.3], ["e", 0.05]], aar=dict(validity__max_duration={"value": 1.5, "unit": "s"}), during=slow, env=host.env)
    bench.sim.stop()
    assert r["admitted"], r["reasons"]
    assert not any(cmd == "m" and x != (0, 0) for _, cmd, x in wire(bench.sim)), wire(bench.sim)
    assert not any(s["sent"] for s in r["steps"]) and r["state"] == "ENDED"
    evidence.set(reasons=json.dumps([s["reasons"] for s in r["steps"]]))
