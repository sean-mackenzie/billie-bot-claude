"""E1: supervisor state machine, C1 to C14, faults and recovery (SW §23.4 to §23.7; SVO-SAF-006, -011, -012, -015; #88, #73)."""

import itertools
import math
from dataclasses import replace

import pytest

from billiebot_base.authorization import ENV_MANUAL, ENV_NEAR_DOG, ENV_NORMAL, ENV_ZERO
from billiebot_interfaces import msg
from billiebot_safety import supervisor_core as core
from billiebot_safety.eligibility import Eligibility
from billiebot_safety.latches import FILE
from world import GW, HOST, MAN, MM, NAV, PEER, World, configuration, lost_after

CYCLE = 0.1


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def latched(w):
    return set(w.s.state.latches)


# ------------------------------------------------------------------------------------- control
@pytest.mark.parametrize("source, mode, envelope", [(NAV, core.MISSION, ENV_NORMAL), (MAN, core.MANUAL, ENV_MANUAL)])
def test_control_an_explicit_request_authorizes_one_source(w, source, mode, envelope):
    w.ready()
    assert not w.s.lease().grants_motion() and w.failed(source, True) == set()
    assert w.request(source) == (True, [])
    first = w.s.lease()
    assert w.s.mode == mode and first.grants_motion() and first.problem() is None and first.source == source
    assert (first.envelope.envelope_id, first.validity, first.session_id) == (envelope, 0.30, w.sid)
    w.run(20.0)
    assert w.s.mode == mode and not latched(w)


def test_the_constants_are_those_of_the_messages():
    B, S, P = msg.BaseStatus, msg.SafetyStatus, msg.PowerStatus
    assert (B.STATE_CLOSED, B.STATE_BOOT_WAIT, B.STATE_VERIFYING, B.STATE_INHIBITED, B.STATE_ACTIVE, B.STATE_FAULT_COMM, B.STATE_FAULT_RESET,
            B.STATE_FAULT_ROLE) == (core.B_CLOSED, core.B_BOOT, core.B_VERIFYING, core.B_INHIBITED, core.B_ACTIVE, core.B_COMM, core.B_RESET, core.B_ROLE)
    assert [getattr(S, f"MODE_{n}") for n in core.MODE_NAMES] == list(range(6))
    assert (msg.RoleVerification.VERIFIED, msg.RoleVerification.FAILED, msg.SensorNanoStatus.LINK_STREAMING) == (
        core.ROLE_VERIFIED, core.ROLE_FAILED, core.LINK_STREAMING)
    assert (P.VALIDITY_VALID, P.CALIBRATION_BASIS_ACCEPTED, P.POLICY_NORMAL, P.POLICY_WARNING, P.POLICY_CRITICAL, P.POLICY_SHUTDOWN_REQUESTED) == (
        core.POWER_VALID, core.BASIS_ACCEPTED, core.POLICY_NORMAL, core.POLICY_WARNING, core.POLICY_CRITICAL, core.POLICY_SHUTDOWN)
    A, E = msg.AuthorizationCondition, msg.StopEvidence
    assert (A.STATE_UNKNOWN, A.STATE_SATISFIED, A.STATE_NOT_SATISFIED, A.STATE_NOT_APPLICABLE) == (
        core.UNKNOWN, core.SATISFIED, core.NOT_SATISFIED, core.NOT_APPLICABLE)
    assert (E.CESSATION_NOT_EVALUATED, E.CESSATION_PENDING, E.CESSATION_CONFIRMED, E.CESSATION_NOT_CONFIRMED, E.CESSATION_CONFIRMATION_UNAVAILABLE) == (
        core.CESS_NONE, core.CESS_PENDING, core.CESS_CONFIRMED, core.CESS_CONTINUES, core.CESS_UNAVAILABLE)
    assert (E.NAVIGATION_CANCEL_UNKNOWN, E.NAVIGATION_CANCEL_NOT_APPLICABLE) == (core.CANCEL_UNKNOWN, core.CANCEL_NOT_APPLICABLE)
    assert (msg.NodeStatus.STATE_READY, msg.NodeStatus.STATE_DEGRADED, msg.DogStateV2.PRESENCE_UNKNOWN) == (
        core.NODE_READY, core.NODE_DEGRADED, core.PRESENCE_UNKNOWN)


# ------------------------------------------------------------------------------- start and standby
def test_every_epoch_begins_without_authority_and_nothing_starts_by_itself(w):
    first = [w.s.lease() for _ in range(3)]
    assert [x.sequence for x in first] == [1, 2, 3] and not any(x.grants_motion() for x in first)
    assert all(x.validity == 0.0 and x.source == 0 and x.envelope.envelope_id == 0 for x in first)
    w.ready()
    w.run(10)
    assert w.s.mode == core.MONITORING and not any(x.grants_motion() for _, x in w.leases)


def test_a_request_during_starting_is_refused(w):
    assert "STARTING" in "".join(w.s.request_motion(MM, NAV, "s", "m", *w.now())[1])


def test_a_new_grant_needs_three_standby_messages_after_the_last_one(w):
    w.moving(MAN)
    w.s.release_motion(MAN, w.sid, "", "", w.t)
    for n in range(3):
        ok, why = w.request(MAN)
        assert not ok and "still being distributed" in why[0]
        assert not w.s.lease().grants_motion()
    assert w.request(MAN)[0]


