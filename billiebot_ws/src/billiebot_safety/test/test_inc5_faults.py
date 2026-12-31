"""E1: fault classification, its priorities, recovery and the requests that follow a loss of authority (#90; SW §23.5 to §23.7, §22.10, §15.8;
OD-INC5-01, -03, -04). The production decision core; every producer is a double (world.py)."""

import math

import pytest

from billiebot_interfaces import msg
from billiebot_safety import faults
from billiebot_safety import supervisor_core as core
from billiebot_safety.latches import LatchStore, State
from world import GW, MAN, NAV, World, configuration

A, B, RELEASED = 1, 2, 3
SAFETY, SYSTEM, CANCELED = 6, 7, 4
STEP = 0.1 + 0.011                                       # one evaluation of this world


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def latched(w):
    return set(w.s.state.latches)


# ------------------------------------------------------------------------------------------- one policy
DESIGN = {"A": """FLT-OP-STOP FLT-SUP-LOSS FLT-ROLE-MOTOR FLT-ROLE-SENSOR FLT-BASE-COMM FLT-BASE-RESTART FLT-BASE-NOMOTION FLT-BASE-TRACK
                  FLT-BASE-UNCMD FLT-ARB-PUBLISHER FLT-SUP-RESTART FLT-PWR-CRITICAL FLT-NAV-FOREIGN FLT-CFG""",
          "B": "CND-PWR-INVALID CND-CFG-EXPIRED CND-LOC CND-LIDAR CND-DOG-AWARENESS CND-PI-LINK CND-MISSION CND-CFG-MISSING",
          "C": "DEG-THERMAL DEG-ACOUSTIC DEG-STORE DEG-TIME DEG-IMU"}


def test_every_code_of_the_design_has_its_class_and_all_its_columns():
    expected = {c: k for k, codes in DESIGN.items() for c in codes.split()}
    assert {c: "?ABC"[x.cls] for c, x in faults.CODES.items()} == expected
    assert all(all((x.text, x.trigger, x.detection, x.recovery)) for x in faults.CODES.values())
    assert {k: (e.outcome, e.persistent) for k, e in faults.EFFECTS.items()} == {1: (SAFETY, True), 2: (SYSTEM, False), 3: (0, False)}
    o = msg.MissionOutcome
    assert (o.ABORTED_SAFETY, o.ABORTED_SYSTEM_FAILURE, o.CANCELED_BY_OPERATOR) == (SAFETY, SYSTEM, CANCELED)
    e, m = msg.StopEvidence, msg.MissionStatusV2
    assert (e.CLASS_A_LATCHING, e.CLASS_B_CONDITION, e.CLASS_RELEASED) == (A, B, RELEASED)
    assert [e.NAVIGATION_CANCEL_UNKNOWN, e.NAVIGATION_CANCEL_NOT_APPLICABLE, e.NAVIGATION_CANCEL_CONFIRMED, e.NAVIGATION_CANCEL_REQUESTED,
            e.NAVIGATION_CANCEL_REFUSED, e.NAVIGATION_CANCEL_NOT_CONFIRMED] == list(range(6))
    assert (m.FOREIGN_GOAL_NONE, m.FOREIGN_GOAL_ACTIVE, m.CANCEL_CONFIRMED, m.CANCEL_REFUSED) == (1, 2, 1, 2)
    assert msg.StoreStatus.STATE_READY == core.STORE_READY


def test_no_text_calls_the_stop_an_emergency_stop_or_claims_power():
    text = " ".join(x.text.lower() for x in faults.CODES.values())
    assert "emergency" not in text and "power removed" not in text and "software stop" in text


@pytest.mark.parametrize("code", faults.LATCHING)
def test_every_latching_code_revokes_and_ends_a_mission_for_safety(w, code):
    w.moving(NAV)
    w.s.latch(w.t, code, "test")
    s = w.s.stop
    assert w.s.mode == core.FAULT_LATCHED and not w.s.lease().grants_motion() and (s.codes, s.cls, s.outcome, s.mission) == ([code], A, SAFETY, "mission-1")


