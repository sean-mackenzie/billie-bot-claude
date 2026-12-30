"""E2: the second review of INC-5 (INC5-F02, -F04, -F05, -F06, -F07; INC-5B2) through the installed processes (#44, #90, #91).

`h1_*` failed with the installed code of 6dab631. Every session, record, threshold, date and boundary is synthetic (e2_harness); the disk fails or hangs by a host fault
(e2/host_faults); the owners of the shutdown steps are substitutes and nothing is shut down. INC5B2-V01 is in test/test_inc5b2_standstill.py and in the failing-disk trial of
test_e2_faults.py."""

from __future__ import annotations

import json
import math
import time

import pytest
import yaml

from billiebot_interfaces.msg import PowerStatus, SafetyStatus
from billiebot_tests.e2_harness import battery
from billiebot_tests.e2_harness.chain import MANUAL, NAVIGATION, stamp_s
from billiebot_tests.e2_harness.drivers import HostFaults, events, synthetic, wire
from billiebot_tests.e2_harness.processes import wait_for
from test_e2_battery_chain import ORDER, owners, shutdown                       # noqa: F401  (fixture)
from test_e2_inc5b_review import CRITICAL, POWER, bench, chain, ended, normal   # noqa: F401  (fixtures)
from test_e2_qualification import motor, stamp

P, S = PowerStatus, SafetyStatus
HOLD = 60.0                                                  # [s] power.policy.shutdown_hold_time of the synthetic configuration
INVALID, ROLE = "CND-PWR-INVALID", "FLT-ROLE-SENSOR"


def revoked(s) -> float:
    return stamp_s(type("H", (), {"stamp": s.stop_evidence.revoked_at}))


# --------------------------------------------------------------------------------- F02: the stop comes first
@pytest.mark.parametrize("line", ["e", "b", "r"])
def test_h1_a_diagnostic_that_waits_for_the_disk_delays_no_stop(bench, run_dir, evidence, line):      # noqa: F811
    """The wheels turn, then every flush takes 1.5 s. The one thread of the tool asks for a diagnostic line and waits; the burst of 0.5 s ends meanwhile. The line is refused, the same
    thread sends the zero, and the refused line never appears."""
    host = HostFaults(run_dir, "adapter")

    def slow(d):
        wait_for(lambda: (d / "result.json").exists() and "m 10 10" in (d / "result.json").read_text(), 15.0, "the burst", 0.002)
        host.disk(1.5)
    r = bench.session(motor(), [["m 10 10", 0.15], [line, 3.5]], during=slow, env=host.env)
    bench.sim.stop()
    got = bench.audit()                                      # what the device received is what the journal says was allowed, in that order
    trace = [(t, x) for t, cmd, x in wire(bench.sim) if cmd == "m"]
    waited = r["steps"][1]
    delayed = [x for x in host.log() if x.get("fault") == "disk" and x["delay_s"]]
    evidence.set(received=json.dumps(got), zero_after_target_s=round(trace[1][0] - trace[0][0], 4), waited_s=round(waited["returned"] - waited["t"], 4), refused=json.dumps(waited["reasons"]),
                 storage_released_after_target_s=round(delayed[0]["t"] - trace[0][0], 3))
    assert delayed and delayed[0]["t"] - trace[0][0] > 1.0, "the stimulus did not occur"
    assert [x for x in got if x != "e"] == ["m 10 10", "m 0 0"] and line not in got, got
    assert trace[1][0] - trace[0][0] <= 0.5 + 0.05 and trace[1][0] < delayed[0]["t"], "the zero is on the wire while the storage is still blocked"
    assert not waited["sent"] and waited["reasons"]


def test_h1_nothing_follows_a_target_that_was_written_in_part(bench, run_dir, evidence):              # noqa: F811
    """The port takes `m 5` of `m 50 50`. A zero after it would make `m 5m 0 0` of it, and what the device makes of that is not known: the session ends in silence, as the driver does
    after such a write (V2-MOB-009), and the firmware ends the motion itself. Nothing had moved here."""
    host = HostFaults(run_dir, "adapter")
    host.cut_next_target(3)
    r = bench.session(synthetic.bc.motor_entry(commands=[*synthetic.bc.BASIC, synthetic.bc.command("m", "NONZERO", 60.0, 0.5)], validity__not_before=stamp(-12)), [["m 50 50", 1.0], ["e", 0.2], ["m 0 0", 0.2]], env=host.env)
    bench.sim.stop()
    written = [x["write"] for x in host.log() if "write" in x]
    evidence.set(written=json.dumps(written), state=r["state"], reason=r["reason"])
    assert written == ["m 5"], "one fragment and nothing else"
    assert events(bench.sim, "COMMAND") == [] and r["state"] == "ABORTED" and r["silent"] is True
    assert not any(s["sent"] for s in r["steps"]) and r["stops"] == []


