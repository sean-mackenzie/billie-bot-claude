"""INC-5B3 regressions of INC5-F05 (OD-INC5-04; #90): the short interval after the end of authority.

`h2_*` failed on the unmodified code of 7bafce4. Authority ends for an invalid battery alone, a healthy Sensor Nano record is dated after that end, and the role fails within the
0.2 s in which H2 took every failure for a cause. The evidence dates decide, not a shorter time. Doubles and helpers are those of test_inc5b2_causes."""

import itertools

import pytest

from billiebot_safety import supervisor_core as core
from test_inc5b2_causes import A, B, MAN, NAV, POWER, ROLE, SAFETY, SYSTEM, battery, end_for_the_battery, outcome, sensor, until
from world import World

SOLE, BOTH = ([POWER], B, SYSTEM), ([POWER, ROLE], A, SAFETY)
FAILURES = (0.100, 0.150, 0.190, 0.199, 0.200, 0.201, 0.210, 2.000)      # [s] after the end
EXAMPLES = (0.050001, 0.06, 0.120, 0.180, 0.198, 0.2015, 0.5, 3.0)       # as well: just after the record, between the evaluations, near both edges


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def at(w, t):
    """Exactly at t, with the evaluations and the invalid battery before it on their schedule."""
    until(w, t - (round((t - w.t) * 1000) % 10) / 1000)
    w.t = t


def healthy_then_failed(w, after, source=NAV, record=0.040, **failed):
    """The reported case. End at t0; at t0 + 0.050 s a verified, streaming status whose newest record is dated t0 + `record`; the role fails `after` the end."""
    t0 = end_for_the_battery(w, source)
    asked, cancellations = w.s.stop.request, w.s._cancellations
    at(w, t0 + 0.050)
    sensor(w, record_age=0.050 - record)
    at(w, t0 + after)
    assert ROLE not in w.s.state.latches and outcome(w)[0] == [POWER]
    sensor(w, ok=False, **failed)
    return t0, asked, cancellations


@pytest.mark.parametrize("after", FAILURES + EXAMPLES)
def test_h2_a_role_that_fails_after_a_later_healthy_record_is_another_event(w, after):
    """7bafce4 made it 6 (ABORTED_SAFETY) up to 0.200 s and kept 7 from 0.201 s on."""
    t0, asked, cancellations = healthy_then_failed(w, after)
    assert outcome(w) == SOLE, "in the callback itself"
    assert set(w.s.state.latches) == {ROLE} and w.s.mode == core.FAULT_LATCHED, "the new fault latches at once"
    until(w, t0 + after + 0.05)
    assert outcome(w) == SOLE, "in the next evaluation"
    until(w, t0 + after + 4.0)
    s = w.s.stop
    assert outcome(w) == SOLE and s.cause.count("FLT-ROLE") == 0
    assert (s.revoked, s.request, w.s._cancellations) == (t0, asked, cancellations), "one end, one cancellation"
    assert not w.s.authorized and not w.request(NAV)[0] and not w.request(MAN)[0]


@pytest.mark.parametrize("record, want", [(-0.200, BOTH), (-0.001, BOTH), (0.0, BOTH), (0.001, SOLE), (0.049, SOLE)])
@pytest.mark.parametrize("after", [0.100, 0.200])
def test_h2_the_date_of_the_record_decides_on_either_side_and_at_equality(w, record, want, after):
    """Always a new status, received after the end. Only what its newest record is dated to counts, and a date equal to the end shows nothing."""
    t0, *_ = healthy_then_failed(w, after, record=record)
    until(w, t0 + after + 1.0)
    assert outcome(w) == want and ROLE in w.s.state.latches


@pytest.mark.parametrize("how", ["link lost", "not verified"])
def test_h2_the_periodic_evaluation_follows_the_same_date(w, how):
    """The other path: no failed role is reported, C3 fails at the next evaluation within 0.2 s."""
    t0 = end_for_the_battery(w)
    at(w, t0 + 0.050)
    sensor(w, record_age=0.010)
    at(w, t0 + 0.090)
    sensor(w, ok=True, link=4 if how == "link lost" else 2, record_age=0.050)
    until(w, t0 + 1.0)
    assert "C3" in w.failed(NAV) and outcome(w) == SOLE and not w.request(MAN)[0]


@pytest.mark.parametrize("after", [0.05, 0.150, 0.199])
def test_the_same_without_a_later_record_is_a_coexisting_cause(w, after):
    """Control: nothing shows that the device was there after the end."""
    t0 = end_for_the_battery(w)
    at(w, t0 + after)
    sensor(w, ok=False)
    until(w, t0 + 1.0)
    assert outcome(w) == BOTH and w.s.stop.codes.count(ROLE) == 1