# ------------------------------------------------------------------- truth table C1 to C14
def _c1(w): w.over["heartbeat"]["session_id"] = "other"; w.silent.add("heartbeat"); w.run(2.1)
def _c2(w): w.s.request_stop("x", "test", "", w.t)
def _c3(w): w.over["sensor"]["link_state"] = 4; w.run(1.1)
def _c4(w): w.over["base"]["odometry_discontinuity"] = True; w.run(0.1)
def _c5(w): w.over["power"]["calibration_basis"] = 0; w.run(0.3)
def _c6(w): w.s.cfg = replace(w.s.cfg, eligibility=Eligibility({NAV: ("no",), MAN: ("no",)}, None, ("map-1",)))
def _c7(w): w.s._expired = True
def _c8(w): w.command_publishers = []; w.run(0.2)
def _c9(w): w.over["mission"]["mission_active"] = False; w.run(0.6)
def _c10(w): w.over["location"]["initial_pose_confirmed"] = False; w.run(0.6)
def _c11(w): w.over["costmaps"]["local_current"] = False; w.run(0.6)
def _c12(w): w.over["dog"]["presence"] = 0; w.run(0.3)
def _c13(w): w.positions = [(0.5, 0.0, 0.0)]; w.run(0.3)
def _c14(w): w.silent.add("peer"); w.run(3.1)


BREAK = {f"C{i}": f for i, f in enumerate((_c1, _c2, _c3, _c4, _c5, _c6, _c7, _c8, _c9, _c10, _c11, _c12, _c13, _c14), 1)}
NAVIGATION_ONLY = {"C9", "C10", "C11", "C12", "C14"}


@pytest.mark.parametrize("cid", BREAK)
def test_each_condition_alone_refuses_a_request(w, cid):
    w.ready()
    BREAK[cid](w)
    assert w.failed(NAV) == {cid}
    ok, why = w.request(NAV)
    assert not ok and why
    applies = cid not in NAVIGATION_ONLY
    assert (cid in w.failed(MAN)) == applies
    ok, why = w.request(MAN)
    if cid == "C13":                                     # eligible for a lease, no permission to move (OD-INC4-03)
        assert ok and w.s.lease().envelope.envelope_id == ENV_ZERO
    else:
        assert ok != applies


def test_every_combination_of_conditions(w):
    """2^14 combinations for both sources: a request is accepted only when each applicable condition is met."""
    w.ready()
    names = [f"C{i}" for i in range(1, 15)]
    s = w.s
    accepted = {NAV: 0, MAN: 0}
    for bits in itertools.product((True, False), repeat=14):
        met = dict(zip(names, bits))
        for source in (NAV, MAN):
            rows = [core.Condition(c, core.NOT_APPLICABLE if source == MAN and c in NAVIGATION_ONLY else core.SATISFIED if met[c] else core.NOT_SATISFIED,
                                   reason=c) for c in names]
            s.conditions = lambda *a, **k: rows
            s.hold.active = not met["C13"]
            s.mode, s._standby, s.source, s.mission = core.MONITORING, 3, 0, ""
            s.save = lambda: True
            ok, _ = w.request(source)
            required = [c for c in names if not (source == MAN and c in NAVIGATION_ONLY | {"C13"})]
            assert ok == all(met[c] for c in required), (source, met)
            if ok:
                assert (s.envelope.envelope_id == ENV_ZERO) == (not met["C13"])
                accepted[source] += 1
    assert accepted == {NAV: 1, MAN: 2**6}


def test_unknown_evidence_counts_as_failed(w):
    s = w.s
    states = {c.cid: c.state for c in s.conditions(NAV, w.t)}
    assert set(c for c, v in states.items() if v == core.SATISFIED) <= {"C2", "C6", "C13"}
    assert {states[c] for c in ("C3", "C4", "C5", "C7", "C8", "C9", "C10", "C11", "C12", "C14")} == {core.UNKNOWN}


# ------------------------------------------------------------------ late inputs (SVO-SAF-015)
LATE = [("heartbeat", 2.0, core.FLT_SUP_LOSS), ("base", 0.5, core.FLT_COMM), ("sensor", 3.0, core.FLT_ROLE_SENSOR),
        ("power", 0.9, None),          # the measurement (1.0 s, 0.1 s old at receipt), before the status (2.0 s): OD-INC5-01
       
        ("graph", 1.0, core.FLT_PUBLISHER), ("mission", 3.0, None), ("scan", 0.48, None), ("dog", 1.0, None), ("ekf", 0.19, None),
        ("transform", 0.18, None), ("peer", 3.0, None), ("pose", 1.95, None), ("location", 3.0, None), ("costmaps", 2.5, None)]


