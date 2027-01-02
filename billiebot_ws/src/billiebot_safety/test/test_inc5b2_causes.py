"""INC-5B2 regressions of INC5-F05 (OD-INC5-04; #90): a role that fails later does not change why an earlier mission ended.

`h1_*` failed on the unmodified code of 6dab631. Time runs in the test; every message goes through the supervisor's public inputs."""

import itertools
import math

import pytest

from billiebot_interfaces import msg
from billiebot_safety import supervisor_core as core
from test_inc5b_causes import A, B, POWER, SAFETY, SYSTEM, restore_role  # noqa: F401
from world import MAN, NAV, World

ROLE = core.FLT_ROLE_SENSOR


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def end_for_the_battery(w, source=NAV, last=0.2):
    """The records of the battery become invalid: authority ends at t0 for that alone; the last valid measurement is `last` older. Role and base stay healthy, and the
    battery stays invalid for the rest of the test."""
    w.moving(source)
    w.silent |= {"sensor", "power"}
    w.sensor()
    w.step = lambda: (w.s.step(w.t), w.s.save())
    w.invalid = dict(sequence=w.power_n, since=w.t - last)
    battery(w)
    assert not w.s.authorized and w.s.stop.codes == [POWER] and w.s.stop.revoked == w.t
    return w.t


def battery(w):
    """A status of the monitor: invalid, naming the last valid measurement."""
    w.power_n += 1
    age = w.t - w.invalid["since"]
    m = msg.PowerStatus(validity=3, calibration_basis=1, calibrated=True, policy_established=True, history_established=True, policy_state=0,
                        measurement_age=age, filtered_voltage=math.nan, instance_id=w.monitor, status_sequence=w.power_n, measurement_known=True,
                        measurement_instance="sensor-1", measurement_generation=1, measurement_sequence=w.invalid["sequence"], validity_losses=1)
    w.s.on_power(w.stamp(m, w.invalid["since"]), w.t)


def sensor(w, *, ok=True, record_age=0.05, held=0.0, sequence=None, instance=None, link=None, published=None, streams=True):
    """A status of the Sensor Nano driver. ok False: its role verification failed. record_age: of the newest record it has received."""
    if sequence is None:
        w.sensor_n += 1
    m = msg.SensorNanoStatus(link_state=link if link is not None else 3 if ok else 6, instance_id=instance or w.sensor_driver,
                             status_sequence=w.sensor_n if sequence is None else sequence, stream_generation=1)
    m.role_verification.value = 2 if ok else 3
    m.streams = [msg.SensorRecordStatus(record_type=k, fresh=True, age=a) for k, a in (("I", record_age), ("B", math.nan))] if streams else []
    w.s.on_sensor_status(w.stamp(m, w.t - held if published is None else published), w.t, held)


def until(w, t, period=0.2):
    """Time passes with an invalid battery."""
    while w.t < t - 1e-9:
        w.run(min(period, t - w.t))
        battery(w)


def outcome(w):
    s = w.s.stop
    return s.codes, s.cls, s.outcome


@pytest.mark.parametrize("streams", [True, False], ids=["with record ages", "without"])
def test_h1_a_role_that_fails_later_is_another_event(w, streams):
    """The reported case. End at 10.0 s for the battery alone; fresh, verified, streaming statuses at 10.5, 11.0 and 11.5 s; the role fails at 12.0 s. H1 made the
    earlier outcome ABORTED_SAFETY."""
    t0 = end_for_the_battery(w)
    asked = w.s.stop.request
    for d in (0.5, 1.0, 1.5):
        until(w, t0 + d)
        sensor(w, streams=streams)
        assert ROLE not in w.s.state.latches
    until(w, t0 + 2.0)
    sensor(w, ok=False)
    assert set(w.s.state.latches) == {ROLE}, "the new fault latches in the call that receives it"
    assert w.s.mode == core.FAULT_LATCHED and not w.request(MAN)[0]
    until(w, t0 + 4.0)
    assert outcome(w) == ([POWER], B, SYSTEM) and w.s.stop.revoked == t0 and w.s.stop.request == asked, w.s.stop


@pytest.mark.parametrize("last", [-0.3, -0.001, 0.0])
def test_a_source_that_had_stopped_before_the_end_is_a_cause(w, last):
    """The opposite: the driver still says streaming after the end, but its newest record is from before it. The loss is recognized later and belongs to the end."""
    t0 = end_for_the_battery(w)
    until(w, t0 + 0.4)
    sensor(w, record_age=0.4 - last)
    until(w, t0 + 1.0)
    sensor(w, ok=True, link=4, record_age=1.0 - last)
    until(w, t0 + 1.2)
    assert outcome(w) == ([POWER, ROLE], A, SAFETY) and ROLE in w.s.state.latches


def test_h1_the_edge_is_the_date_of_the_newest_record(w):
    t0 = end_for_the_battery(w)
    until(w, t0 + 0.4)
    sensor(w, record_age=0.4 - 0.002)                        # 2 ms after the end: the device was there
    until(w, t0 + 1.0)
    sensor(w, link=4, record_age=0.998)
    until(w, t0 + 1.2)
    assert outcome(w) == ([POWER], B, SYSTEM) and "C3" in w.failed(NAV), "nothing is authorized without the link; as after any other end, its loss alone is no latch"