@pytest.mark.parametrize("order", list(itertools.permutations(["healthy", "failed"])), ids="-".join)
@pytest.mark.parametrize("published, want", [(-0.050, BOTH), (0.0, BOTH), (0.120, SOLE)])
def test_h2_a_delayed_report_of_a_failure_has_its_own_date(w, order, published, want):
    """The failed report leaves the driver `published` after the end and is under way until 0.150 s; the healthy one is dated 0.040 s. A failure that is dated before the end or at it
    belongs to the end, although the device was there again later. After the healthy record it is another event. In the order failed-healthy nothing separates them yet
    when the failure arrives: what is recognized as a cause stays one."""
    t0 = end_for_the_battery(w)
    at(w, t0 + 0.150)
    for x in order:
        if x == "healthy":
            sensor(w, record_age=0.110)
        else:
            sensor(w, ok=False, published=t0 + published)
    until(w, t0 + 1.0)
    assert outcome(w) == (want if order[0] == "healthy" else BOTH)


@pytest.mark.parametrize("what", ["duplicate", "reordered", "retained", "waited in the queue", "another process that verified nothing"])
def test_a_status_that_is_no_new_evidence_does_not_separate(w, what):
    t0 = end_for_the_battery(w)
    n = w.sensor_n
    at(w, t0 + 0.050)
    {"duplicate": lambda: sensor(w, sequence=n, record_age=0.0), "reordered": lambda: sensor(w, sequence=n - 1, record_age=0.0),
     "retained": lambda: sensor(w, published=t0 - 0.5, record_age=0.0), "waited in the queue": lambda: sensor(w, held=0.060, record_age=0.0),
     "another process that verified nothing": lambda: sensor(w, instance="sensor-2", sequence=1, link=1, record_age=0.0)}[what]()
    at(w, t0 + 0.150)
    sensor(w, ok=False)
    until(w, t0 + 1.0)
    assert outcome(w) == BOTH


@pytest.mark.parametrize("statuses, want", [(1, BOTH), (2, SOLE)])
def test_h2_a_new_driver_process_is_evidence_from_its_second_status_on(w, statuses, want):
    """The first message of a process on this retained topic may be an old one and is a reference only (evidence.Watch)."""
    t0 = end_for_the_battery(w)
    for n in range(1, statuses + 1):
        at(w, t0 + 0.040 + 0.010 * n)
        sensor(w, instance="sensor-2", sequence=n, record_age=0.005)
    at(w, t0 + 0.150)
    sensor(w, ok=False, instance="sensor-2", sequence=3)
    until(w, t0 + 1.0)
    assert outcome(w) == want and ROLE in w.s.state.latches


def test_h2_manual_mode(w):
    t0, *_ = healthy_then_failed(w, 0.150, MAN)
    until(w, t0 + 1.0)
    assert outcome(w) == ([POWER], B, 0) and ROLE in w.s.state.latches and w.s.stop.request == 0


def test_h2_another_class_a_fault_in_the_same_interval_is_still_a_cause(w):
    """The rule is about the Sensor Nano only: a foreign goal within 0.2 s is kept, once, and class A decides."""
    t0, *_ = healthy_then_failed(w, 0.100)
    w.over["mission"].update(foreign_goal=2, foreign_goal_id="goal-7")
    w.mission()
    until(w, t0 + 1.0)
    assert outcome(w) == ([POWER, core.FLT_FOREIGN], A, SAFETY) and {ROLE, core.FLT_FOREIGN} <= set(w.s.state.latches)


def test_a_new_mission_judges_by_its_own_end(w):
    """The healthy record that separated the first failure is older than the end of the next mission and separates nothing there."""
    t0 = end_for_the_battery(w)
    at(w, t0 + 0.050)
    sensor(w, record_age=0.010)
    del w.step
    w.silent -= {"sensor", "power"}
    w.over["power"]["validity_losses"] = 1
    w.run(4.0)
    assert w.request(NAV) == (True, [])
    w.run(0.5)
    w.silent |= {"sensor", "power"}
    w.invalid = dict(sequence=w.power_n, since=w.t - 0.1)
    battery(w)
    t1 = w.t
    assert w.s.stop.codes == [POWER] and t1 > t0
    at(w, t1 + 0.100)
    sensor(w, ok=False)
    until(w, t1 + 1.0)
    assert outcome(w) == BOTH