@pytest.mark.parametrize("what, limit, code", LATE, ids=[x[0] for x in LATE])
def test_a_late_input_ends_authority_within_its_limit_and_one_cycle(w, what, limit, code):
    """Latencies and stated ages at receipt (0.01 to 0.5 s in this world) count towards the limit."""
    w.moving(NAV)
    t = lost_after(w, what, limit)
    assert limit - 1e-6 <= t <= limit + CYCLE + 0.0101, t
    assert w.s.mode == (core.FAULT_LATCHED if code else core.MONITORING) and latched(w) == ({code} if code else set())
    w.silent.clear()
    w.run(8.0)
    assert not w.s.authorized and not any(x.grants_motion() for t0, x in w.leases if t0 > w.t - 7.9)      # nothing resumes


@pytest.mark.parametrize("what", ["mission", "scan", "dog", "ekf", "transform", "peer", "pose", "location", "costmaps"])
def test_navigation_evidence_does_not_affect_manual_driving(w, what):
    w.moving(MAN)
    w.silent.add(what)
    w.run(6.0)
    assert w.s.mode == core.MANUAL


@pytest.mark.parametrize("dt, met", [(-0.001, True), (0.0, True), (0.001, False)])
def test_exact_age_limits(w, dt, met):
    w.moving(NAV)
    s = w.s
    for watch, cid in ((s.base, "C4"), (s.sensor, "C3"), (s.power, "C5"), (s.scan, "C11"), (s.dog, "C12"), (s.missions, "C9"), (s.peer, "C14"),
                       (s.graph, "C8"), (s.pose, "C10"), (s.session.heartbeat, "C1")):
        before, watch._acquired = watch._acquired, w.t - watch.limit - dt
        measurement, s.base.value.measurement_age = s.base.value.measurement_age, 0.0
        s.dog.value.presence_time.age = 0.0
        assert (cid not in w.failed(NAV)) == met, (cid, dt)
        watch._acquired, s.base.value.measurement_age = before, measurement


# ------------------------------------------------------------------------------- C3, C4, C8 and the base faults
@pytest.mark.parametrize("over, code", [
    (dict(driver_state=core.B_COMM), core.FLT_COMM), (dict(driver_state=core.B_RESET), core.FLT_RESTART), (dict(resets_detected=1), core.FLT_RESTART),
    (dict(driver_state=core.B_ROLE), core.FLT_ROLE_MOTOR), (dict(role_verification__value=3), core.FLT_ROLE_MOTOR),
    (dict(no_motion_events=1), core.FLT_NO_MOTION), (dict(no_motion=[False, True]), core.FLT_NO_MOTION),
    (dict(tracking_events=1), core.FLT_TRACK), (dict(tracking_fault=[True, False]), core.FLT_TRACK),
    (dict(uncommanded_events=1), core.FLT_UNCOMMANDED), (dict(uncommanded_motion=[True, True]), core.FLT_UNCOMMANDED),
    (dict(publisher_conflicts=1), core.FLT_PUBLISHER)])
@pytest.mark.parametrize("moving", [True, False])
def test_driver_faults_latch_in_every_mode(w, over, code, moving):
    w.moving(NAV) if moving else w.ready()
    w.over["base"].update(over)
    w.due["base"] = w.t
    w.run(0.01)
    assert code in latched(w) and w.s.mode == core.FAULT_LATCHED and not w.s.lease().grants_motion()


def test_fault_texts_state_their_ambiguity_and_the_needed_action(w):
    assert all(x in core.TEXT[core.FLT_NO_MOTION] for x in ("not sensed", "stall", "encoder path", "dead band"))
    assert "cannot remove motor power" in core.TEXT[core.FLT_UNCOMMANDED] and "physical intervention" in core.TEXT[core.FLT_UNCOMMANDED]
    assert not any("emergency" in x.lower() for x in core.TEXT.values())


def test_a_short_event_between_two_statuses_is_latched_once(w):
    w.ready()
    w.over["base"]["tracking_events"] = 1                # raised and gone again: only the count shows it
    w.run(0.1)
    assert latched(w) == {core.FLT_TRACK}
    assert w.s.clear(GW, w.sid, [core.FLT_TRACK], w.t)[0] == [core.FLT_TRACK]
    w.run(1.0)
    assert latched(w) == set() and w.s.mode == core.MONITORING
    w.over["base"]["tracking_events"] = 2
    w.run(0.1)
    assert latched(w) == {core.FLT_TRACK}


def test_a_restarted_driver_latches_and_initialization_does_not(w):
    w.over["base"].update(driver_state=core.B_BOOT, role_verification__value=0, measured_valid=False)
    w.run(3.0)
    assert latched(w) == set() and {c.cid: c.state for c in w.s.conditions(MAN, w.t)}["C3"] == core.UNKNOWN
    w.over["base"].clear()
    w.ready()
    w.driver = "driver-2"
    w.run(0.1)
    assert latched(w) == {core.FLT_RESTART} and "restarted" in w.s.state.latches[core.FLT_RESTART].detail


@pytest.mark.parametrize("change", ["second", "replaced", "gone", "restarted", "second lease publisher"])
def test_publisher_faults(w, change):
    w.moving(NAV)
    if change == "restarted":
        w.arbiter = "arbiter-2"
        w.due["nodes"] = w.t
    elif change == "second lease publisher":
        w.lease_publishers = 2
    else:
        w.command_publishers = {"second": ["gid-1", "gid-2"], "replaced": ["gid-2"], "gone": []}[change]
    w.run(0.11)
    assert latched(w) == {core.FLT_PUBLISHER}
    if change in ("second", "gone", "second lease publisher"):
        cleared, refused, _ = w.s.clear(GW, w.sid, [core.FLT_PUBLISHER], w.t)
        assert not cleared and "publishers" in refused[0][1]


