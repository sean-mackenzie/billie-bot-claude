"""E2: Sensor Nano records to voltage, policy and motion authority through the installed processes (#44, #43, #90).

  simulated Sensor Nano (serial records on a PTY) -> sensor_nano_driver -> battery_monitor -> safety_supervisor -> motion_arbiter
  -> motor_nano_driver -> simulated Motor Nano (serial commands)

battery_monitor is the one publisher of IF-ROS-15 and -16 here; the harness publishes neither. Synthetic: the counts, accepted constants
and thresholds (e2_harness/battery.py), the power-history boundary, the other upstream producers and mode eligibility.

Not evidence of a battery, a voltage, a load, a threshold suitable for the robot, or a host shutdown.
"""

from __future__ import annotations

import math
import time

import pytest

from billiebot_interfaces.msg import PowerStatus, SafetyStatus
from billiebot_tests.e2_harness import battery
from billiebot_tests.e2_harness.chain import MANUAL, NAVIGATION, Chain, stamp_s
from billiebot_tests.e2_harness.drivers import repository_inputs
from billiebot_tests.e2_harness.owners import DONE, Owners

P, S = PowerStatus, SafetyStatus
POWER = "/power/status"


@pytest.fixture
def chain(procs, run_dir, domain, evidence):
    made = []

    def make(**kw):
        c = Chain(procs, run_dir, domain, evidence, battery_chain=True, **kw)
        made.append(c)
        return c
    yield make
    for c in made:
        c.close()


def valid(c, policy=P.POLICY_NORMAL, timeout_s=40.0, after=0.0):
    return c.until(lambda m: m.validity == P.VALIDITY_VALID and m.policy_state == policy, timeout_s, "a valid battery with its policy state", POWER, after)


def lost(c, validity, after, timeout_s=5.0):
    return c.until(lambda m: m.validity == validity, timeout_s, f"validity {validity}", POWER, after)


def stamp(t) -> float:
    return t.sec + t.nanosec * 1e-9


def raw(c):
    return [m for _, m in c.up.seen["/sensor_nano/battery_raw"]]


def withdrawn(c, after):
    """(time of the revocation, status) of the loss of authority."""
    _, s = c.until(lambda s: s.stop_evidence.authorization_revoked and s.active_source.value == 0 and stamp(s.stop_evidence.revoked_at) >= after, 5.0,
                   "loss of authority", after=after)
    return stamp(s.stop_evidence.revoked_at), s


def last_lease_end(c, before):
    """When the last lease that permits motion runs out by itself, had its revocation never arrived."""
    got = [(stamp_s(m.header) + m.validity_duration) for _, m in c.up.seen["/safety/motion_authorization"] if m.source.value and stamp_s(m.header) <= before]
    return max(got)


def stays_without_motion(c, seconds=1.0):
    """The conditions hold again and nothing resumes by itself."""
    time.sleep(seconds)
    s = c.status()
    assert s.active_source.value == 0 and s.system_mode == S.MODE_MONITORING and not any(c.base().target_cpf)


def pack(c) -> int:
    """V2-PWR-004, -005: IF-ROS-15 as received. Nothing before the first valid measurement; from then on a voltage with exactly the valid states; no cell
    voltage and no other quantity ever. Returns the number of messages."""
    got = [m for _, m in c.up.seen["/battery_state"]]
    first = min(stamp_s(m.header) for _, m in c.up.seen[POWER] if m.validity == P.VALIDITY_VALID)
    records = {stamp_s(m.header): m for m in raw(c)}
    assert got and min(stamp_s(m.header) for m in got) >= first
    for m in got:
        assert not m.cell_voltage and not m.cell_temperature
        assert all(math.isnan(x) for x in (m.temperature, m.current, m.charge, m.capacity, m.design_capacity, m.percentage))
        assert m.present is (not math.isnan(m.voltage))
        if m.present:
            assert abs(m.voltage - battery.volts(records[stamp_s(m.header)].adc_mean)) < 1e-4
    return len(got)