def test_a_silent_driver_is_a_cause_when_it_was_silent_before(w):
    """No status after the end at all; the limit of 3.0 s passes. As in INC-5B."""
    t0 = end_for_the_battery(w)
    until(w, t0 + 3.4)
    assert outcome(w) == ([POWER, ROLE], A, SAFETY)


def test_h1_a_driver_that_falls_silent_later_is_another_event(w):
    """Healthy at 10.05 s, with a record of that time, then nothing. The limit passes at 13.05 s, within the time in which H1 joined the two."""
    t0 = end_for_the_battery(w)
    until(w, t0 + 0.05)
    sensor(w, record_age=0.01)
    until(w, t0 + 3.6)
    assert "C3" in w.failed(NAV)
    assert outcome(w) == ([POWER], B, SYSTEM)


@pytest.mark.parametrize("held", [0.0, 0.3, 0.6])
def test_h1_a_status_that_waited_is_dated_to_its_publication(w, held):
    """Received at 10.5 s. It proves the device only for the time at which it can have been published: after the end with 0.3 s of waiting, before it with 0.6 s."""
    t0 = end_for_the_battery(w)
    until(w, t0 + 0.5)
    sensor(w, held=held, record_age=0.0)
    until(w, t0 + 1.0)
    sensor(w, ok=False)
    until(w, t0 + 1.2)
    assert outcome(w) == (([POWER], B, SYSTEM) if held < 0.5 else ([POWER, ROLE], A, SAFETY))


@pytest.mark.parametrize("what", ["duplicate", "reordered", "old stamp", "another process", "not verified", "no record at all"])
def test_what_is_no_new_evidence_separates_nothing(w, what):
    t0 = end_for_the_battery(w)
    before = w.sensor_n
    until(w, t0 + 0.5)
    if what == "duplicate":
        sensor(w, sequence=before)
    elif what == "reordered":
        sensor(w, sequence=before - 1)
    elif what == "old stamp":
        sensor(w, published=t0 - 0.2)                        # it left the driver before the end and was long under way
    elif what == "another process":
        sensor(w, instance="sensor-2", sequence=1, link=1)   # settling: it has verified nothing
    elif what == "not verified":
        sensor(w, link=2)
    else:
        sensor(w, record_age=math.nan)
    until(w, t0 + 1.0)
    sensor(w, ok=False, instance="sensor-2" if what == "another process" else None)
    until(w, t0 + 1.2)
    assert outcome(w) == ([POWER, ROLE], A, SAFETY), what


@pytest.mark.parametrize("order", list(itertools.permutations(["battery", "role", "step"])), ids="-".join)
def test_both_at_one_time_are_both_causes_in_any_order(w, order):
    """The battery and the role fail within one evaluation period, in any order of the callbacks: each once, class A first, one cancellation."""
    w.moving(NAV)
    w.silent |= {"sensor", "power"}
    w.invalid = dict(sequence=w.power_n, since=w.t - 0.15)
    before = w.s._cancellations
    for x in order:
        {"battery": lambda: battery(w), "role": lambda: sensor(w, ok=False), "step": lambda: w.s.step(w.t)}[x]()
        w.t = round(w.t + 0.01, 6)
    w.s.step(w.t)
    codes, cls, out = outcome(w)
    assert sorted(codes) == sorted([POWER, ROLE]) and (cls, out) == (A, SAFETY) and w.s._cancellations == before + 1


def test_h1_manual_mode_keeps_its_single_cause(w):
    t0 = end_for_the_battery(w, MAN)
    until(w, t0 + 1.0)
    sensor(w)
    until(w, t0 + 1.5)
    sensor(w, ok=False)
    until(w, t0 + 2.0)
    assert outcome(w) == ([POWER], B, 0) and ROLE in w.s.state.latches


@pytest.mark.parametrize("answer", [1, 2, None], ids=["confirmed", "refused", "silent"])
def test_h1_the_answer_to_the_cancellation_and_the_role_do_not_mix(w, answer):
    """The mission manager answers late, refuses, or never answers; the role fails between. One request, its own result, one cause."""
    t0 = end_for_the_battery(w)
    asked = w.s.stop.request
    until(w, t0 + 1.0)
    sensor(w)
    until(w, t0 + 1.4)
    sensor(w, ok=False)
    if answer:
        w.over["mission"].update(cancellation_request=asked, cancellation_result=answer, supervisor_epoch=w.s.epoch)
    until(w, t0 + 4.0)
    want = {1: core.CANCEL_CONFIRMED, 2: core.CANCEL_REFUSED, None: core.CANCEL_NOT_CONFIRMED}[answer]
    assert outcome(w) == ([POWER], B, SYSTEM) and w.s.stop.cancellation == want and w.s.stop.request == asked


def test_a_new_mission_has_its_own_record(w):
    """After recovery a new mission ends for the role: class A, and nothing of the former end."""
    end_for_the_battery(w)
    w.silent -= {"sensor", "power"}
    w.over["power"]["validity_losses"] = 1
    w.run(4.0)
    assert w.request(NAV) == (True, [])
    w.run(0.5)
    sensor(w, ok=False)
    assert outcome(w) == ([ROLE], A, SAFETY)


