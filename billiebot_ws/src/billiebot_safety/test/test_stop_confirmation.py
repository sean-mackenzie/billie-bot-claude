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
    w.statuses += 1
    m = BaseStatus(instance_id=instance or w.driver, status_sequence=w.statuses if seq is None else seq, driver_state=core.B_INHIBITED,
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


# ------------------------------------------------------------- statuses that did not arrive, samples that aged (INC4B-F03)
def series(w, t0, cpf, lose=(), **kw):
    """Consecutive statuses at 30 Hz, one per entry; those in `lose` are published and never received."""
    got = []
    for k, x in enumerate(cpf):
        if k in lose:
            w.statuses += 1
            continue
        got.append(status(w, t0 + 0.050 + k / 30, t0 + 0.055 + k / 30, cpf=x, **kw))
    return got


def test_motion_in_a_lost_status_is_not_bridged(w):
    """INC4B-F03, as reviewed: 0, 20, 0 counts/frame. All three received: pending. Without the second: it must not be confirmed."""
    t0 = stopped(w)
    assert series(w, t0, [STILL, TURNING, STILL]) == [core.CESS_PENDING] * 3
    assert series(w, w.t, [STILL, STILL])[-1] == core.CESS_CONFIRMED


@pytest.mark.parametrize("lost", [1, 2, 3, 5])
def test_a_gap_in_the_sequence_ends_the_pair_and_a_new_pair_confirms(w, lost):
    """INC4B-F03, as reviewed. Up to five statuses lie within the interval over which the driver measures; what they said is unknown."""
    t0 = stopped(w)
    cpf = [STILL] + [TURNING] * lost + [STILL]
    assert core.CESS_CONFIRMED not in series(w, t0, cpf, lose=range(1, 1 + lost))
    assert w.s.wheels_stand(w.t) is None
    assert status(w, w.t + 0.028, w.t + 0.033) == core.CESS_CONFIRMED


def test_every_second_status_lost_never_confirms(w):
    t0 = stopped(w)
    got = series(w, t0, [STILL] * 40, lose=range(1, 40, 2))
    assert core.CESS_CONFIRMED not in got


@pytest.mark.parametrize("polls", [1, 2, 5])
def test_a_missed_poll_that_was_reported_hides_nothing(w, polls):
    """The statuses are all there and say that no sample was taken; the next sample counts everything since the last one."""
    t0 = stopped(w)
    status(w, t0 + 0.050, t0 + 0.055)
    for k in range(1, polls + 1):
        assert status(w, t0 + 0.050, t0 + 0.055 + k / 30, valid=False) != core.CESS_CONFIRMED
    at = 0.050 + (polls + 1) / 30
    assert status(w, t0 + at, t0 + at + 0.005) == core.CESS_CONFIRMED


def test_a_status_received_out_of_order_ends_the_pair(w):
    t0 = stopped(w)
    n = w.statuses
    status(w, t0 + 0.050, t0 + 0.055, seq=n + 1)
    status(w, t0 + 0.116, t0 + 0.121, seq=n + 3)
    assert status(w, t0 + 0.083, t0 + 0.122, seq=n + 2, cpf=TURNING) != core.CESS_CONFIRMED
    assert status(w, t0 + 0.150, t0 + 0.155, seq=n + 4) == core.CESS_PENDING
    assert status(w, t0 + 0.183, t0 + 0.188, seq=n + 5) == core.CESS_CONFIRMED


def test_a_first_sample_that_is_too_old_at_confirmation_does_not_count(w):
    """INC4B-F03, as reviewed: taken 0.05 and 0.15 s after the stop, received at 0.10 and 0.57 s: 0.52 and 0.42 s old then."""
    t0 = stopped(w)
    status(w, t0 + 0.050, t0 + 0.100)
    assert status(w, t0 + 0.150, t0 + 0.570) != core.CESS_CONFIRMED
    assert status(w, t0 + 0.550, t0 + 0.590) == core.CESS_PENDING


@pytest.mark.parametrize("age, confirmed", [(0.499, True), (0.500, True), (0.501, False)])
def test_both_samples_are_at_most_half_a_second_old(w, age, confirmed):
    t0 = stopped(w)
    status(w, t0 + 0.050, t0 + 0.100)
    assert (status(w, t0 + 0.150, t0 + 0.050 + age) == core.CESS_CONFIRMED) == confirmed


@pytest.mark.parametrize("cpf, still", [(0.999999, True), (1.0, False), (-1.0, False), (-0.999999, True), (1.000001, False)])
@pytest.mark.parametrize("wheel", [0, 1])
def test_one_count_per_frame_is_motion(w, wheel, cpf, still):
    t0 = stopped(w)
    x = (cpf, 0.0) if wheel == 0 else (0.0, cpf)
    assert (series(w, t0, [x, x])[-1] == core.CESS_CONFIRMED) == still


@pytest.mark.parametrize("taken, counts", [(0.009, False), (0.0101, True)])
def test_the_first_sample_is_later_than_the_stop_by_more_than_its_uncertainty(w, taken, counts):
    t0 = stopped(w)
    status(w, t0 + taken, t0 + taken + 0.005)
    assert (status(w, t0 + taken + 0.033, t0 + taken + 0.038) == core.CESS_CONFIRMED) == counts


@pytest.mark.parametrize("jitter", [(0.030, 0.037), (0.034, 0.034), (0.001, 0.066)])
def test_jitter_of_consecutive_statuses_does_not_matter(w, jitter):
    t0 = stopped(w)
    a, b = jitter
    status(w, t0 + 0.050, t0 + 0.052 + a)
    assert status(w, t0 + 0.050 + max(a, b), t0 + 0.055 + a + b) == core.CESS_CONFIRMED


def test_a_driver_without_an_identity_confirms_nothing(w):
    t0 = stopped(w)
    for k in range(5):
        got = status(w, t0 + 0.05 + 0.033 * k, t0 + 0.055 + 0.033 * k, instance=" ", seq=k + 1)
    assert got != core.CESS_CONFIRMED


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
            get_logger=lambda: SimpleNamespace(info=lambda text: None), _publish_odometry=lambda *a: None, _publish_node_status=lambda *a: None)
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


def test_reports_the_driver_node_dropped_leave_a_gap_in_the_sequence(w, monkeypatch):
    """INC4B-F03, the producer. The node keeps the last 30 reports; when its executor is held up longer, the oldest are lost. The
    published sequence is that of the driver's cycles, so that the receiver can tell."""
    b = Both(w, monkeypatch).driving()
    before = b.cycle(lambda: b.rig.drive(0.1)).status_sequence
    for _ in range(3):
        b.rig.drive(0.1)                                             # reports nobody published
    assert b.cycle(lambda: b.rig.drive(0.1)).status_sequence == before + 4
    after = [b.cycle(lambda: b.rig.drive(0.1)).status_sequence for _ in range(3)]
    assert after == [before + 5, before + 6, before + 7]


def test_a_status_the_real_driver_lost_between_two_stationary_ones(w, monkeypatch):
    """The wheels stand, then turn for one frame that is lost, then stand."""
    b = Both(w, monkeypatch).driving()
    b.stop()
    while not (m := b.cycle()).measured_valid or m.measured_cpf[0] >= 1.0:
        pass
    assert w.s.stop.cessation == core.CESS_PENDING
    b.rig.port.counts[0] += 20
    lost = b.publish(b.rig.cycle())
    assert lost.measured_cpf[0] > 5
    b.cycle()
    assert w.s.stop.cessation == core.CESS_PENDING
    b.cycle()
    assert w.s.stop.cessation == core.CESS_CONFIRMED