# ------------------------------------------------------------------------------------- the chain
def test_records_become_a_voltage_and_carry_motion_authority(chain, evidence):
    """V2-PWR-001 to -005, V2-SYS-006: conversion, original measurement time and identity in every status, one publisher, both sources drive."""
    c = chain()
    valid(c)
    c.drive(NAVIGATION, name="mission")
    c.release(NAVIGATION)
    c.until(lambda s: s.system_mode == S.MODE_MONITORING, 3.0, "MONITORING", after=time.time())
    c.drive(MANUAL, name="manual")
    c.release(MANUAL)
    for topic in ("/power/status", "/battery_state", "/sensor_nano/battery_raw"):
        assert len(c.up.node.get_publishers_info_by_topic(topic)) == 1, topic
    c.finish()
    records = {(m.instance_id, m.stream_generation, m.device_sequence): m for m in raw(c)}
    got = [m for _, m in c.up.seen[POWER]]
    assert [m.status_sequence for m in got] == list(range(got[0].status_sequence, got[0].status_sequence + len(got)))
    assert not got[0].measurement_known and got[0].validity == P.VALIDITY_UNKNOWN and math.isnan(got[0].filtered_voltage)
    ages = []
    for m in (m for m in got if m.measurement_known):
        r = records[m.measurement_instance, m.measurement_generation, m.measurement_sequence]
        assert stamp_s(m.header) == stamp_s(r.header), "a status states the time of its measurement, not its own"
        ages.append(abs(m.measurement_age - (stamp(m.status_stamp) - stamp_s(r.header))))
        if m.validity == P.VALIDITY_VALID and not math.isnan(m.filtered_voltage):
            assert abs(m.filtered_voltage - battery.volts(403)) < 1e-9 and m.calibrated and m.voltage_uncertainty > 0
    assert len(ages) > 50 and max(ages) < 0.05
    evidence.set(statuses=len(got), battery_states=pack(c), records=len(records), filtered_voltage_v=round(battery.volts(403), 4))


CAUSES = {"stale": ({"fault": "rate_change", "params": {"record": "B", "period_us": 60_000_000}}, P.VALIDITY_STALE),
          "end-of-range": ({"fault": "adc_level", "params": {"value": 1023.0}}, P.VALIDITY_INVALID)}


@pytest.mark.parametrize("cause", sorted(CAUSES))
def test_a_battery_gap_alone_ends_either_source_without_a_latch(chain, evidence, cause):
    """V2-PWR-006, -012 (E2 part), OD-INC5-04: the device is healthy and its role verified, so it is class B. From the last valid record to the end of
    the last lease about 1.4 s pass when the records stop (1.0 s freshness, 0.1 s cycle, 0.3 s lease). Their return resumes nothing."""
    fault, validity = CAUSES[cause]
    c = chain(sensor_faults=[{**fault, "trigger": {"at_signal": n}, "clear": {"duration_us": 3_000_000}} for n in (1, 2)])
    valid(c)
    for source in (NAVIGATION, MANUAL):
        c.drive(source)
        at = c.signal_sensor()
        lost(c, validity, at)
        t, s = withdrawn(c, at)
        good = [m for m in raw(c) if 0 < m.adc_mean < 1023 and stamp_s(m.header) < t]
        event = stamp_s(good[-1].header)
        c.trial(f"battery-{cause}", event if cause == "stale" else max(event, at), 1.0 if cause == "stale" else 0.2, path=0.05 + 0.1 + 2 / 30 + 0.020)
        c.forbid(t + 0.30)
        e = s.stop_evidence
        assert not c.latched() and e.loss_class == e.CLASS_B_CONDITION and list(e.cause_codes) == ["CND-PWR-INVALID"], c.describe()
        assert e.required_outcome.value == (e.required_outcome.ABORTED_SYSTEM_FAILURE if source == NAVIGATION else 0)
        assert c.condition("C3", s).state == 1, "the role stays verified"
        evidence.set(**{f"last_record_to_lease_end_{source}_s": round(last_lease_end(c, t) - event, 3), f"last_record_to_revocation_{source}_s": round(t - event, 3)})
        if cause == "stale":
            assert 1.0 <= t - event <= 1.0 + 0.05 + 0.1 + 0.05 and last_lease_end(c, t) - event <= 1.4 + 0.05 + 0.05
        valid(c, after=at + 3.0)
        stays_without_motion(c)
        c.new_mission()
    c.drive(NAVIGATION, name="after a new request")
    c.timing(c.finish())