@pytest.mark.parametrize("code", ["", "FLT-OP-STOP", "FLT-NOT-KNOWN", "x" * 5000, "CND-PWR-INVALID", "DEG-STORE", "\n", "ƒ", "FLT-NAV-FOREIGN"])
@pytest.mark.parametrize("caller", ["", "anyone"])
def test_a_stop_is_accepted_whatever_code_it_names(w, code, caller):
    w.moving(MAN)
    w.s.request_stop(caller, "", code, w.t)
    assert not w.s.authorized and latched(w) == {code if code in faults.LATCHING else core.FLT_STOP}


def test_a_latched_code_of_another_version_is_never_cleared(tmp_path):
    from billiebot_safety.latches import Latch
    LatchStore(tmp_path).save(State({"FLT-FUTURE": Latch("FLT-FUTURE", 1, "r", "d")}, 5))
    w = World(tmp_path, fresh_store=False)
    w.identity()
    w.run(1.0)
    _, sid, _ = w.s.open_session(GW, "click", w.t)
    w.run(1.0)
    assert w.s.clear(GW, sid, ["FLT-FUTURE"], w.t)[1] == [("FLT-FUTURE", "no recovery is defined for this code")] and latched(w) == {"FLT-FUTURE"}


# --------------------------------------------------------------------- battery status and measurement (OD-INC5-01)
def status(w, at, seq=None, measurement=None, **over):
    """A power status now, about the measurement taken at `at`."""
    w.power_n = w.power_n + 1 if seq is None else seq
    m = msg.PowerStatus(validity=1, calibration_basis=1, calibrated=True, policy_established=True, history_established=True, policy_state=1,
                        measurement_age=w.t - at, filtered_voltage=11.8, instance_id=w.monitor, status_sequence=w.power_n, measurement_known=True,
                        measurement_instance="sensor-1", measurement_generation=1, measurement_sequence=measurement or round(at * 1000))
    for k, v in over.items():
        setattr(m, k, v)
    w.s.on_power(w.stamp(m, at), w.t)


def until_end(w, limit=3.0):
    t0 = w.t
    while w.s.authorized and w.t < t0 + limit:
        w.run(0.01)
    return w.t


@pytest.mark.parametrize("source", [MAN, NAV])
def test_repeating_a_status_does_not_keep_its_measurement_alive(w, source):
    """Statuses at 5 Hz about one measurement: authority ends 1.0 s after the measurement and one evaluation, and the last lease 0.30 s later."""
    w.moving(source)
    w.silent.add("power")
    at = w.t
    while w.s.authorized and w.t < at + 3.0:
        status(w, at)
        for _ in range(20):
            w.run(0.01)
            if not w.s.authorized:
                break
    assert 1.0 < w.t - at <= 1.0 + STEP and "s old (limit 1 s)" in w.s.stop.cause and latched(w) == set()
    last = max(t for t, x in w.leases if x.grants_motion())
    assert last + w.s.cfg.timing["validity"] - at <= 1.4 + 1e-6


def test_a_lying_age_cannot_hide_an_old_stamp_and_a_stamp_cannot_hide_a_stated_age(w):
    for over in (dict(measurement_age=0.0), dict()):
        w.moving(MAN) if not w.s.session else w.request(MAN)
        w.silent.add("power")
        t0 = w.t
        status(w, t0 - 0.9, **over)
        assert until_end(w) - t0 <= 0.1 + STEP
        w.silent.clear()
        w.run(1.0)
    assert w.request(MAN)[0]
    t0 = w.t
    w.silent.add("power")
    status(w, t0, measurement_age=0.9)
    assert until_end(w) - t0 <= 0.1 + STEP


@pytest.mark.parametrize("over", [dict(measurement_age=math.nan), dict(measurement_age=-0.1), dict(measurement_known=False), dict(history_established=False),
                                  dict(validity=2), dict(validity=4)])