def test_feedback_that_returns_after_the_confirmation_time_confirms_or_contradicts_the_stop(tmp_path):
    """Found end to end (INC-4): a restarted driver's first sample of still wheels was taken for motion that did not cease."""
    for cpf, latched_codes in ((0.0, set()), (5.0, {core.FLT_UNCOMMANDED})):
        w = World(tmp_path / str(cpf)).moving()
        assert w.s.release_motion(NAV, w.sid, "mission-1", "", w.t)[0]
        w.silent.add("base")
        w.run(4.0)
        assert w.s.stop.cessation == core.CESS_UNAVAILABLE and not w.s.state.latches
        w.silent.discard("base")
        w.over["base"] = {"measured_cpf": [cpf, cpf]}
        w.run(0.3)
        assert set(w.s.state.latches) == latched_codes
        assert w.s.stop.cessation == (core.CESS_CONTINUES if latched_codes else core.CESS_CONFIRMED)


def test_an_arbiter_that_falls_silent_latches_before_dds_notices(w):
    """Its endpoint stays discoverable for the DDS lease (10 s) after a crash."""
    w.moving()
    after = lost_after(w, "output", 1.0)
    assert 1.0 < after <= 1.0 + 0.1 + 0.02 and set(w.s.state.latches) == {core.FLT_PUBLISHER}
    assert "arbiter output" in w.s.state.latches[core.FLT_PUBLISHER].detail


@pytest.mark.parametrize("who", ["driver", "arbiter"])
def test_no_grant_and_no_clear_while_a_receiver_sees_a_second_publisher(w, who):
    """Found end to end (INC-4): only the receivers know the endpoint of a crashed supervisor. A grant would move nothing."""
    text = "FLT-ARB-PUBLISHER: 2 publishers on /safety/motion_authorization"
    w.ready()
    if who == "driver":
        w.over["base"] = {"reasons": [text]}
        w.run(0.1)
    else:
        w.silent.add("nodes")
        w.node("motion_arbiter", instance=w.arbiter, reasons=[text])
    ok, why = w.request(MAN)
    assert not ok and any(x.startswith("C8: ") and who in x for x in why)
    w.s.latch(w.t, core.FLT_PUBLISHER, "test")
    assert "second publisher" in w.s.clear(GW, w.sid, [core.FLT_PUBLISHER], w.t)[1][0][1]
    w.over["base"] = {}
    w.silent.discard("nodes")
    w.run(1.2)
    assert w.s.clear(GW, w.sid, [core.FLT_PUBLISHER], w.t)[0] and w.request(MAN)[0]


def test_a_replaced_publisher_without_authority_is_no_fault(w):
    w.ready()
    w.command_publishers = ["gid-2"]
    w.arbiter = "arbiter-2"
    w.run(1.5)
    assert latched(w) == set() and w.request(NAV)[0]


# ------------------------------------------------------------------------------------- C5
@pytest.mark.parametrize("over", [dict(validity=2), dict(validity=0), dict(calibration_basis=0), dict(calibration_basis=2), dict(calibrated=False),
                                  dict(policy_established=False), dict(measurement_age=1.001), dict(measurement_age=math.nan), dict(measurement_age=-1.0),
                                  dict(filtered_voltage=math.nan), dict(policy_state=0)])
@pytest.mark.parametrize("source", [NAV, MAN])
def test_power_conditions_withdraw_without_a_latch(w, over, source):
    w.moving(source)
    w.over["power"].update(over)
    w.run(0.4)
    assert w.s.mode == core.MONITORING and latched(w) == set() and "CND-PWR-INVALID" in w.s.stop.cause
    w.over["power"].clear()
    w.run(3.0)
    assert not w.s.authorized and w.request(source)[0]


def test_power_measurement_age_at_the_limit_is_valid(w):
    """It ages from there on: at the limit when the status arrives, valid at that instant only (OD-INC5-01)."""
    w.ready()
    w.over["power"]["measurement_age"] = 1.0
    w.power()
    assert "C5" not in w.failed(MAN)
    w.t += 0.001
    assert "C5" in w.failed(MAN)


@pytest.mark.parametrize("over", [dict(policy_state=2), dict(warning_latched=True)])
def test_a_battery_warning_blocks_new_missions_only(w, over):
    w.moving(NAV)
    w.over["power"].update(over)
    w.run(2.0)
    assert w.s.mode == core.MISSION
    w.s.release_motion(NAV, w.sid, "mission-1", "", w.t)
    w.run(0.5)
    ok, why = w.request(NAV)
    assert not ok and "battery warning" in why[0] and w.request(MAN)[0]


@pytest.mark.parametrize("over", [dict(policy_state=3), dict(policy_state=4), dict(critical_latched=True)])
def test_a_critical_battery_latches(w, over):
    w.moving(MAN)
    w.over["power"].update(over)
    w.run(0.3)
    assert latched(w) == {core.FLT_POWER}
    assert "critical" in w.s.clear(GW, w.sid, [core.FLT_POWER], w.t)[1][0][1]