def test_the_monitor_itself_falls_silent(chain, evidence):
    """The independent path: no status at all. The supervisor ages the measurement by its own clock, so authority ends for the measurement (1.0 s)
    before the status is too old (2.0 s). A restarted monitor has another identity and an unknown validity first; nothing resumes. It does not know what the
    killed one latched last: the history is not established, whatever the voltage (INC5-F04), until the synthetic service boundary."""
    c = chain()
    valid(c)
    c.drive(NAVIGATION)
    old = c.up.seen[POWER][-1][1].instance_id
    at = c.kill("battery_monitor")
    t, s = withdrawn(c, at)
    event = max(stamp_s(m.header) for _, m in c.up.seen[POWER])
    c.trial("monitor-killed", event, 1.0)
    c.forbid(t + 0.30)
    e = s.stop_evidence
    assert list(e.cause_codes) == ["CND-PWR-INVALID"] and e.loss_class == e.CLASS_B_CONDITION and not c.latched()
    evidence.set(last_measurement_to_revocation_s=round(t - event, 3), last_status_to_revocation_s=round(t - max(stamp(m.status_stamp) for _, m in c.up.seen[POWER]), 3),
                 last_measurement_to_lease_end_s=round(last_lease_end(c, t) - event, 3))
    c.start("battery_monitor")
    _, first = c.until(lambda m: m.instance_id != old, 20.0, "the new monitor", POWER)
    assert first.status_sequence == 1 and not first.measurement_known and first.validity == P.VALIDITY_UNKNOWN
    _, m = c.until(lambda m: m.validity == P.VALIDITY_VALID and not math.isnan(m.filtered_voltage), 25.0, "a filled filter", POWER, time.time())
    time.sleep(11.0)                                         # longer than NORMAL needs
    m = c.up.seen[POWER][-1][1]
    assert m.validity == P.VALIDITY_VALID and not m.history_established and m.policy_state == P.POLICY_NO_DATA and any("did not close" in r for r in m.reasons), m
    c.new_mission()
    r = c.request(NAVIGATION)
    assert not r.accepted and any(x.startswith("C5") and "history" in x for x in r.reasons), list(r.reasons)
    c.running["battery_monitor"].stop()
    battery.write_history(c.state_dir, boundary="e2-battery-service-2")
    c.start("battery_monitor")
    valid(c, after=time.time() + 1.0)
    stays_without_motion(c)
    c.drive(NAVIGATION, name="after a new request")
    c.timing(c.finish())


# ------------------------------------------------------------------------------------ the wire
def test_damaged_records_are_counted_refused_and_leave_the_stream_in_step(chain, evidence):
    """V2-SYS-006, V2-PWR-007 (IG-017): records cut short, interleaved, with a wrong CRC or lost cost exactly themselves. None becomes a measurement,
    the counters say what happened, and validity does not end for them."""
    kinds = [("crc_error", {}), ("truncated", {}), ("truncated", {"bytes": 1}), ("interleaved", {}), ("interleaved", {"mode": "alternate"}), ("sequence_gap", {}),
             ("adc_out_of_range", {"value": 1100.0})]
    c = chain(sensor_faults=[{"fault": f, "trigger": {"at_signal": n}, "clear": {"count": 1}, **({"params": p} if p else {})} for n, (f, p) in enumerate(kinds, 1)])
    t0, m0 = valid(c)
    before = c.up.seen["/sensor_nano/status"][-1][1]
    for _ in kinds:
        c.signal_sensor()
        time.sleep(0.5)
    time.sleep(1.2)
    after = c.up.seen["/sensor_nano/status"][-1][1]
    c.finish()
    rejected = (after.crc_errors + after.format_errors + after.overlong_lines) - (before.crc_errors + before.format_errors + before.overlong_lines)
    assert rejected == 1 + 1 + 1 + 2 + 2 + 1 and after.sequence_gaps - before.sequence_gaps == len(kinds), (before, after)
    assert after.link_state == after.LINK_STREAMING and after.reset_count == before.reset_count
    log = c.sensor.events()
    gone = {x for e in log if e["kind"] in ("CRC_ERROR_INJECTED", "RECORD_LOST_IN_TRANSPORT", "RECORD_TRUNCATED", "ADC_OUT_OF_RANGE_INJECTED") for x in [e["detail"]["seq"]]}
    gone |= {x + 1 for e in log if e["kind"] == "RECORD_TRUNCATED" for x in [e["detail"]["seq"]]} | {x for e in log if e["kind"] == "RECORDS_INTERLEAVED" for x in e["detail"]["seqs"]}
    assert len(gone) == 1 + 2 + 2 + 2 + 2 + 1 + 1 and not gone & {m.device_sequence for m in raw(c)}
    assert {m.adc_mean for m in raw(c)} == {403.0}
    assert all(m.validity == P.VALIDITY_VALID for t, m in c.up.seen[POWER] if t >= t0)
    evidence.set(damaged_lines=rejected, records_lost=len(gone))


