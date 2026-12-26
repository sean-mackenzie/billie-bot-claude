"""E1: which encoder measurements confirm that the wheels stopped (INC4-F05; SW §13.9, §23.5; V2-SAF-011, -012; #73, #88).

First the supervisor with messages written by the test, then the supervisor behind the real driver and the code that
publishes its reports, on a scripted Motor Nano.
"""

import importlib.util
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from billiebot_base import motor_nano_driver as node
from billiebot_base import node_support
from billiebot_interfaces.msg import BaseStatus
from billiebot_safety import supervisor_core as core
from world import GW, HOST, MAN, PEER, World

STILL, TURNING = (0.0, 0.0), (20.0, 20.0)


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def stopped(w):
    """Software stop now; from here on the test writes every BaseStatus."""
    w.moving(MAN)
    w.silent.add("base")
    w.s.request_stop("t", "stop", "", w.t)
    w.s.step(w.t)
    assert w.s.stop.revoked == w.t and w.s.stop.cessation == core.CESS_PENDING
    return w.t


def status(w, taken, received, age=None, cpf=STILL, valid=True, instance=None, seq=None, stamp=None, **kw):
    """A status received at `received` whose latest accepted encoder sample was taken at `taken`."""
    w.t = received
    w.n += 1
    m = BaseStatus(instance_id=instance or w.driver, status_sequence=w.n if seq is None else seq, driver_state=core.B_INHIBITED,
                   measured_valid=valid, measured_cpf=list(cpf) if valid else [math.nan] * 2, zero_command=3,
                   measurement_age=received - taken if age is None else age, **kw)
    m.role_verification.value = 2
    w.stamp(m, taken if stamp is None else stamp)
    w.s.on_base_status(m, w.t)
    w.s.step(w.t)
    return w.s.stop.cessation


# ------------------------------------------------------------------------------------- positive control
def test_two_distinct_stationary_measurements_after_the_stop_confirm(w):
    t0 = stopped(w)
    assert status(w, t0 + 0.050, t0 + 0.055) == core.CESS_PENDING
    assert status(w, t0 + 0.083, t0 + 0.090) == core.CESS_CONFIRMED
    assert w.s.stop.delay == pytest.approx(0.083, abs=1e-3)


# ---------------------------------------------------------------------------------------- not two measurements
def test_one_measurement_reported_twice_is_one(w):
    """INC4-F05, as reviewed: received 55 and 95 ms after the stop with ages of 5 and 38 ms, one encoder sample."""
    t0 = stopped(w)
    status(w, t0 + 0.050, t0 + 0.055, age=0.005)
    assert status(w, t0 + 0.050, t0 + 0.095, age=0.038) == core.CESS_PENDING
    for k in range(1, 10):
        assert status(w, t0 + 0.050, t0 + 0.095 + 0.033 * k, age=0.030) == core.CESS_PENDING


def test_measurements_older_than_the_limit_confirm_nothing(w):
    """INC4-F05, as reviewed: every measurement is distinct and 0.6 s old when it arrives (limit 0.5 s)."""
    t0 = stopped(w)
    for k in range(60):
        taken = t0 + 0.05 + 0.033 * k
        got = status(w, taken, taken + 0.6)
        assert got != core.CESS_CONFIRMED
    assert got == core.CESS_UNAVAILABLE


@pytest.mark.parametrize("age, confirmed", [(0.45, True), (0.55, False)])
def test_the_age_limit(w, age, confirmed):
    t0 = stopped(w)
    for k in range(5):
        taken = t0 + 0.05 + 0.033 * k
        got = status(w, taken, taken + age)
    assert (got == core.CESS_CONFIRMED) == confirmed


@pytest.mark.parametrize("taken", [-0.05, -0.001, 0.0])
def test_a_measurement_from_before_the_stop_does_not_count_however_late_it_arrives(w, taken):
    """Its stated age is what it was at publication; the transport added 60 ms that nobody states."""
    t0 = stopped(w)
    status(w, t0 + taken, t0 + 0.070, age=0.005)
    assert status(w, t0 + 0.083, t0 + 0.090) == core.CESS_PENDING
    assert status(w, t0 + 0.116, t0 + 0.120) == core.CESS_CONFIRMED