def test_no_accepted_power_calibration_refuses_whatever_the_status_says(tmp_path):
    w = World(tmp_path, configuration(power_calibration=("power.battery_divider_ratio",))).ready()
    assert w.failed(MAN) == {"C5"} and not w.request(MAN)[0]


# ------------------------------------------------------------------------------------- C7
def test_an_expired_override_ends_motion_for_good(tmp_path):
    w = World(tmp_path, configuration(override_expires=1.8e9 + 60.0))
    w.moving(MAN)
    w.run(60 - (w.t - 1000.0) + 0.2)
    assert w.s.mode == core.MONITORING and "CND-CFG-EXPIRED" in w.s.stop.cause and latched(w) == set()
    w.wall0 -= 3600.0                                    # the clock is set back
    w.run(1.0)
    assert "C7" in w.failed(MAN) and not w.request(MAN)[0]


# ------------------------------------------------------------------------------- C9 to C12
@pytest.mark.parametrize("name, over, cid", [
    ("mission", dict(mission_id="mission-2"), "C9"), ("mission", dict(mission_active=False), "C9"), ("mission", dict(map_identity="map-2"), "C10"),
    ("location", dict(map_loaded=False), "C10"), ("location", dict(map_identity="map-2"), "C10"), ("location", dict(confirmed_session_id="old"), "C10"),
    ("pose", dict(cov={0: 0.0226}), "C10"), ("pose", dict(cov={35: 0.0226}), "C10"), ("pose", dict(cov={0: math.nan}), "C10"),
    ("pose", dict(cov={7: -1.0}), "C10"), ("pose", dict(cov={1: 0.014, 6: 0.014}), "C10"),
    ("costmaps", dict(global_current=False), "C11"), ("costmaps", dict(local_update_age=math.nan), "C11"), ("costmaps", dict(global_update_age=3.1), "C11"),
    ("dog", dict(presence=0), "C12"), ("dog", dict(presence_time__valid=False), "C12"), ("dog", dict(presence_time__age=1.1), "C12"),
    ("nodes", {core.DETECTOR: 4}, "C12")] + [("nodes", {n: 4}, "C11") for n in core.NAVIGATION_SERVERS])
def test_navigation_conditions_withdraw(w, name, over, cid):
    w.moving(NAV)
    w.over[name].update(over)
    w.run(1.2)
    assert w.s.mode == core.MONITORING and latched(w) == set() and {"C9": "C9", "C10": "CND-LOC", "C11": "CND-LIDAR", "C12": "CND-DOG-AWARENESS"}[cid] in w.s.stop.cause
    assert (cid in w.failed(NAV)) or not w.request(NAV)[0]
    assert w.request(MAN)[0]


def test_uncertainty_at_the_limit_is_valid(w):
    w.over["pose"]["cov"] = {0: 0.0225, 7: 0.0225, 35: 0.0225}
    w.moving(NAV)


def test_a_dog_that_is_validly_not_detected_is_awareness(w):
    w.over["dog"]["presence"] = 2
    w.moving(NAV)


# ------------------------------------------------------------------------------- hold (C13) and envelopes
def test_the_hold_selects_zero_for_a_mission_and_survives_everything_else(w):
    w.moving(NAV)
    n = w.s.interruption
    w.positions = [(0.7, 0.0, 0.0)]                      # 0.60 m from the footprint edge at x = 0.1
    w.run(0.3)
    assert w.s.mode == core.MISSION and w.s.lease().envelope.envelope_id == ENV_ZERO and w.s.interruption == n + 1
    w.positions = []                                     # lost from view
    w.run(5.0)
    assert w.s.lease().envelope.envelope_id == ENV_ZERO
    w.s.release_motion(NAV, w.sid, "mission-1", "", w.t)
    w.run(0.5)
    ok, why = w.request(NAV)
    assert not ok and "proximity hold active" in why
    assert w.request(MAN)[0] and w.s.lease().envelope.envelope_id == ENV_ZERO
    w.run(30.0)
    assert w.s.lease().envelope.envelope_id == ENV_ZERO
    w.s.close_session(GW, w.sid, "", w.t)
    assert w.s.hold.active


def test_release_by_clearance_restores_the_envelope_and_counts_an_interruption(w):
    w.moving(NAV)
    w.positions = [(0.5, 0.0, 0.0)]
    w.run(0.3)
    n = w.s.interruption
    w.positions = [(1.05, 0.0, 0.0)]                     # 0.95 m: beyond the release distance, inside the near-dog radius
    w.run(2.9)
    assert w.s.hold.active
    w.run(0.5)
    lease = w.s.lease()
    assert not w.s.hold.active and lease.envelope.envelope_id == ENV_NEAR_DOG and w.s.interruption == n + 1
    w.positions = [(5.0, 0.0, 0.0)]
    w.run(0.3)
    assert w.s.lease().envelope.envelope_id == ENV_NORMAL and w.s.interruption == n + 1