def test_values_and_streams_that_end_validity(chain, evidence):
    """0 and 1023 are ends of the converter's range; a reset starts another stream; a pause of the sensor's re-initialization outlasts the freshness.
    Each ends validity with its own state, and each recovery fills the filter anew. A value that does not change is no fault (OD-INC5-02)."""
    c = chain(sensor_faults=[{"fault": "adc_level", "trigger": {"at_signal": 1}, "clear": {"count": 2}, "params": {"value": 0.0}},
                             {"fault": "adc_level", "trigger": {"at_signal": 2}, "clear": {"count": 2}, "params": {"value": 1023.0}},
                             {"fault": "frozen_value", "trigger": {"at_signal": 3}, "clear": {"duration_us": 3_000_000}},
                             {"fault": "reinit_pause", "trigger": {"at_signal": 4}},
                             {"fault": "reset", "trigger": {"at_signal": 5}}])
    valid(c)
    for name, validity in (("zero", P.VALIDITY_INVALID), ("full scale", P.VALIDITY_INVALID)):
        at = c.signal_sensor()
        _, m = lost(c, validity, at, 2.0)
        assert math.isnan(m.filtered_voltage) and any("end of the range" in r for r in m.reasons), (name, m)
        _, back = c.until(lambda m: m.validity == P.VALIDITY_VALID, 3.0, "a valid record again", POWER, stamp(m.status_stamp) + 0.01)
        assert math.isnan(back.filtered_voltage) and back.policy_state == P.POLICY_NO_DATA, "validity returns with a record, the policy not before its time"
    c.until(lambda m: m.validity == P.VALIDITY_VALID and not math.isnan(m.filtered_voltage), 8.0, "a filled filter", POWER, time.time())
    at = c.signal_sensor()
    time.sleep(3.2)
    assert all(m.validity == P.VALIDITY_VALID for t, m in c.up.seen[POWER] if t >= at)
    at = c.signal_sensor()
    _, m = lost(c, P.VALIDITY_STALE, at, 12.0)
    c.until(lambda m: m.validity == P.VALIDITY_VALID, 5.0, "records after the pause", POWER, stamp(m.status_stamp))
    generation = c.up.seen[POWER][-1][1].measurement_generation
    at = c.signal_sensor()
    _, m = lost(c, P.VALIDITY_UNKNOWN, at, 5.0)
    _, m = c.until(lambda m: m.validity == P.VALIDITY_VALID, 12.0, "records of the new stream", POWER, stamp(m.status_stamp))
    assert m.measurement_generation == generation + 1
    states = [m for t, m in c.up.seen[POWER]]
    assert all(math.isnan(m.filtered_voltage) and math.isnan(m.voltage_uncertainty) for m in states if m.validity != P.VALIDITY_VALID)
    assert all(b.validity_losses >= a.validity_losses for a, b in zip(states, states[1:])) and states[-1].validity_losses == 4
    c.finish()
    pack(c)
    assert any(not m.present for _, m in c.up.seen["/battery_state"]), "a loss is published there as well"
    evidence.set(validity_losses=states[-1].validity_losses)