# --------------------------------------------------------------------------------- F07: evidence that is not valid yet
@pytest.mark.parametrize("case", ["before the calibration", "after it", "set back during the session"])
def test_h1_a_session_needs_a_date_at_which_its_calibration_was_accepted(bench, evidence, monkeypatch, case):       # noqa: F811
    """The installed resolver evaluates the records now; the calibration they need was accepted two hours ago. The tool gives the boundary a date three hours back. Everything else of the
    entry, the AAR and the approval was valid then. The clock of the host is not touched."""
    before = synthetic.accepted

    def recent(*a, **k):
        p = before(*a, **k)
        doc = yaml.safe_load(p.read_text())
        for name in battery.POWER:
            doc["entries"][name]["accepted_utc"] = stamp(-2)
        synthetic.bc.dump(p, doc)
        return p
    monkeypatch.setattr(synthetic, "accepted", recent)
    shift = {"before the calibration": [[0.0, -3 * 3600.0]], "after it": [[0.0, -1 * 3600.0]], "set back during the session": [[2.2, -3 * 3600.0]]}[case]
    r = bench.session(motor(), [["m 10 10", 4.0], ["e", 0.1]] if case == "set back during the session" else [["m 10 10", 0.8], ["e", 0.1]],
                      aar=dict(validity__not_before=stamp(-10), owner_approval__date=stamp(-10.5)), plan=dict(wall_shifts=shift))
    bench.sim.stop()
    got = bench.audit()
    evidence.set(received=json.dumps(got), admitted=r["admitted"], reasons=json.dumps(r["reasons"]), state=r.get("state", ""), reason=r.get("reason", ""))
    if case == "before the calibration":
        assert not r["admitted"] and "valid" in "; ".join(r["reasons"]) and got == [] and not events(bench.sim, "CONNECT")
        assert not list(bench.state.glob("*.consumed.json")), "the AAR is not used up"
    elif case == "after it":
        assert r["admitted"] and got == ["m 10 10", "m 0 0", "e"]
    else:
        assert r["admitted"] and "e" not in got and not r["steps"][-1]["sent"], got
        assert "set back" in r["reason"] and got[-1:] in ([], ["m 0 0"]), "the stop is still given"


# --------------------------------------------------------------------------------- F06: one missing interval
def test_h1_one_lost_record_on_a_fast_clock_ends_normal(chain, evidence):                              # noqa: F811
    """The device sends its battery record every 196 ms, 2 % fast, and leaves one out: 392 ms. The 25 records then span 4.9 s, as good as nominal. The filter ends, NORMAL and authority
    with it, no reading was invalid, and NORMAL is qualified again in full."""
    c = chain(wait=False, battery_chain=True, sensor_faults=[
        {"fault": "rate_change", "trigger": {"at_signal": 1}, "params": {"record": "B", "period_us": 392_000}, "clear": {"duration_us": 400_000}},
        {"fault": "rate_change", "trigger": {"at_us": 0}, "params": {"record": "B", "period_us": 196_000}}])
    c.ready()
    _, m0 = normal(c)
    c.drive(MANUAL)
    at = c.signal_sensor()
    t, m = c.until(lambda m: m.policy_state != P.POLICY_NORMAL, 3.0, "the end of NORMAL", POWER, at)
    s = ended(c, at)
    c.forbid(revoked(s) + 0.30)
    assert m.validity == P.VALIDITY_VALID and math.isnan(m.filtered_voltage) and m.policy_state == P.POLICY_NO_DATA and m.validity_losses == m0.validity_losses
    assert list(s.stop_evidence.cause_codes) == [INVALID] and s.stop_evidence.loss_class == s.stop_evidence.CLASS_B_CONDITION and not c.latched()
    r = c.request(MANUAL)
    assert not r.accepted and any(x.startswith("C5") for x in r.reasons), list(r.reasons)
    n, _ = normal(c, after=t)
    dates = [stamp_s(x.header) for q, x in c.up.seen["/sensor_nano/battery_raw"] if at - 1.0 <= q <= t + 0.5]
    gaps = [round(b - a, 3) for a, b in zip(dates, dates[1:])]
    evidence.set(gap_s=max(gaps), end_to_normal_s=round(n - t, 2))
    assert sum(g > 0.3 for g in gaps) == 1 and max(gaps) < 0.45, gaps
    assert n - t >= 24 * 0.196 + 10.0 - 0.3
    time.sleep(0.5)
    assert c.status().active_source.value == 0, "nothing resumes by itself"
    c.drive(MANUAL, name="after a new request")
    c.finish()