def test_a_status_without_a_usable_measurement_ends_authority_in_the_same_call(w, over):
    w.moving(MAN)
    status(w, w.t - 0.1, **over)
    assert not w.s.authorized and (w.s.stop.codes, w.s.stop.cls) == (["CND-PWR-INVALID"], B) and latched(w) == set()


@pytest.mark.parametrize("step", [-3600.0, 3600.0])
def test_a_clock_that_is_set_leaves_no_usable_date_until_new_measurements_come(w, step):
    """The stamp of a measurement taken before the step is an hour old or an hour ahead; the age the monitor states looks perfect."""
    w.moving(MAN)
    at = w.t - step                                          # as the new clock reads the old stamp
    w.wall0 += step
    status(w, at, measurement=77, measurement_age=0.05)
    assert not w.s.authorized and "C5" in w.failed(MAN)
    w.run(9.0)                                               # producers whose stamps went back need their watchdogs to expire first
    assert w.request(MAN) == (True, []), "new measurements have usable stamps again"


def test_a_duplicate_or_reordered_status_is_not_evidence(w):
    w.moving(MAN)
    w.silent.add("power")
    at = w.t
    status(w, at)
    n = w.power_n
    w.run(0.5)
    for seq in (n, n - 1, 1):
        status(w, w.t, seq=seq)
    w.power_n = n
    assert 1.0 < until_end(w) - at <= 1.0 + STEP


def test_a_loss_between_two_statuses_is_seen_and_does_not_heal(w):
    w.moving(MAN)
    w.over["power"]["validity_losses"] = 1
    w.run(0.21)
    assert not w.s.authorized and "was lost and has returned" in w.s.stop.cause and w.s.stop.cls == B and latched(w) == set()
    w.run(3.0)
    assert not w.s.authorized and w.request(MAN)[0]


def test_a_restarted_monitor_ends_authority_and_its_first_status_is_only_a_reference(w):
    w.moving(MAN)
    w.monitor, w.power_n = "monitor-2", 0
    w.due["power"] = w.t
    w.run(0.01)
    assert not w.s.authorized and "monitor was restarted" in w.s.stop.cause and "C5" in w.failed(MAN)
    w.run(0.6)
    assert w.request(MAN)[0]


def test_silence_of_the_status_alone_is_bounded_by_the_measurement(w):
    """The independent path: 2.0 s of the status would end it too, later."""
    w.moving(MAN)
    w.silent.add("power")
    at = w.t
    status(w, at)
    assert until_end(w) - at <= 1.0 + STEP
    assert w.s.power.fresh(w.t), "the status itself is still within its 2.0 s"


# --------------------------------------------------------------------------------- class A and class B together (OD-INC5-04)
def test_an_isolated_battery_gap_is_class_b(w):
    w.moving(NAV)
    w.silent.add("power")
    until_end(w)
    w.run(5.0)
    s = w.s.stop
    assert (s.codes, s.cls, s.outcome) == (["CND-PWR-INVALID"], B, SYSTEM) and latched(w) == set() and w.s.mode == core.MONITORING


def test_battery_first_then_the_device(w):
    """The whole driver falls silent: the measurement ends first, the status watchdog of the device later."""
    w.moving(NAV)
    w.silent |= {"power", "sensor"}
    until_end(w)
    assert (w.s.stop.codes, w.s.stop.outcome) == (["CND-PWR-INVALID"], SYSTEM)
    w.run(3.2)
    s = w.s.stop
    assert latched(w) == {core.FLT_ROLE_SENSOR} and (s.codes, s.cls, s.outcome) == (["CND-PWR-INVALID", core.FLT_ROLE_SENSOR], A, SAFETY)
    assert "after authority ended for the battery" in w.s.state.latches[core.FLT_ROLE_SENSOR].detail