def test_an_older_measurement_after_a_newer_one_does_not_count(w):
    t0 = stopped(w)
    status(w, t0 + 0.083, t0 + 0.090)
    assert status(w, t0 + 0.050, t0 + 0.095) == core.CESS_PENDING


@pytest.mark.parametrize("field, value", [("stamp", "zero"), ("stamp", "future"), ("age", math.nan), ("age", -0.1), ("cpf", (math.nan, 0.0))])
def test_a_measurement_without_usable_time_or_value_does_not_count(w, field, value):
    t0 = stopped(w)
    for k in range(6):
        taken = t0 + 0.05 + 0.033 * k
        given = {"zero": -w.wall0, "future": taken + 5.0}.get(value, value)
        got = status(w, taken, taken + 0.005, **{field: given})
    assert got != core.CESS_CONFIRMED


# --------------------------------------------------------------------------- interrupted and joined evidence
def test_one_stationary_sample_and_then_no_feedback_confirms_nothing(w):
    t0 = stopped(w)
    status(w, t0 + 0.050, t0 + 0.055)
    for k in range(1, 40):
        got = status(w, t0 + 0.050, t0 + 0.055 + 0.033 * k, valid=False)
        assert got != core.CESS_CONFIRMED
    assert got == core.CESS_UNAVAILABLE


@pytest.mark.parametrize("gap, joined", [(0.066, True), (0.24, True), (0.30, False), (0.49, False), (2.0, False)])
def test_a_gap_in_the_measurements_is_not_bridged(w, gap, joined):
    """Up to 0.25 s the driver measures the whole interval (SW §13.9); after a longer gap it begins again, and what the
    wheels did in between is unknown."""
    t0 = stopped(w)
    status(w, t0 + 0.050, t0 + 0.055)
    w.t = t0 + 0.05 + gap
    assert (status(w, t0 + 0.050 + gap, t0 + 0.055 + gap) == core.CESS_CONFIRMED) == joined


@pytest.mark.parametrize("change", [dict(rejected_samples=1), dict(resets_detected=1), dict(instance="driver-2")])
def test_samples_on_both_sides_of_a_break_are_not_a_pair(w, change):
    """A rejected sample, a Motor Nano reset, another driver process: the measurement began again."""
    t0 = stopped(w)
    status(w, t0 + 0.050, t0 + 0.055)
    assert status(w, t0 + 0.120, t0 + 0.125, **change) != core.CESS_CONFIRMED
    assert status(w, t0 + 0.153, t0 + 0.158, **change) == core.CESS_CONFIRMED


def test_motion_between_two_stationary_samples_starts_again(w):
    t0 = stopped(w)
    status(w, t0 + 0.050, t0 + 0.055)
    status(w, t0 + 0.083, t0 + 0.088, cpf=TURNING)
    assert status(w, t0 + 0.116, t0 + 0.121) == core.CESS_PENDING
    assert status(w, t0 + 0.150, t0 + 0.155) == core.CESS_CONFIRMED


def test_wheels_that_stand_before_the_stop_still_need_two_measurements_after_it(w):
    w.moving(MAN)
    w.silent.add("base")
    t = w.t
    for k in range(1, 6):
        status(w, t + 0.033 * k, t + 0.033 * k + 0.005)
    w.s.request_stop("t", "stop", "", w.t)
    t0 = w.t
    assert status(w, t0 + 0.028, t0 + 0.033) == core.CESS_PENDING
    assert status(w, t0 + 0.061, t0 + 0.066) == core.CESS_CONFIRMED


@pytest.mark.parametrize("step", [-3600.0, 3600.0])
def test_a_step_of_the_system_clock_confirms_nothing_by_itself(w, step):
    t0 = stopped(w)
    status(w, t0 + 0.050, t0 + 0.055)
    w.wall0 += step
    assert status(w, t0 + 0.050, t0 + 0.095, age=0.038, stamp=t0 + 0.050 - step) == core.CESS_PENDING