def test_operator_confirmation(w):
    w.moving(MAN)
    w.positions = [(0.4, 0.0, 0.0)]
    w.run(0.3)
    assert "places the dog" in w.s.confirm_area_clear(GW, w.sid, "click", w.t)[0]
    w.positions = []
    w.run(0.3)
    assert "places the dog" in w.s.confirm_area_clear(GW, w.sid, "click", w.t)[0]     # seen 0.3 s ago: still current (C13: 1.0 s)
    w.run(0.8)
    for caller, sid, evidence in ((MM, w.sid, "x"), (GW, "old", "x"), (GW, w.sid, "")):
        assert w.s.confirm_area_clear(caller, sid, evidence, w.t) and w.s.hold.active
    n = w.s.interruption
    assert w.s.confirm_area_clear(GW, w.sid, "click", w.t) == [] and w.s.interruption == n + 1
    assert w.s.lease().envelope.envelope_id == ENV_MANUAL


def test_a_known_near_dog_limits_manual_driving_and_its_absence_does_not(w):
    w.moving(MAN)
    w.positions = [(2.1, 0.0, 0.0)]
    w.run(0.3)
    e = w.s.lease().envelope
    assert e.envelope_id == ENV_NEAR_DOG and (e.linear, e.angular) == (0.10, 0.5)
    w.positions = [(2.101, 0.0, 0.0)]
    w.run(0.3)
    assert w.s.lease().envelope.envelope_id == ENV_MANUAL
    w.silent.add("dog")
    w.run(3.0)
    assert w.s.mode == core.MANUAL and w.s.lease().envelope.envelope_id == ENV_MANUAL


def test_the_near_dog_limit_for_manual_is_the_smaller_of_both(tmp_path):
    from world import ENVELOPES
    narrow = {**ENVELOPES, ENV_MANUAL: replace(ENVELOPES[ENV_MANUAL], linear=0.05)}
    w = World(tmp_path, configuration(envelopes=narrow)).moving(MAN)
    w.positions = [(1.5, 0.0, 0.0)]
    w.run(0.3)
    assert w.s.lease().envelope.limits()[:2] == (0.05, 0.5)


@pytest.mark.parametrize("position", [(math.nan, 0.0, 0.0), (0.5, 0.0, 1.01), (0.5, 0.0, math.inf), (0.5, 0.0, -0.1)])
def test_an_unusable_position_starts_no_hold(w, position):
    w.moving(NAV)
    w.positions = [position]
    w.run(0.5)
    assert not w.s.hold.active


# ------------------------------------------------------------------------- sessions, requests, release
def test_request_contracts(w):
    w.ready()
    for kw, text in ((dict(source=NAV, caller=GW), "only mission_manager"), (dict(source=MAN, caller=MM), "only operator_gateway"),
                     (dict(source=NAV, sid="old"), "not the active"), (dict(source=NAV, mission=""), "names a mission"),
                     (dict(source=MAN, mission="mission-1"), "names a mission"), (dict(source=NAV, mission="mission-9"), "mission-1")):
        ok, why = w.request(**kw)
        assert not ok and any(text in x for x in why), (kw, why)
    assert not w.request(7)[0]
    assert w.request(NAV)[0]
    ok, why = w.request(MAN)
    assert not ok and "MISSION" in why[0] and w.s.mode == core.MISSION


def test_release_is_orderly_and_bound(w):
    w.moving(MAN)
    assert not w.s.release_motion(NAV, w.sid, "", "", w.t)[0] and not w.s.release_motion(MAN, "old", "", "", w.t)[0]
    assert w.s.release_motion(MAN, w.sid, "", "done", w.t) == (True, [])
    assert w.s.mode == core.MONITORING and latched(w) == set() and w.s.stop.cause == "released: done"
    assert w.s.close_session(GW, w.sid, "", w.t)[0] and latched(w) == set()


def test_closing_a_session_with_an_active_lease_latches(w):
    w.moving(MAN)
    assert w.s.close_session(GW, w.sid, "window closed", w.t)[0]
    assert latched(w) == {core.FLT_SUP_LOSS} and not w.s.lease().grants_motion()


def test_a_heartbeat_loss_without_a_lease_latches_nothing(w):
    w.ready()
    w.silent.add("heartbeat")
    assert not w.s.open_session(GW, "click", w.t)[0]             # one live session
    w.run(3.0)
    assert latched(w) == set() and w.failed(MAN) == {"C1"}
    ok, sid, _ = w.s.open_session(GW, "click", w.t)
    assert ok and sid != w.sid
    w.sid = sid
    assert not w.request(MAN)[0]                                  # no heartbeat of this session yet


def test_a_repeated_or_foreign_heartbeat_is_no_evidence(w):
    w.moving(MAN)
    w.silent.add("heartbeat")
    frozen = msg.OperatorHeartbeat(session_id=w.sid, heartbeat_sequence=w.s.session.heartbeat.value.heartbeat_sequence)
    foreign = msg.OperatorHeartbeat(session_id="other", heartbeat_sequence=10**9)
    for _ in range(25):
        w.s.on_heartbeat(frozen, w.t)
        w.s.on_heartbeat(foreign, w.t)
        w.run(0.1)
    assert latched(w) == {core.FLT_SUP_LOSS}


