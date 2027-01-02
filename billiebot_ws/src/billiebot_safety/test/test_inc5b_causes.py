"""INC-5B regressions of the supervisor: the acceptance date at the time of use (INC5-F07) and coincident causes (INC5-F05; OD-INC5-04; #90, #91).

`h0_*` failed on the unmodified code of 0c25dfe. Every threshold, record and clock is the test's."""

import math
from dataclasses import replace

import pytest

from billiebot_interfaces import msg
from billiebot_safety import eligibility
from billiebot_safety import supervisor_core as core
from world import MAN, NAV, World


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


# --------------------------------------------------------------------------------- F07
def accepted_at(w, at):
    w.s.cfg = replace(w.s.cfg, eligibility=replace(w.s.cfg.eligibility, accepted=at))


@pytest.mark.parametrize("source", [NAV, MAN])
@pytest.mark.parametrize("ahead, ok", [(0.0, True), (0.001, False), (3600.0, False)])
def test_a_clock_before_the_acceptance_permits_no_mode(w, source, ahead, ok):
    w.ready()
    accepted_at(w, w.wall0 + w.t + ahead)
    granted, why = w.request(source)
    assert granted is ok and (ok or any("before the acceptance" in x for x in why)), why


def test_a_clock_set_back_under_authority_withdraws_it_without_a_latch(w):
    w.moving(NAV)
    accepted_at(w, w.wall0 + w.t + 100.0)
    w.run(0.11)
    assert not w.s.authorized and not w.s.state.latches and "CND-CFG-MISSING" in w.s.stop.codes


def test_the_acceptance_comes_from_the_snapshot():
    q = {"manual_authorized": True, "mission_authorized": True, "record_status": "RECORD_VALID", "modes": {}, "mode_valid_from_utc": dict.fromkeys(("manual", "mission"), "2027-01-10T12:00:00+00:00"), "qualified_envelope":
         {"linear": 0.1, "angular": 0.1, "linear_acceleration": 0.1, "angular_acceleration": 0.1}, "accepted_utc": "2027-01-10T12:00:00+00:00"}
    e = eligibility.evaluate({"status": {"qualification": q}}, "PHYSICAL")
    assert e.accepted == 1799582400.0 and not e.problems(NAV, e.accepted) and e.problems(NAV, e.accepted - 1e-3)


# --------------------------------------------------------------------------------- F05: causes that coincide
A, B, SAFETY, SYSTEM = 1, 2, 6, 7
POWER = "CND-PWR-INVALID"
BOTH_SOURCES = pytest.mark.parametrize("source", [NAV, MAN], ids=["mission", "manual"])


def battery_lost(w):
    w.over["power"].update(validity=3, filtered_voltage=math.nan, measurement_age=0.1)
    w.power_n += 1
    # the status names the last valid measurement, not a new one
    m = msg.PowerStatus(validity=3, calibration_basis=1, calibrated=True, policy_established=True, history_established=True, policy_state=0,
                        measurement_age=0.15, filtered_voltage=math.nan, instance_id=w.monitor, status_sequence=w.power_n, measurement_known=True,
                        measurement_instance="sensor-1", measurement_generation=1, measurement_sequence=w.power_n - 1, validity_losses=1)
    w.over["power"]["validity_losses"] = 1
    w.s.on_power(w.stamp(m, w.t - 0.15), w.t)


def battery_critical(w):
    w.over["power"].update(policy_state=3, critical_latched=True)
    w.power()


def foreign(w):
    w.over["mission"].update(foreign_goal=2, foreign_goal_id="goal-7")
    w.mission()


def sensor_role_failed(w):
    w.over["sensor"].update(link_state=6, role_verification__value=3)
    w.sensor()


def operator_stop(w):
    w.s.request_stop("any_node", "test", "", w.t)


def motor_lost(w):
    w.over["base"].update(driver_state=core.B_COMM)
    w.base()