# ------------------------------------------------------------------------------------- escalation is preserved
@pytest.mark.parametrize("stamp", ["moving on", "repeated"])
def test_continued_motion_latches_after_three_seconds_also_with_doubtful_time(w, stamp):
    """Doubt about the time of a measurement never excuses a wheel that is reported to turn."""
    t0 = stopped(w)
    k, latched = 0, None
    while w.t < t0 + 4.0 and latched is None:
        k += 1
        taken = t0 + 0.033 * k
        status(w, taken, taken + 0.005, cpf=TURNING, stamp=taken if stamp == "moving on" else t0)
        latched = w.t - t0 if core.FLT_UNCOMMANDED in w.s.state.latches else None
    assert 3.0 <= latched <= 3.05 and w.s.stop.cessation == core.CESS_CONTINUES


def test_feedback_that_returns_leads_to_confirmation(w):
    t0 = stopped(w)
    for k in range(1, 30):
        got = status(w, t0 - 0.02, t0 + 0.033 * k, valid=False)
    assert got == core.CESS_UNAVAILABLE
    assert status(w, t0 + 1.000, t0 + 1.005) == core.CESS_PENDING
    assert status(w, t0 + 1.033, t0 + 1.038) == core.CESS_CONFIRMED


# ------------------------------------------------------------------------- the real producer, then the consumer
def fakes():
    path = Path(__file__).resolve().parents[2] / "billiebot_base" / "test" / "fakes.py"
    if "billiebot_base_fakes" not in sys.modules:
        spec = importlib.util.spec_from_file_location("billiebot_base_fakes", path)
        sys.modules["billiebot_base_fakes"] = module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return sys.modules["billiebot_base_fakes"]


class Both:
    """MotorDriver on a scripted port -> MotorNanoDriver._publish -> Supervisor. One clock; the rig's time is the world's."""

    def __init__(self, w, monkeypatch, instance="driver-1"):
        self.w, self.sent = w, []
        self.rig = fakes().Rig()
        self.rig.clock.t = self.rig.port.t_motion = self.rig.port.t_last_m = w.t
        ros = SimpleNamespace(now=lambda: SimpleNamespace(nanoseconds=round((w.wall0 + self.rig.clock.t) * 1e9)))
        monkeypatch.setattr(node_support, "time", SimpleNamespace(monotonic=self.rig.clock))
        self.node = n = SimpleNamespace(
            frames=SimpleNamespace(base_frame="base_link"), cfg=self.rig.cfg, _last_stamp_ns=0, _sequence=0, get_clock=lambda: ros,
            node_status=SimpleNamespace(instance_id=instance), base_status=SimpleNamespace(publish=self.sent.append),
            _publish_odometry=lambda *a: None, _publish_node_status=lambda *a: None)
        n._stamp = lambda t: node.MotorNanoDriver._stamp(n, t)
        n._status = lambda: node.MotorNanoDriver._status(n)

    def publish(self, report):
        node.MotorNanoDriver._publish(self.node, report)
        return self.sent[-1]

    def cycle(self, act=None):
        """One driver cycle; everything else the supervisor listens to goes on in the meantime."""
        m = self.publish(act() if act else self.rig.cycle())
        passed = self.rig.clock.t - self.w.t
        self.w.run(passed, dt=passed)
        self.w.t = self.rig.clock.t
        self.w.s.on_base_status(m, self.w.t)
        self.w.s.step(self.w.t)
        return m

    def driving(self):
        """The supervisor has authorized manual motion and the driver executes a target."""
        w, r = self.w, self.rig
        w.silent.add("base")
        w.identity(HOST)
        w.identity(PEER)
        for _ in range(150):
            self.cycle()
        ok, w.sid, why = w.s.open_session(GW, "click", w.t)
        assert ok, why
        for _ in range(20):
            self.cycle()
        ok, why = w.request(MAN)
        assert ok, why
        r.sup.standby()
        for _ in range(30):
            m = self.cycle(lambda: r.drive(0.1))
        assert w.s.authorized and m.driver_state == BaseStatus.STATE_ACTIVE and m.measured_cpf[0] > 5, w.s.state.latches
        return self

    def stop(self):
        self.w.s.request_stop("t", "stop", "", self.w.t)
        self.rig.sup.standby()
        return self.w.t