# ------------------------------------------------------------------------------- what C5 needs
@pytest.mark.parametrize("case", ["no-history", "nominal-constants", "policy-without-derivation"])
def test_a_voltage_without_its_basis_is_a_diagnostic(chain, case):
    """V2-PWR-003, -008, -013: a valid voltage is reported and no motion is permitted, each time for the stated reason only."""
    kw = {"no-history": dict(history=None), "nominal-constants": dict(inputs=repository_inputs()), "policy-without-derivation": dict(policy={"basis": None})}[case]
    c = chain(wait=False, **kw)
    c.until(lambda s: s.epoch > 0, 60.0, "supervisor status")
    c.open()
    c.clear()
    c.up.mission = ("mission-1", True)
    _, m = c.until(lambda m: m.validity == P.VALIDITY_VALID and not math.isnan(m.filtered_voltage), 30.0, "a valid voltage", POWER)
    time.sleep(11.0 if case == "no-history" else 1.0)                        # longer than NORMAL needs
    m = c.up.seen[POWER][-1][1]
    assert (m.calibrated, m.policy_established, m.history_established) == {"no-history": (True, True, False), "nominal-constants": (False, False, True),
                                                                          "policy-without-derivation": (True, False, True)}[case], m
    assert m.policy_state == P.POLICY_NO_DATA and not m.warning_latched and not m.critical_latched
    c.up.speed.update(manual=(0.1, 0.0), navigation=(0.1, 0.0))
    for source in (MANUAL, NAVIGATION):
        r = c.request(source)
        assert not r.accepted and any(x.startswith("C5") for x in r.reasons), list(r.reasons)
    c.finish()


# ------------------------------------------------------------------------------------- policy
def test_warning_and_critical_outlast_rebound_restarts_and_gaps(chain, evidence):
    """V2-PWR-007, -008, V2-SYS-013 (E2 part), OD-INC5-02, -03. The pack falls to exactly the warning threshold, rebounds, and later dips below the deep-excursion
    limit under a mission. The latches end neither with the voltage nor with a process; only the (synthetic) service boundary ends them, and
    the supervisor's own latch needs the operator as well, and motion a new request."""
    c = chain(sensor_faults=[battery.level(battery.WARNING, 1, 14.5), battery.level(9.55, 2, 1.7), {**battery.level(9.5, 3, 1.0), "params": {"value": 1023.0}}])
    valid(c)
    at = c.signal_sensor()
    t, m = c.until(lambda m: m.warning_latched, 16.0, "the warning", POWER, at)
    evidence.set(warning_after_s=round(t - at, 2) if t > at else round(stamp(m.status_stamp) - at, 2))
    assert 10.0 <= stamp(m.status_stamp) - at <= 10.0 + 5.0 and m.policy_state == P.POLICY_WARNING
    c.until(lambda m: m.filtered_voltage > 11.5, 10.0, "the rebound", POWER, at + 14.5)
    assert c.up.seen[POWER][-1][1].policy_state == P.POLICY_WARNING
    assert "warning" in " ".join(c.request(NAVIGATION).reasons), "no new mission with a warning"
    c.drive(MANUAL, name="manual with a warning")                            # SW §15.7: MANUAL continues
    at = c.signal_sensor()
    _, m = c.until(lambda m: m.critical_latched, 4.0, "critical", POWER, at)
    assert 1.0 <= stamp(m.status_stamp) - at <= 1.0 + 0.2 + 0.2 + 0.1
    t, s = withdrawn(c, at)
    c.forbid(t + 0.30)
    c.until(lambda s: "FLT-PWR-CRITICAL" in {f.code for f in s.latched_faults}, 2.0, "the latch", after=at)
    assert c.status().stop_evidence.loss_class == s.stop_evidence.CLASS_A_LATCHING
    # A gap after it changes neither: class A stays first and the gap is kept beside it.
    c.signal_sensor()
    lost(c, P.VALIDITY_INVALID, at)
    c.until(lambda m: m.validity == P.VALIDITY_VALID and m.filtered_voltage > 11.5, 12.0, "a recovered voltage", POWER, time.time() + 1.0)
    refused = c.up.call("clear", caller="operator_gateway", session_id=c.up.session, fault_codes=["FLT-PWR-CRITICAL"])
    assert not refused.accepted and "FLT-PWR-CRITICAL" in c.latched()
    c.running["battery_monitor"].stop()                      # in an orderly way; after a crash the shutdown counts as requested (test_e2_inc5b_review)
    c.start("battery_monitor")
    _, m = c.until(lambda m: m.validity == P.VALIDITY_VALID and m.filtered_voltage > 11.5, 25.0, "the restarted monitor", POWER, time.time() + 1.0)
    assert m.critical_latched and m.warning_latched and m.history_established and m.policy_state in (P.POLICY_CRITICAL, P.POLICY_SHUTDOWN_REQUESTED)
    # The verified boundary, which no operational code can make.
    c.running["battery_monitor"].stop()
    battery.write_history(c.state_dir, boundary="e2-battery-service-2", resolves=battery.critical_event(c.state_dir))
    c.start("battery_monitor")
    valid(c, after=time.time() + 1.0)
    assert "FLT-PWR-CRITICAL" in c.latched(), "the supervisor's latch is its own"
    r = c.request(MANUAL)
    assert not r.accepted and any(x.startswith("C2") for x in r.reasons)
    c.clear()
    stays_without_motion(c)
    c.drive(MANUAL, name="after clearance and a new request")
    c.finish()