# ------------------------------------------------------------------------- latches, clear, restart
def test_software_stop_is_always_accepted(w):
    w.s.request_stop("anyone", "", "", w.t)                      # while STARTING
    assert latched(w) == {core.FLT_STOP}
    w.s.request_stop("nav", "x", "FLT-NAV-FOREIGN", w.t)
    w.s.request_stop("nav", "x", "not a code", w.t)
    assert latched(w) == {core.FLT_STOP, "FLT-NAV-FOREIGN"}


def test_a_stop_during_motion_and_its_recovery(w):
    w.moving(NAV)
    w.s.request_stop("gateway", "button", "", w.t)
    assert w.s.mode == core.FAULT_LATCHED and not w.s.lease().grants_motion()
    w.run(1.0)
    assert not w.request(NAV)[0]
    for caller, sid in ((MM, w.sid), (GW, "old"), (GW, "")):
        cleared, refused, why = w.s.clear(caller, sid, [core.FLT_STOP], w.t)
        assert not cleared and refused and why
    assert w.s.clear(GW, w.sid, [core.FLT_STOP, "FLT-X"], w.t)[:2] == ([core.FLT_STOP], [("FLT-X", "not latched")])
    assert w.s.mode == core.MONITORING
    w.run(5.0)
    assert not w.s.authorized and w.request(NAV)[0]


def test_all_latches_must_be_cleared(w):
    w.ready()
    w.s.request_stop("a", "", "", w.t)
    w.s.request_stop("a", "", "FLT-NAV-FOREIGN", w.t)
    w.s.clear(GW, w.sid, [core.FLT_STOP], w.t)
    assert w.s.mode == core.FAULT_LATCHED and w.failed(MAN) == {"C2"}


def test_a_latch_survives_a_restart_with_its_record(w):
    w.moving(NAV)
    w.s.request_stop("gateway", "button", "", w.t)
    w.s.save()
    before, epoch = w.s.state.latches[core.FLT_STOP], w.s.epoch
    w.run(1.0)
    w.start()
    assert w.s.state.latches == {core.FLT_STOP: before} and w.s.epoch > epoch and w.s.mode == core.FAULT_LATCHED
    assert before.time_ns and before.reason and "button" in before.detail


def test_a_restart_during_motion_latches_and_an_idle_restart_does_not(w):
    w.moving(NAV)
    w.start()
    assert latched(w) == {core.FLT_SUP_RESTART} and not w.s.lease().grants_motion()
    w2 = World(w.dir / "idle").ready()
    w2.start()
    assert latched(w2) == set()


def test_an_active_driver_or_mission_at_the_start_latches(tmp_path):
    w = World(tmp_path / "a")
    w.over["base"]["driver_state"] = core.B_ACTIVE
    w.run(0.2)
    assert latched(w) == {core.FLT_SUP_RESTART}
    w = World(tmp_path / "b")
    w.over["mission"]["mission_active"] = True
    w.run(0.6)
    assert latched(w) == {core.FLT_SUP_RESTART}


def test_an_epoch_is_never_reused_when_the_clock_was_set_back(w):
    first = w.s.epoch
    assert w.s.unsaved and w.s.save()                        # as the node does after its first publication; no grant comes before it
    w.wall0 -= 10**6
    w.start()
    assert w.s.epoch == first + 1


def test_the_first_grant_puts_the_epoch_on_record_before_it_exists(w):
    """Also when no cycle has saved yet: the record names the epoch and the authority, and only then is there a lease that permits motion."""
    written = []
    real = w.s.store.save
    w.s.store.save = lambda state: (written.append((state.epoch, state.authority, w.s.authorized)), real(state))[1]
    w.ready()
    w.s.unsaved = True
    assert w.request()[0] and (w.s.epoch, True, False) in written and w.s.authorized


@pytest.mark.parametrize("damage", ["delete", "truncate", "edit", "garbage"])
def test_an_untrusted_latch_record_fails_closed(w, damage):
    w.s.request_stop("x", "", "", w.t)
    w.s.save()
    f = w.dir / FILE
    text = f.read_text()
    f.unlink() if damage == "delete" else f.write_text({"truncate": text[:-20], "edit": text.replace("FLT-OP-STOP", "FLT-OP-STOB"), "garbage": "{}"}[damage])
    w.start()
    assert latched(w) == {core.FLT_CFG} and "not known" in w.s.state.latches[core.FLT_CFG].detail
    w.run(0.8)
    assert w.s.mode == core.FAULT_LATCHED


def test_nothing_is_granted_or_cleared_without_a_record(w):
    w.ready()
    w.s.store.directory = w.dir / FILE / "not-a-directory"
    w.s.store.path = w.s.store.directory / FILE
    ok, why = w.request(MAN)
    assert not ok and "not written" in why[0] and not w.s.lease().grants_motion()
    w.s.request_stop("x", "", "", w.t)
    assert "not written" in w.s.clear(GW, w.sid, [core.FLT_STOP], w.t)[1][0][1] and latched(w) == {core.FLT_STOP}