def test_device_first_then_the_battery(w):
    w.moving(NAV)
    w.over["sensor"]["link_state"] = 4
    w.due["sensor"] = w.t
    w.over["power"].update(validity=4, filtered_voltage=math.nan)
    w.run(0.4)
    s = w.s.stop
    assert latched(w) == {core.FLT_ROLE_SENSOR} and s.cls == A and s.outcome == SAFETY and core.FLT_ROLE_SENSOR in s.codes


def test_both_in_one_evaluation_keep_both_causes(w):
    w.moving(NAV)
    w.s.sensor.value.link_state = 4
    status(w, w.t - 0.1, validity=4)
    s = w.s.stop
    assert set(s.codes) == {"CND-PWR-INVALID", core.FLT_ROLE_SENSOR} and s.cls == A and s.outcome == SAFETY


def test_a_device_lost_long_afterwards_is_another_event(w):
    w.moving(MAN)
    w.silent.add("power")
    until_end(w)
    w.run(3.5)
    w.silent.add("sensor")
    w.run(5.0)
    assert latched(w) == set() and w.s.stop.codes == ["CND-PWR-INVALID"]


def test_critical_and_invalid_together_latch(w):
    w.moving(NAV)
    w.over["power"].update(validity=3, critical_latched=True, policy_state=3, filtered_voltage=math.nan)
    w.run(0.3)
    assert latched(w) == {core.FLT_POWER} and w.s.stop.outcome == SAFETY


# ------------------------------------------------------------------------------------------------- foreign goal
def test_a_foreign_goal_latches_and_needs_an_affirmative_end(w):
    w.moving(NAV)
    w.over["mission"].update(foreign_goal=2, foreign_goal_id="goal-7")
    w.run(0.6)
    assert latched(w) == {core.FLT_FOREIGN} and "goal-7" in w.s.state.latches[core.FLT_FOREIGN].detail and w.s.stop.outcome == SAFETY
    for over in (dict(foreign_goal=2), dict(foreign_goal=0, foreign_goal_id="")):
        w.over["mission"].update(over)
        w.run(1.0)
        assert w.s.clear(GW, w.sid, [core.FLT_FOREIGN], w.t)[0] == []
    w.over["mission"].clear()
    w.run(1.0)
    w.silent.add("mission")
    w.run(3.5)
    assert w.s.clear(GW, w.sid, [core.FLT_FOREIGN], w.t)[0] == [], "the statement is not current"
    w.silent.clear()
    w.run(1.5)
    assert w.s.clear(GW, w.sid, [core.FLT_FOREIGN], w.t)[0] == [core.FLT_FOREIGN] and w.s.mode == core.MONITORING
    w.run(2.0)
    assert not w.s.authorized


def test_a_foreign_goal_latches_without_authority_and_again_after_a_clear(w):
    w.ready()
    for _ in range(2):
        w.over["mission"]["foreign_goal"] = 2
        w.run(0.6)
        assert latched(w) == {core.FLT_FOREIGN}
        w.over["mission"].clear()
        w.run(1.0)
        assert w.s.clear(GW, w.sid, [core.FLT_FOREIGN], w.t)[0]


# ----------------------------------------------------------------------------- navigation cancellation (SW §22.10)
def answer(w, result, request=None, epoch=None):
    w.over["mission"].update(cancellation_result=result, cancellation_request=w.s.stop.request if request is None else request,
                             supervisor_epoch=w.s.epoch if epoch is None else epoch)
    w.due["mission"] = w.t


@pytest.mark.parametrize("result, state", [(1, core.CANCEL_CONFIRMED), (2, core.CANCEL_REFUSED)])
def test_the_cancellation_is_asked_with_the_revocation_and_its_answer_reported(w, result, state):
    w.moving(NAV)
    w.s.request_stop("x", "", "", w.t)
    s = w.s.stop
    assert not w.s.lease().grants_motion() and s.cancellation == core.CANCEL_REQUESTED and s.request == 1
    for wrong in (dict(request=2), dict(epoch=1), dict(request=0)):
        answer(w, result, **wrong)
        w.run(0.05)
        assert s.cancellation == core.CANCEL_REQUESTED
    answer(w, result)
    w.run(0.05)
    assert s.cancellation == state and s.cessation in (core.CESS_PENDING, core.CESS_CONFIRMED)