CAUSES = {"battery": (battery_lost, POWER), "critical": (battery_critical, core.FLT_POWER), "foreign": (foreign, core.FLT_FOREIGN),
          "role": (sensor_role_failed, core.FLT_ROLE_SENSOR), "stop": (operator_stop, core.FLT_STOP), "motor": (motor_lost, core.FLT_COMM)}
PAIRS = [(a, b) for a in CAUSES for b in CAUSES if a != b and {a, b} != {"battery", "critical"}]


@pytest.fixture(autouse=True)
def restore_role(monkeypatch):
    """World.fields writes 'a__b' in one level only."""
    def fields(self, m, name):
        for k, v in self.over[name].items():
            *path, last = k.split("__")
            o = m
            for x in path:
                o = getattr(o, x)
            setattr(o, last, v)
        return m
    monkeypatch.setattr(World, "fields", fields)


def ended(w, codes, cls, outcome, latched):
    s = w.s.stop
    assert sorted(s.codes) == sorted(codes), (s.codes, codes)
    assert (s.cls, s.outcome) == (cls, outcome) and set(w.s.state.latches) == set(latched)


@pytest.mark.parametrize("gap", [0.0, 0.03, 0.1])
@pytest.mark.parametrize("first, second", PAIRS, ids=["-".join(p) for p in PAIRS])
def test_h0_two_causes_at_one_time_are_both_kept_in_either_order(w, first, second, gap):
    """Two callbacks at the same simulated time, or within one evaluation period."""
    w.moving(NAV)
    n = w.s.interruption
    CAUSES[first][0](w)
    assert not w.s.authorized, "the first one ends authority, in its own call"
    at, request = w.s.stop.revoked, w.s.stop.request
    if gap:
        w.run(gap)
    CAUSES[second][0](w)
    w.run(0.35)
    codes = [CAUSES[first][1], CAUSES[second][1]]
    ended(w, codes, A, SAFETY, [c for c in codes if c != POWER])
    assert (w.s.stop.revoked, w.s.stop.request, w.s.interruption) == (at, request, n + 1), "one end, one request for the cancellation"
    assert w.s.mode == core.FAULT_LATCHED and w.s.stop.mission == "mission-1"


def test_h0_battery_and_foreign_goal_at_identical_time(w):
    """The case of the finding, as it was reported."""
    w.moving(NAV)
    battery_lost(w)
    foreign(w)
    assert (w.s.stop.codes, w.s.stop.cls, w.s.stop.outcome) == ([POWER, core.FLT_FOREIGN], A, SAFETY)


def test_h0_failed_role_and_then_the_battery_that_depends_on_it(w):
    """The device is gone: its role fails first, and its last measurement is too old 1.0 s later."""
    w.moving(NAV)
    sensor_role_failed(w)
    w.silent.add("power")
    w.run(1.3)
    ended(w, [core.FLT_ROLE_SENSOR, POWER], A, SAFETY, [core.FLT_ROLE_SENSOR])


@pytest.mark.parametrize("order", [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)])
def test_h0_three_causes_and_repeated_messages(w, order):
    w.moving(NAV)
    three = [battery_lost, foreign, sensor_role_failed]
    for k in (*order, *order):
        three[k](w)
    w.run(0.3)
    ended(w, [POWER, core.FLT_FOREIGN, core.FLT_ROLE_SENSOR], A, SAFETY, [core.FLT_FOREIGN, core.FLT_ROLE_SENSOR])


def test_h0_what_fails_already_is_kept_with_the_first_cause(w):
    """Found by an event between two evaluations: the lidar limit has passed and nobody has looked yet."""
    w.moving(NAV)
    w.silent.add("scan")
    w.s._judge = lambda t, seen=None: None                   # the evaluation of the next cycle has not come yet
    w.run(0.75)
    assert w.s.authorized
    foreign(w)
    del w.s._judge
    assert sorted(w.s.stop.codes) == ["CND-LIDAR", core.FLT_FOREIGN]


@BOTH_SOURCES
def test_a_battery_gap_alone_stays_class_b(w, source):
    w.moving(source)
    battery_lost(w)
    w.run(5.0)
    ended(w, [POWER], B, SYSTEM if source == NAV else 0, [])
    assert w.s.mode == core.MONITORING