# ------------------------------------------------------------------------------ interruption count
def test_interruption_counts_every_end_and_hold_edge_and_nothing_else(w):
    w.moving(NAV)
    n = w.s.interruption
    w.positions = [(1.5, 0.0, 0.0)]
    w.run(2.0)
    assert w.s.interruption == n                                  # near-dog is a limit, not an interruption
    w.s.request_stop("x", "", "", w.t)
    assert w.s.interruption == n + 1
    counts = [x.interruption for _, x in w.leases]
    assert counts == sorted(counts) and [x.sequence for _, x in w.leases] == sorted({x.sequence for _, x in w.leases})


# ---------------------------------------------------------------------------------- stop evidence
def test_cessation_is_confirmed_by_two_later_measurements(w):
    w.over["base"].update(measured_cpf=[60.0, 60.0])
    w.moving(MAN)
    w.s.request_stop("x", "", "", w.t)
    w.run(0.2)
    assert w.s.stop.cessation == core.CESS_PENDING and w.s.stop.zero == 3
    w.over["base"]["measured_cpf"] = [0.0, 0.0]
    w.run(0.1)
    assert w.s.stop.cessation == core.CESS_CONFIRMED and 0.2 <= w.s.stop.delay <= 0.31


def test_continued_motion_latches_after_three_seconds_with_the_required_text(w):
    w.over["base"].update(measured_cpf=[2.0, 0.0])               # below the 0.3 s fault, still motion
    w.moving(MAN)
    w.s.release_motion(MAN, w.sid, "", "", w.t)
    w.run(2.95)
    assert latched(w) == set()
    w.run(0.2)
    assert latched(w) == {core.FLT_UNCOMMANDED} and w.s.stop.cessation == core.CESS_CONTINUES


@pytest.mark.parametrize("how", ["silent", "invalid", "old"])
def test_without_a_measurement_the_confirmation_is_unavailable(w, how):
    w.over["base"].update(measured_cpf=[60.0, 60.0])
    w.moving(MAN)
    w.s.release_motion(MAN, w.sid, "", "", w.t)
    if how == "silent":
        w.silent.add("base")
    else:
        w.over["base"].update(dict(measured_valid=False) if how == "invalid" else dict(measurement_age=0.6))
    w.run(4.0)
    assert w.s.stop.cessation == core.CESS_UNAVAILABLE and core.FLT_UNCOMMANDED not in latched(w)


def test_a_measurement_from_before_the_stop_confirms_nothing(w):
    w.moving(MAN)
    w.s.release_motion(MAN, w.sid, "", "", w.t)
    w.over["base"]["measurement_age"] = 0.4
    w.run(0.35)
    assert w.s.stop.cessation == core.CESS_PENDING


# -------------------------------------------------------------------------------- compatibility
@pytest.mark.parametrize("host, change, text", [
    (HOST, dict(version="2.0.0"), "interface"), (PEER, dict(version="2.0.0"), "interface"), (PEER, dict(digest="0" * 64), "interface"),
    (PEER, dict(shared="0" * 64), "shared"), (PEER, dict(motion="0" * 64), "motion-relevant"), (PEER, dict(source=1), "data source"),
    (HOST, dict(configuration="0" * 64), "configuration")])
def test_an_incompatible_host_refuses_both_sources(w, host, change, text):
    w.ready()
    w.identity(host, **change)
    assert latched(w) == {core.FLT_CFG} and text in w.s.state.latches[core.FLT_CFG].detail
    assert "C7" in w.failed(MAN) and "C7" in w.failed(NAV)
    assert w.s.clear(GW, w.sid, [core.FLT_CFG], w.t)[0] == []


def test_the_absence_of_the_peer_blocks_navigation_only(tmp_path):
    w = World(tmp_path)
    w.silent.add("peer")
    w.identity(HOST)
    w.run(1.2)
    _, w.sid, _ = w.s.open_session(GW, "click", w.t)
    w.run(1.2)
    assert w.failed(NAV) == {"C7", "C14"} and w.failed(MAN) == set() and w.request(MAN)[0]


def test_a_later_link_loss_is_not_an_incompatibility(w):
    w.moving(NAV)
    lost_after(w, "peer", 3.0)
    assert w.failed(NAV) == {"C14"} and "CND-PI-LINK" in w.s.stop.cause


@pytest.mark.parametrize("change", [dict(configuration_identity="0" * 64), dict(motion_configuration_identity="0" * 64), dict(data_source=msg.DataSource(value=1))])
@pytest.mark.parametrize("host", [HOST, PEER])
def test_a_divergent_consumer_is_found(w, change, host):
    w.ready()
    w.node("some_node", host=host, **change)
    assert latched(w) == {core.FLT_CFG} and "some_node" in w.s.state.latches[core.FLT_CFG].detail


def test_a_required_node_without_a_host_or_configuration_is_missing(tmp_path):
    w = World(tmp_path)
    w.identity(HOST)
    w.over["nodes"]["absent"] = ("motion_arbiter",)
    w.run(1.2)
    w.node("motion_arbiter", host="")
    row = {c.cid: c for c in w.s.conditions(MAN, w.t)}["C7"]
    assert row.state == core.UNKNOWN and "motion_arbiter" in row.reason


def test_shutdown_withdraws_authority(w):
    w.moving(NAV)
    w.s.shutdown(w.t)
    assert w.s.mode == core.SHUTTING_DOWN and not w.s.lease().grants_motion() and not w.request(NAV)[0]