def test_a_missing_answer_is_reported_and_a_late_one_still_counts(w):
    w.moving(NAV)
    w.s.request_stop("x", "", "", w.t)
    w.run(2.9)
    assert w.s.stop.cancellation == core.CANCEL_REQUESTED and w.s.stop.cessation == core.CESS_CONFIRMED
    w.run(0.2)
    assert w.s.stop.cancellation == core.CANCEL_NOT_CONFIRMED
    answer(w, 1)
    w.run(0.05)
    assert w.s.stop.cancellation == core.CANCEL_CONFIRMED


def test_an_answer_to_an_earlier_request_is_not_taken_for_the_next(w):
    w.moving(NAV)
    w.s.release_motion(NAV, w.sid, "mission-1", "end", w.t)
    answer(w, 1)
    w.run(0.6)
    assert w.s.stop.cancellation == core.CANCEL_CONFIRMED and (w.s.stop.cls, w.s.stop.outcome) == (RELEASED, 0)
    assert w.request(NAV)[0]
    w.s.request_stop("x", "", "", w.t)
    w.run(0.6)
    assert w.s.stop.request == 2 and w.s.stop.cancellation == core.CANCEL_REQUESTED


def test_a_manual_end_asks_for_no_cancellation(w):
    w.moving(MAN)
    w.s.request_stop("x", "", "", w.t)
    assert (w.s.stop.cancellation, w.s.stop.request, w.s.stop.outcome) == (core.CANCEL_NOT_APPLICABLE, 0, 0)


# -------------------------------------------------------------------------------------------- recovery of other codes
def test_a_supervisor_restart_needs_a_current_statement_of_a_mission_manager_that_has_spoken(w):
    w.moving(MAN)
    w.s.save()
    w.start()
    w.run(1.5)
    ok, w.sid, _ = w.s.open_session(GW, "click", w.t)
    w.run(1.0)
    w.over["mission"]["mission_active"] = True
    w.run(1.0)
    assert "still executing" in w.s.clear(GW, w.sid, [core.FLT_SUP_RESTART], w.t)[1][0][1]
    w.over["mission"]["mission_active"] = False
    w.silent.add("mission")
    w.run(3.6)
    assert "not current" in w.s.clear(GW, w.sid, [core.FLT_SUP_RESTART], w.t)[1][0][1]


def test_configuration_latch_is_not_cleared_while_the_override_is_expired(tmp_path):
    w = World(tmp_path, configuration(override_expires=1.8e9 + 5.0))
    w.ready()
    w.s.latch(w.t, core.FLT_CFG, "test")
    w.run(5.0)
    assert "expired" in w.s.clear(GW, w.sid, [core.FLT_CFG], w.t)[1][0][1]


def test_partial_clear_of_concurrent_faults(w):
    w.moving(NAV)
    w.s.request_stop("a", "", "", w.t)
    w.over["mission"]["foreign_goal"] = 2
    w.run(0.6)
    assert latched(w) == {core.FLT_STOP, core.FLT_FOREIGN}
    cleared, refused, _ = w.s.clear(GW, w.sid, [core.FLT_STOP, core.FLT_FOREIGN], w.t)
    assert cleared == [core.FLT_STOP] and refused[0][0] == core.FLT_FOREIGN and w.s.mode == core.FAULT_LATCHED and not w.request(MAN)[0]