# ------------------------------------------------------------------------------ coexisting causes
def test_a_lost_device_is_class_a_although_its_battery_goes_first(chain, evidence):
    """OD-INC5-04, first order: another device answers on the port. The battery measurement is too old after 1.0 s, the driver reports the lost
    role later. Authority ends once, both causes are kept, and class A decides the outcome."""
    c = chain(sensor_faults=[{"fault": "wrong_role", "trigger": {"at_signal": 1}}])
    valid(c)
    c.drive(NAVIGATION)
    at = c.signal_sensor()
    t, s = withdrawn(c, at)
    c.forbid(t + 0.30)
    first = list(s.stop_evidence.cause_codes)
    ts, s = c.until(lambda s: "FLT-ROLE-SENSOR" in {f.code for f in s.latched_faults}, 6.0, "the lost role", after=at)
    e = s.stop_evidence
    assert set(e.cause_codes) == {"CND-PWR-INVALID", "FLT-ROLE-SENSOR"} and e.loss_class == e.CLASS_A_LATCHING, list(e.cause_codes)
    assert e.required_outcome.value == e.required_outcome.ABORTED_SAFETY and s.system_mode == S.MODE_FAULT_LATCHED
    evidence.set(first_cause=",".join(first), battery_to_role_s=round(ts - t, 3))
    time.sleep(1.0)
    r = c.up.call("clear", caller="operator_gateway", session_id=c.up.session, fault_codes=["FLT-ROLE-SENSOR"])
    assert not r.accepted, "the cause is still there"
    c.finish()


def test_critical_first_and_the_gap_after_it(chain):
    """OD-INC5-04, the other order: the battery is critical while the mission runs, then its records stop."""
    c = chain(sensor_faults=[battery.level(9.55, 1, 3.0), {"fault": "rate_change", "trigger": {"at_signal": 2}, "params": {"record": "B", "period_us": 60_000_000}}])
    valid(c)
    c.drive(NAVIGATION)
    at = c.signal_sensor()
    t, _ = withdrawn(c, at)
    c.forbid(t + 0.30)
    c.signal_sensor()
    lost(c, P.VALIDITY_STALE, at, 6.0)
    time.sleep(0.5)
    s = c.status()
    e = s.stop_evidence
    assert e.cause_codes[0] == "FLT-PWR-CRITICAL" and e.loss_class == e.CLASS_A_LATCHING and e.required_outcome.value == e.required_outcome.ABORTED_SAFETY
    assert c.latched() == {"FLT-PWR-CRITICAL"} and c.up.seen[POWER][-1][1].critical_latched
    c.finish()


# ------------------------------------------------------------------------------- ordered shutdown
ORDER = ["flush_records", "clean_marker", "notify_operator", "stop_pi", "stop_jetson"]


def shutdown(c, after=0.0, timeout_s=60.0):
    return c.until(lambda m: m.phase == m.PHASE_ENDED, timeout_s, "the end of the shutdown", "/safety/shutdown_status", after)[1]