# --------------------------------------------------------------------------------- F05: a later failure
def test_h1_a_device_that_fails_later_is_not_the_cause_of_the_earlier_end(chain, evidence):            # noqa: F811
    """The battery reading becomes impossible under a mission, while the Sensor Nano streams on: class B, aborted by a system failure. Half a second later the device resets: its role is
    not verified for a while, within the 2.2 s in which H1 took any loss of the role for a cause, latched it and changed the outcome. Then another device answers on the port, the driver is started
    again, and its role verification fails: that latches and inhibits. The published account of the mission stays as it was through both."""
    c = chain(battery_chain=True, sensor_faults=[{"fault": "adc_out_of_range", "trigger": {"at_signal": 1}}, {"fault": "reset", "trigger": {"at_signal": 2}, "params": {"boot_silent_ms": 200}},
                                                {"fault": "wrong_role", "trigger": {"at_signal": 3}}])
    normal(c)
    c.drive(NAVIGATION)
    at = c.signal_sensor()
    s = ended(c, at)
    c.forbid(revoked(s) + 0.30)
    e = s.stop_evidence
    want = e.required_outcome.ABORTED_SYSTEM_FAILURE
    assert (list(e.cause_codes), e.loss_class, e.required_outcome.value) == ([INVALID], e.CLASS_B_CONDITION, want)
    time.sleep(max(0.0, revoked(s) + 0.5 - time.time()))
    failed = c.signal_sensor()
    lost, _ = c.until(lambda m: m.link_state != m.LINK_STREAMING, 3.0, "the reset", "/sensor_nano/status", failed)
    time.sleep(2.5)
    between = c.latched()
    c.signal_sensor()
    c.running["sensor_nano_driver"].stop()
    t0 = time.time()
    c.start("sensor_nano_driver")
    t, _ = c.until(lambda s: ROLE in {f.code for f in s.latched_faults}, 20.0, "the latch of the failed role", after=lost)
    time.sleep(1.0)
    after = [m.stop_evidence for q, m in c.up.seen["/safety/status"] if q >= failed]
    evidence.set(second_failure_after_end_s=round(failed - revoked(s), 3), role_lost_after_end_s=round(lost - revoked(s), 3), latched_after_driver_start_s=round(t - t0, 3),
                 latched_after_the_reset=",".join(sorted(between)), outcomes=json.dumps(sorted({x.required_outcome.value for x in after})), codes=json.dumps(sorted({",".join(x.cause_codes) for x in after})))
    assert lost - revoked(s) < 2.1, "the stimulus did not occur: outside the time in which H1 changed the outcome"
    assert {(tuple(x.cause_codes), x.loss_class, x.required_outcome.value, x.cancellation_request) for x in after} \
        == {((INVALID,), e.CLASS_B_CONDITION, want, e.cancellation_request)}
    assert c.status().system_mode == S.MODE_FAULT_LATCHED and not c.request(NAVIGATION).accepted
    c.finish()