# --------------------------------------------------------------------------------------------- shutdown (SW §15.8)
def test_the_battery_policy_requests_the_shutdown_after_the_latch(w):
    w.moving(NAV)
    w.over["power"].update(policy_state=4, critical_latched=True)
    w.run(0.3)
    assert w.s.mode == core.SHUTTING_DOWN and latched(w) == {core.FLT_POWER} and w.s.shutdown_id and "battery policy" in w.s.shutdown_reason
    assert w.s.stop.outcome == SAFETY and w.s.stop.cancellation == core.CANCEL_REQUESTED and not w.s.lease().grants_motion()


def test_the_operator_requests_a_shutdown_and_nothing_follows_it(w):
    w.moving(NAV)
    for caller, sid, evidence in (("x", w.sid, "click"), (GW, "old", "click"), (GW, w.sid, "")):
        assert not w.s.request_shutdown(caller, sid, evidence, "", w.t)[0] and w.s.authorized
    assert w.s.request_shutdown(GW, w.sid, "click", "end of day", w.t) == (True, [])
    assert w.s.mode == core.SHUTTING_DOWN and (w.s.stop.outcome, w.s.stop.cancellation) == (CANCELED, core.CANCEL_REQUESTED)
    number, reason = w.s.shutdown_id, w.s.shutdown_reason
    assert w.s.request_shutdown(GW, w.sid, "click", "again", w.t)[0] and number and (w.s.shutdown_id, w.s.shutdown_reason) == (number, reason)
    w.run(3.0)
    assert not w.request(MAN)[0] and not w.request(NAV)[0] and w.s.mode == core.SHUTTING_DOWN


def test_the_end_of_the_process_is_no_request_to_shut_the_hosts_down(w):
    w.moving(NAV)
    w.s.shutdown(w.t)
    assert w.s.mode == core.SHUTTING_DOWN and w.s.shutdown_id == 0 and w.s.stop.outcome == SYSTEM


# ------------------------------------------------------------------------------------------------------- class C
def supporting(w, **bad):
    """Every supporting function reports; bad: code -> a change that spoils it."""
    w.node("thermal_camera", host="pi", state=bad.get("DEG-THERMAL", 1))
    w.node("acoustic_monitor", host="pi", state=bad.get("DEG-ACOUSTIC", 1))
    for k in range(2):                                                       # the first retained message is only a reference
        w.t += 0.01
        w.s.on_store_status(w.stamp(msg.StoreStatus(store_state=bad.get("DEG-STORE", 1))), w.t)
    w.s.on_host_status(w.stamp(msg.HostStatus(host="pi", reference_host="jetson", clock_offset_valid=True, clock_offset=bad.get("DEG-TIME", 0.02))), w.t)
    w.sensor_n += 1
    m = msg.SensorNanoStatus(link_state=3, instance_id=w.sensor_driver, status_sequence=w.sensor_n, self_check_valid=True, bno_ok=bad.get("DEG-IMU", True), streams=[msg.SensorRecordStatus(record_type="I", fresh=True)])
    m.role_verification.value = 2
    w.s.on_sensor_status(w.stamp(m), w.t)


@pytest.mark.parametrize("code, value", [("DEG-THERMAL", 4), ("DEG-ACOUSTIC", 2), ("DEG-STORE", 3), ("DEG-TIME", 0.0201), ("DEG-TIME", -0.0201),
                                         ("DEG-TIME", math.nan), ("DEG-IMU", False)])
def test_degradation_is_reported_and_moves_no_authority(w, code, value):
    w.moving(NAV)
    for _ in range(2):
        w.run(0.05)
        supporting(w)
    assert w.s.degraded(w.t) == []
    w.run(0.05)
    supporting(w, **{code: value})
    assert [x.split(":")[0] for x in w.s.degraded(w.t)] == [code]
    w.run(1.0)
    assert w.s.mode == core.MISSION and latched(w) == set()


def test_a_function_that_never_reported_is_not_called_available(w):
    w.moving(MAN)
    assert [x.split(":")[0] for x in w.s.degraded(w.t)] == ["DEG-ACOUSTIC", "DEG-STORE", "DEG-TIME", "DEG-IMU"] and w.s.authorized