@pytest.fixture
def owners(domain, run_dir):
    """The substitutes for the owners, by default all of them, each completing its step."""
    made = []

    def make(names=ORDER, **answers):
        made.append(Owners(domain, {n: DONE for n in names} | answers, run_dir / "owner-ledger.jsonl"))
        return made[-1]
    yield make
    for o in made:
        o.close()


def test_the_battery_policy_shuts_down_in_order(chain, owners, evidence):
    """V2-PWR-011, V2-OPS-008: a critical battery at its shutdown threshold ends the mission, and then every owner is asked once and in order; the notice
    says that the battery bus remains energized. The hosts are substitutes: nothing is stopped."""
    o = owners()
    c = chain(sensor_faults=[battery.level(9.2, 1)], coordinator=True)
    valid(c)
    c.drive(NAVIGATION)
    at = c.signal_sensor()
    t, s = withdrawn(c, at)
    c.forbid(t + 0.30)
    assert "FLT-PWR-CRITICAL" in s.stop_evidence.cause_codes
    done = shutdown(c)
    s = c.status()
    assert s.system_mode == S.MODE_SHUTTING_DOWN and s.shutdown_request and "battery" in s.shutdown_reason
    assert [x["owner"] for x in o.calls] == [x["owner"] for x in o.effects] == ORDER and [x["step"] for x in o.calls] == [1, 2, 3, 4, 5]
    assert all(x["t"] > t for x in o.calls) and len({(x["supervisor"], x["request"]) for x in o.calls}) == 1
    assert "The battery bus remains energized" in o.calls[2]["text"] and "The battery bus remains energized" in done.notice
    assert done.records_flushed and done.clean_marker_written and done.operator_notified and list(done.failures) == []
    assert c.status().stop_evidence.navigation_cancellation == s.stop_evidence.NAVIGATION_CANCEL_CONFIRMED
    for source in (NAVIGATION, MANUAL):
        assert not c.request(source).accepted
    time.sleep(1.5)
    assert len(o.calls) == 5, "nobody is asked twice"
    c.finish()
    evidence.set(revocation_to_flush_s=round(o.calls[0]["t"] - t, 3), flush_to_last_step_s=round(o.calls[-1]["t"] - o.calls[0]["t"], 3))


@pytest.mark.parametrize("case", ["flush-refused", "flush-silent", "no-owner"])
def test_an_operator_shutdown_with_a_failure_is_never_clean(chain, owners, case):
    """The operator asks during MANUAL driving, twice. A flush that is refused or never answered leaves no clean marker and is said to the operator; a missing
    owner is a failure of its step. The remaining steps still run."""
    names = [n for n in ORDER if not (case == "no-owner" and n == "stop_pi")]
    o = owners(names, **{"flush-refused": {"flush_records": (False, ("disk full",))}, "flush-silent": {"flush_records": None}, "no-owner": {}}[case])
    c = chain(coordinator=True)
    valid(c)
    c.drive(MANUAL)
    t = time.time()
    wrong = c.up.call("shutdown", caller="operator_gateway", session_id="another", operator_action_evidence="e2", reason="end of work")
    assert not wrong.accepted and c.status().shutdown_request == 0
    numbers = set()
    for _ in range(2):
        r = c.up.call("shutdown", caller="operator_gateway", session_id=c.up.session, operator_action_evidence="e2", reason="end of work")
        assert r.accepted and r.shutdown_request
        numbers.add(r.shutdown_request)
    assert len(numbers) == 1, "the second request is the first one"
    c.forbid(time.time() + 0.30)
    done = shutdown(c)
    asked = [x["owner"] for x in o.calls]
    failures = " ".join(done.failures)
    if case == "no-owner":
        assert asked == names and done.clean_marker_written and "stop of the Pi: no owner" in failures and len(done.failures) == 1
    else:
        assert asked == [n for n in ORDER if n != "clean_marker"] and not done.records_flushed and not done.clean_marker_written
        assert ("disk full" if case == "flush-refused" else "no answer in time") in failures and "clean-shutdown marker: not written" in failures
        assert "was not confirmed" in o.calls[1]["text"]
    assert "The battery bus remains energized" in done.notice and done.operator_notified and o.calls[0]["t"] > t
    c.finish()