@BOTH_SOURCES
def test_h0_manual_authority_has_the_causes_and_no_mission_outcome(w, source):
    w.moving(source)
    battery_lost(w)
    sensor_role_failed(w)
    ended(w, [POWER, core.FLT_ROLE_SENSOR], A, SAFETY if source == NAV else 0, [core.FLT_ROLE_SENSOR])
    assert w.s.stop.cancellation == (core.CANCEL_REQUESTED if source == NAV else core.CANCEL_NOT_APPLICABLE)


@pytest.mark.parametrize("later", sorted(set(CAUSES) - {"battery"}))
@pytest.mark.parametrize("delay", [0.25, 1.0, 4.0])
def test_a_later_fault_is_another_event(w, later, delay):
    """The battery is back 0.1 s after the end; what fails then is not a cause of a mission that had ended."""
    w.moving(NAV)
    battery_lost(w)
    w.over["power"] = {"validity_losses": 1}
    w.run(delay)
    act, code = CAUSES[later]
    act(w)
    w.run(0.3)
    assert w.s.stop.codes == [POWER] and (w.s.stop.cls, w.s.stop.outcome) == (B, SYSTEM)
    assert set(w.s.state.latches) == {code}, "it latches all the same"


def test_a_battery_that_fails_after_a_good_measurement_is_another_event(w):
    w.moving(NAV)
    foreign(w)
    w.run(0.5)
    battery_lost(w)
    w.run(1.5)
    ended(w, [core.FLT_FOREIGN], A, SAFETY, [core.FLT_FOREIGN])


def test_a_new_authority_begins_a_new_record(w):
    w.moving(NAV)
    battery_lost(w)
    w.over["power"] = {"validity_losses": 1}
    w.run(1.0)
    ok, why = w.request(MAN)
    assert ok, why
    assert w.s.stop.codes == [] and w.s.stop.mission == ""
    foreign(w)
    ended(w, [core.FLT_FOREIGN], A, 0, [core.FLT_FOREIGN])
    assert w.s.stop.mission == ""


def test_an_end_by_request_gets_no_cause(w):
    w.moving(MAN)
    ok, why = w.s.release_motion(MAN, w.sid, "", "test", w.t)
    assert ok, why
    foreign(w)
    assert w.s.stop.codes == [] and w.s.stop.cls == 3 and set(w.s.state.latches) == {core.FLT_FOREIGN}


def test_coasting_after_the_stop_is_not_its_cause(w):
    w.moving(NAV)
    battery_lost(w)
    w.over["base"].update(uncommanded_motion=[True, True], uncommanded_events=1, measured_cpf=[5.0, 5.0])
    w.run(0.1)
    assert w.s.stop.codes == [POWER] and set(w.s.state.latches) == {core.FLT_UNCOMMANDED}


@pytest.mark.parametrize("first", ["motor", "role"])
def test_one_device_is_one_cause(w, first):
    w.moving(NAV)
    CAUSES[first][0](w)
    w.run(0.5)
    ended(w, [CAUSES[first][1]], A, SAFETY, [CAUSES[first][1]])


def test_a_foreign_goal_that_waited_in_a_queue_is_dated_by_its_stamp(w):
    """The status was stamped 0.1 s before the end and handled 0.6 s after it."""
    w.moving(NAV)
    m = w.stamp(msg.MissionStatusV2(mission_active=True, mission_id="mission-1", map_identity="map-1", foreign_goal=2), w.t - 0.1)
    battery_lost(w)
    w.silent.add("mission")
    w.run(0.6)
    w.s.on_mission_status(m, w.t)
    assert w.s.stop.codes == [POWER, core.FLT_FOREIGN] and w.s.stop.outcome == SAFETY


def test_the_cause_text_names_what_was_added(w):
    w.moving(NAV)
    battery_lost(w)
    foreign(w)
    assert w.s.stop.cause.startswith(POWER) and w.s.stop.cause.endswith(f"also {core.FLT_FOREIGN}")