# --------------------------------------------------------------------------------- F04: the shutdown after a critical battery
@pytest.mark.parametrize("killed", ["monitor", "both"])
def test_h1_the_shutdown_comes_at_its_time_although_the_monitor_forgot(chain, owners, run_dir, evidence, killed):    # noqa: F811
    """The disk of the monitor's record fails, a deep excursion makes the battery critical, and the monitor is killed, alone or with the supervisor. Its record is the older healthy one, and the
    voltage recovers. The supervisor's record has the latch and its time: the shutdown is requested when the 60 s of the uninterrupted case are over, and every owner is asked once, in order."""
    o = owners()
    host = HostFaults(run_dir, "battery")
    c = chain(battery_chain=True, coordinator=True, env={"battery_monitor": host.env}, sensor_faults=[battery.level(9.55, 1, 3.0)])
    normal(c)
    c.drive(NAVIGATION)
    host.disk(0.0, "file")
    at = c.signal_sensor()
    s = ended(c, at)
    began = revoked(s)
    c.forbid(began + 0.30)
    assert s.stop_evidence.cause_codes[0] == CRITICAL
    c.until(lambda s: CRITICAL in {f.code for f in s.latched_faults} and s.latch_record_current, 3.0, "the latch on record", after=at)
    time.sleep(0.5)
    c.kill("battery_monitor")
    assert not json.loads((c.state_dir / "power_history.json").read_text())["critical"], "the stimulus did not occur"
    if killed == "both":
        c.kill("supervisor")
        c.up.mission, c.up.session = (c.up.mission[0], False), ""
        c.up.emit("mission")
    host.disk()
    t = time.time()
    c.start("battery_monitor")
    if killed == "both":
        c.start("supervisor")
    _, m = c.until(lambda m: m.validity == P.VALIDITY_VALID and m.filtered_voltage > 11.5, 25.0, "a recovered voltage", POWER, t + 1.0)
    assert not m.history_established and not m.critical_latched, "the monitor alone does not know"
    s = c.status()
    assert s.shutdown_request == 0 and CRITICAL in c.latched() and time.time() < began + HOLD - 5.0
    requested, _ = c.until(lambda s: s.shutdown_request, HOLD + 10.0, "the request", after=t)
    done = shutdown(c)
    evidence.set(critical_to_request_s=round(requested - began, 3))
    assert abs(requested - began - HOLD) < 1.0
    assert [x["owner"] for x in o.calls] == ORDER and "The battery bus remains energized" in done.notice and done.clean_marker_written
    s = c.status()
    assert s.system_mode == S.MODE_SHUTTING_DOWN and s.shutdown_request == 1 and CRITICAL in c.latched()
    for source in (NAVIGATION, MANUAL):
        assert not c.request(source).accepted
    c.finish()


def test_h1_a_battery_found_critical_after_a_crash_has_no_new_hold_time(chain, owners, evidence):            # noqa: F811
    """Monitor and supervisor are killed in use, so that the history is not known. Then the running monitor measures a critical battery: since when it is critical nothing shows, and the request
    comes with the latch. H1 gave it another 60 s."""
    o = owners()
    c = chain(battery_chain=True, coordinator=True, sensor_faults=[battery.level(9.55, 1)])
    normal(c)
    c.kill("battery_monitor")
    c.kill("supervisor")
    t = time.time()
    c.start("battery_monitor")
    c.start("supervisor")
    c.until(lambda m: m.validity == P.VALIDITY_VALID and m.filtered_voltage > 11.5 and not m.history_established, 25.0, "a valid voltage and an unknown history", POWER, t + 1.0)
    at = c.signal_sensor()
    critical, _ = c.until(lambda m: m.critical_latched, 8.0, "critical", POWER, at)
    requested, s = c.until(lambda s: s.shutdown_request, 5.0, "the request", after=at)
    evidence.set(critical_to_request_s=round(requested - critical, 3))
    assert requested - critical < 1.0 and s.shutdown_request == 1 and CRITICAL in c.latched()
    shutdown(c)
    assert [x["owner"] for x in o.calls] == ORDER
    c.finish()


def test_h1_a_restarted_supervisor_repeats_its_request_and_nobody_is_asked_twice(chain, owners, evidence):          # noqa: F811
    """The battery is at its shutdown threshold and the sequence has ended. The supervisor is killed and started again: SHUTTING_DOWN from its first status on, the same request number, and no owner
    hears from the coordinator again."""
    o = owners()
    c = chain(battery_chain=True, coordinator=True, sensor_faults=[battery.level(9.2, 1)])
    normal(c)
    c.drive(NAVIGATION)
    at = c.signal_sensor()
    s = ended(c, at)
    c.forbid(revoked(s) + 0.30)
    shutdown(c)
    c.until(lambda s: s.shutdown_request == 1 and s.latch_record_current, 5.0, "the request on record", after=at)
    old = c.status().instance_id
    c.kill("supervisor")
    c.up.mission, c.up.session = (c.up.mission[0], False), ""
    c.up.emit("mission")
    t = time.time()
    c.start("supervisor")
    _, first = c.until(lambda s: s.instance_id != old, 30.0, "the restarted supervisor", after=t)
    assert (first.system_mode, first.shutdown_request) == (S.MODE_SHUTTING_DOWN, 1), "from its first status on"
    time.sleep(6.0)
    s = c.status()
    evidence.set(calls=json.dumps([x["owner"] for x in o.calls]), request=s.shutdown_request)
    assert [x["owner"] for x in o.calls] == ORDER, "nobody is asked twice"
    assert s.system_mode == S.MODE_SHUTTING_DOWN and s.shutdown_request == 1 and "battery" in s.shutdown_reason
    c.finish()