def test_every_reported_measurement_has_its_own_identity_and_a_missed_poll_has_none(w, monkeypatch):
    b = Both(w, monkeypatch).driving()
    b.rig.port.rules = [(lambda line: line == b"e", "drop")]
    lost = [b.cycle(lambda: b.rig.drive(0.1)) for _ in range(2)]
    b.rig.port.rules = []
    seen = b.sent[-30:-2] + lost + [b.cycle(lambda: b.rig.drive(0.1)) for _ in range(6)]
    assert not any(m.measured_valid for m in lost) and lost[1].measurement_age > lost[0].measurement_age
    stamps = [core.stamp_ns(m.header) for m in seen if m.measured_valid]
    assert len(stamps) > 20 and all(a < b for a, b in zip(stamps, stamps[1:]))
    for m in seen:                                                  # stamp and age name one instant
        assert core.stamp_ns(m.header) * 1e-9 - w.wall0 <= b.rig.clock.t


def test_a_stop_of_the_real_driver_is_confirmed(w, monkeypatch):
    b = Both(w, monkeypatch).driving()
    b.stop()
    n = 0
    while w.s.stop.cessation != core.CESS_CONFIRMED and n < 10:
        b.cycle()
        n += 1
    assert 2 <= n <= 4 and w.s.stop.zero == BaseStatus.ZERO_ACKNOWLEDGED and 0.03 < w.s.stop.delay < 0.15


def test_the_real_driver_loses_its_feedback_after_one_stationary_sample(w, monkeypatch):
    b = Both(w, monkeypatch).driving()
    b.stop()
    while not (m := b.cycle()).measured_valid or m.measured_cpf[0] >= 1.0:
        pass
    assert w.s.stop.cessation == core.CESS_PENDING
    b.rig.port.rules = [(lambda line: line == b"e", "drop")]
    for _ in range(60):
        b.cycle()
        assert w.s.stop.cessation != core.CESS_CONFIRMED
    assert w.s.stop.cessation == core.CESS_UNAVAILABLE and w.s.stop.zero >= 1


def test_wheels_that_stop_after_a_communication_fault_can_be_confirmed(w, monkeypatch):
    """`m` is not answered any more, `e` is. The driver goes on measuring, and says when."""
    b = Both(w, monkeypatch).driving()
    b.rig.port.rules = [(lambda line: line.startswith(b"m"), "drop")]
    for _ in range(12):
        m = b.cycle(lambda: b.rig.drive(0.1))
    assert m.driver_state == BaseStatus.STATE_FAULT_COMM and core.FLT_COMM in w.s.state.latches
    for _ in range(40):
        m = b.cycle()
    assert m.measured_valid and w.s.stop.cessation == core.CESS_CONFIRMED
    stamps = [core.stamp_ns(x.header) for x in b.sent[-20:] if x.measured_valid]
    assert len(set(stamps)) == len(stamps) > 10


def test_a_restarted_driver_does_not_complete_the_pair_of_its_predecessor(w, monkeypatch):
    b = Both(w, monkeypatch).driving()
    t0 = b.stop()
    while not (m := b.cycle()).measured_valid or m.measured_cpf[0] >= 1.0:
        pass
    assert w.s.stop.cessation == core.CESS_PENDING
    status(w, w.t + 0.030, w.t + 0.035, instance="driver-2", seq=1)
    assert w.s.stop.cessation == core.CESS_PENDING and w.t - t0 < 0.3
    status(w, w.t + 0.030, w.t + 0.035, instance="driver-2", seq=2)
    assert w.s.stop.cessation == core.CESS_CONFIRMED
