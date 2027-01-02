"""INC-5B regressions of the battery monitor (INC5-F04, -F06; #44; V2-PWR-007, -008, -012; OD-INC5-01 to -03, OD-INC5B-02, -03).

`h0_*` failed on the unmodified code of 0c25dfe. `Monitor` runs the production node's callbacks and publication on a controlled clock; only the ROS
endpoints below them are replaced. `Host` is what outlasts a process: clock, date, disk, voltage. Every number is a test number."""

import json
import math
import threading
import time as real_time
from dataclasses import replace
from types import SimpleNamespace

import pytest

from billiebot_interfaces.msg import BatteryRaw, SensorNanoStatus
from billiebot_safety import battery_core as bc
from billiebot_safety import battery_node as node
from billiebot_safety import power_history as ph
from billiebot_safety.battery_core import CRITICAL, NO_DATA, NORMAL, SHUTDOWN, STALE, VALID, WARNING, History
from billiebot_safety.evidence import ReceiptClock
from test_battery_core import GOOD, SET, Bench

NEW = hasattr(ph, "Recorder")
LOW, VERY_LOW, EMPTY = 940.0, 890.0, 840.0           # counts: below warning (9.5 V), critical (9.0 V) and shutdown (8.5 V)


# ------------------------------------------------------------------------------------ F06: the filter
def test_h0_thirteen_records_in_five_seconds_are_not_the_filter():
    """2.5 Hz: 13 of the 25 records. Validity is another matter: it stays."""
    b = Bench()
    s = b.feed(30.0, GOOD, period=0.4)
    assert s.validity == VALID and s.losses == 0
    assert math.isnan(s.filtered) and s.policy == NO_DATA


@pytest.mark.parametrize("period", [0.22, 0.25, 0.3, 0.45, 0.9])
def test_h0_no_lower_rate_fills_it(period):
    s = Bench().feed(40.0, GOOD, period=period)
    assert s.validity == VALID and math.isnan(s.filtered) and s.policy == NO_DATA


@pytest.mark.parametrize("n, filled", [(24, False), (25, True), (26, True)])
def test_h0_the_filter_needs_all_of_its_records(n, filled):
    b = Bench()
    b.feed(n * 0.2)
    assert math.isnan(b.s.filtered) is not filled


def test_h0_a_missing_record_empties_it_until_25_follow():
    b = Bench().normal()
    b.wait(0.2)
    assert b.feed(0.2).validity == VALID and b.s.losses == 0
    assert math.isnan(b.s.filtered) and b.s.policy == NO_DATA, "24 records in the last 5 s"
    assert math.isnan(b.feed(4.6).filtered) and b.feed(0.2).filtered == pytest.approx(10.0)
    assert b.s.policy == NO_DATA and b.feed(9.8).policy == NO_DATA and b.feed(0.2).policy == NORMAL, "NORMAL is qualified again in full"


def test_a_compressed_burst_covers_nothing():
    for period in (0.02, 0.1, 0.18):
        b = Bench()
        b.feed(25 * period, period=period)
        assert b.s.validity == VALID and math.isnan(b.s.filtered)


def stream(b, times, device=None, count=GOOD):
    """Records received at these times; device: the times on the sensor's clock [s], which wraps."""
    for k, x in enumerate(times):
        b.t = 100.0 + x
        b.link()
        b.record(count, device_time_us=None if device is None else round(device[k] * 1e6) % 2**32)
    return b.s


NOMINAL = [0.2 * k for k in range(25)]


@pytest.mark.parametrize("arrival, device, filled", [
    (NOMINAL, NOMINAL, True),
    (NOMINAL, [4294.0 + x for x in NOMINAL], True),                              # the clock of the sensor wraps after 71.6 min
    (NOMINAL, [1.02 * x for x in NOMINAL], True), (NOMINAL, [1.022 * x for x in NOMINAL], False),
    (NOMINAL[:-1] + [5.0], NOMINAL, True), (NOMINAL[:-1] + [5.01], NOMINAL, False),         # the last one arrives late: 5.0 s is the edge
    ([0.2] + NOMINAL[2:] + [4.9], NOMINAL, True), ([0.45] + [x + 0.45 for x in NOMINAL[1:-1]] + [5.0], NOMINAL, False),
    (NOMINAL, [*NOMINAL[:12], *(x + 0.2 for x in NOMINAL[12:])], False),         # one missing on the sensor's clock, whatever the host's says
    (NOMINAL, [x / 2 for x in NOMINAL], False), ([x / 4 for x in NOMINAL], NOMINAL, False)])
def test_the_edges_of_the_window(arrival, device, filled):
    """Which 25 records are the last five seconds: complete by the sensor's clock, and within them by this host's."""
    assert math.isnan(stream(Bench(), arrival, device).filtered) is not filled


@pytest.mark.parametrize("jitter, filled", [(0.0, True), (0.05, True), (0.099, True), (0.11, False)])
def test_without_a_device_time_half_an_interval_is_the_limit(jitter, filled):
    assert math.isnan(stream(Bench(), [*NOMINAL[:-1], 4.8 + jitter]).filtered) is not filled


@pytest.mark.parametrize("gap", [1.4, 2.0])
@pytest.mark.parametrize("order", ["record first", "timer first", "status first"])
def test_h0_a_gap_counts_once_whoever_sees_it_first(gap, order):
    """1.4 s without a record; then a fresh one is handled before or after the timer. The same state follows, with one loss."""
    b = Bench().normal()
    b.t += gap
    if order == "timer first":
        b.b.tick(b.t)
    elif order == "status first":
        b.link()
    assert b.record() and b.s.validity == VALID
    assert (b.s.losses, b.s.policy, math.isnan(b.s.filtered)) == (1, NO_DATA, True)
    b.link()
    b.b.tick(b.t)
    assert b.s.losses == 1
    assert b.feed(4.8 + 9.8).policy == NO_DATA and b.feed(0.2).policy == NORMAL


def test_a_long_stall_with_waiting_messages_counts_one_loss():
    b = Bench().normal()
    b.t += 3.5                                               # longer than the status may be old
    assert not b.record(), "nothing says yet that the device is there"
    b.link()
    b.t += 0.2
    assert b.record() and b.s.losses == 1


def test_h0_persistence_does_not_run_over_a_gap_that_the_record_reports():
    b = Bench()
    b.feed(5.0 + 9.0, LOW)
    b.t += 1.4
    b.record(LOW)
    assert b.s.policy == NO_DATA and not b.b.history.warning


def test_the_deep_path_needs_no_filter():
    b = Bench()
    assert b.feed(1.2, 860.0).policy == CRITICAL and math.isnan(b.s.filtered)


def test_a_duplicate_or_a_late_record_changes_no_coverage():
    b = Bench().normal()
    before, window = b.last, list(b.b._window)
    b.t += 0.05
    for r in (before, replace(before, sequence=before.sequence - 3)):
        assert not b.b.on_record(r, b.t, 0.1)
    assert list(b.b._window) == window and b.s.policy == NORMAL


# --------------------------------------------------------------------------------- F04: processes and disk
class Killed(BaseException):
    pass


class Host:
    def __init__(self, directory, monkeypatch, settings=SET):
        self.dir, self.mp, self.settings = directory, monkeypatch, settings
        self.t, self.date, self.boot, self.count = 1000.0, 1.8e9, "start-1", GOOD
        self.disk = "good"                                   # "good", "failing", "hanging"
        self.seq = 0
        self.io = threading.Condition()                      # one write at a time, as with one process after the other; a write that hangs lets go of it
        real = ph.os.replace

        def rename(a, b):
            if self.disk == "failing":
                raise OSError(5, "Input/output error")
            if self.disk == "hanging":
                if not NEW:
                    raise Killed
                self.io.wait(20)
                raise OSError(5, "the disk did not answer")
            real(a, b)
        monkeypatch.setattr(ph.os, "replace", rename)
        monkeypatch.setattr(node, "time", SimpleNamespace(monotonic=lambda: self.t, time=lambda: self.date + self.t))
        self.m = None

    def store(self):
        return ph.HistoryStore(self.dir, lambda: self.t, lambda: self.t + 7.0, lambda: self.boot) if NEW else ph.HistoryStore(self.dir)

    def service(self, name="service-1", **latched):
        """The synthetic verified boundary. resolves: the critical event it came after (`critical_event`); without it nothing shows that."""
        assert self.store().save(History(name, **latched)) == ""
        return self

    def start(self):
        self.m = Monitor(self)
        self.settle()
        self.m._tick()
        return self.m

    def settle(self, seconds=2.0):
        """Until the writer thread has done what it can; it runs in real time."""
        if NEW and self.disk != "hanging":
            r, end = self.m.recorder, real_time.monotonic() + seconds
            while real_time.monotonic() < end and r._wanted[0] != r._done and not r._failed:
                real_time.sleep(0.001)

    def run(self, seconds, count=None):
        """Records at 5 Hz, a link status every second, the timer; returns the last status."""
        self.count = self.count if count is None else count
        for k in range(round(seconds / 0.2)):
            self.t = round(self.t + 0.2, 6)
            self.seq += 1
            if self.m is not None:
                if k % 5 == 0:
                    self.m.link()
                self.m.record(self.count)
                self.m._tick()
                self.settle()
        return self.m and self.m.last

    def crash(self):
        """The writer thread ends with the process: whatever it was about to do, it puts nothing on the disk any more."""
        with self.io:
            self.m.gone = True
        self.m = None

    def stop(self):
        self.m.finish()
        self.m = None


class Monitor(node.BatteryMonitor):
    def __init__(self, host):                                # not rclpy's: there is no graph
        self.host, self.sent, self.n = host, [], 0
        self.node_status = SimpleNamespace(instance_id=f"monitor-{host.t}", update=lambda *a: None)
        self.status_publisher = SimpleNamespace(publish=self.sent.append)
        self.state_publisher = SimpleNamespace(publish=lambda m: None)
        self.invalid, self.storage, self._expires, self._expired = "", "", None, False
        self._sequence, self._key, self._due, self._told = 0, None, 0.0, None
        store, self.gone = host.store(), False
        if NEW:
            write = store.write

            def alone(body):
                with host.io:
                    host.io.wait_for(lambda: not self.gone)  # for ever, once the process has ended
                    return write(body)
            store.write = alone
        history = store.load()
        self.battery = bc.Battery(host.settings, history, host.t)
        if NEW:
            self.recorder = ph.Recorder(store, history)
        else:
            self.store, self._spaced, self._saved = store, node.Spaced(lambda: host.t), (history.warning, history.critical)
        self.receipts = ReceiptClock(host.t, node.TICK)
        self._publish()

    def get_logger(self):
        return SimpleNamespace(info=lambda *a: None, warning=lambda *a: None, error=lambda *a, **k: None)

    def get_clock(self):
        ns = round((self.host.date + self.host.t) * 1e9)
        from rclpy.time import Time
        return SimpleNamespace(now=lambda: Time(nanoseconds=ns))

    def record(self, count):
        h = self.host
        self.receipts.tick(h.t)
        m = BatteryRaw(adc_mean=count, instance_id="driver-1", stream_generation=1, device_sequence=h.seq, device_time_us=round(h.t * 1e6) % 2**32, crc_valid=True)
        ns = round((h.date + h.t - 0.1) * 1e9)
        m.header.stamp.sec, m.header.stamp.nanosec = ns // 10**9, ns % 10**9
        self._raw(m)

    def link(self):
        self.n += 1
        self._link(SensorNanoStatus(instance_id="driver-1", status_sequence=self.host.seq + 1, stream_generation=1, link_state=bc.LINK_STREAMING))

    @property
    def last(self):
        return self.sent[-1]


def eligible(m) -> bool:
    """The battery part of C5 (supervisor_core)."""
    return m.validity == VALID and m.policy_established and m.history_established and math.isfinite(m.filtered_voltage) and m.policy_state in (NORMAL, WARNING) \
        and not m.critical_latched


@pytest.fixture
def host(tmp_path, monkeypatch):
    h = Host(tmp_path, monkeypatch).service()
    yield h
    if h.m is not None:
        h.crash()
    with h.io:
        h.io.notify_all()


@pytest.mark.parametrize("disk", ["failing", "hanging"])
@pytest.mark.parametrize("count, state", [(LOW, WARNING), (VERY_LOW, CRITICAL)], ids=["warning", "critical"])
def test_h0_a_latch_that_did_not_reach_the_disk_is_not_forgotten(host, disk, count, state):
    """Healthy and on record, then a latch whose write fails or is cut off by the end of the process. The file is the old healthy one. After the
    restart the voltage has recovered; nothing may be eligible under the same boundary, then or at any later start."""
    host.start()
    assert eligible(host.run(16.0))
    host.disk = disk
    try:
        host.run(16.0, count)
    except Killed:
        pass
    assert host.m.last.policy_state in ((state,) if state == WARNING else (CRITICAL, SHUTDOWN)), "published in any case"
    assert disk == "hanging" or not host.m.last.history_established
    host.crash()
    host.disk, host.count = "good", GOOD
    for end in (host.crash, host.stop, host.crash):
        host.start()
        m = host.run(30.0)
        assert not eligible(m) and m.policy_state != NORMAL and not m.history_established
        end()
    host.service("service-2").start()
    assert eligible(host.run(16.0)), "a verified boundary begins anew"


def test_h0_the_hold_time_is_not_granted_again(host):
    """60 s hold, restart at 59 s, seen at 61 s; and a control that was not interrupted."""
    host.start()
    host.run(16.0)
    host.run(1.2, 860.0)
    assert host.m.last.policy_state == CRITICAL
    host.run(58.0, GOOD)
    assert host.m.last.policy_state == CRITICAL
    host.stop()
    host.run(1.0)
    host.start()
    assert host.run(1.0).policy_state == SHUTDOWN
    assert host.run(1.0).critical_latched


def test_the_control_without_an_interruption(host):
    host.start()
    host.run(16.0)
    host.run(1.2, 860.0)
    assert host.run(59.6, GOOD).policy_state == CRITICAL and host.run(0.4).policy_state == SHUTDOWN


def test_h0_many_restarts_do_not_extend_it(host):
    host.start()
    host.run(16.0)
    host.run(1.2, 860.0)
    for _ in range(4):
        host.run(13.0, GOOD)
        assert host.m.last.policy_state == CRITICAL
        host.stop()
        host.run(1.0)
        host.start()
        assert host.m.last.policy_state == CRITICAL
    assert host.run(5.0).policy_state == SHUTDOWN


def test_h0_a_requested_shutdown_stays_requested(host):
    host.start()
    host.run(16.0)
    host.run(8.0, EMPTY)
    assert host.m.last.policy_state == SHUTDOWN
    host.stop()
    host.start()
    assert host.m.last.policy_state == SHUTDOWN and host.run(20.0, GOOD).policy_state == SHUTDOWN


def test_after_an_unfinished_critical_the_request_counts_as_made(host):
    host.start()
    host.run(16.0)
    host.run(1.2, 860.0)
    assert host.m.last.policy_state == CRITICAL
    host.crash()
    host.start()
    assert host.m.last.policy_state == SHUTDOWN and host.m.last.critical_latched


@pytest.mark.parametrize("step", [-86400.0, 86400.0])
def test_the_date_plays_no_part_in_the_hold(host, step):
    host.start()
    host.run(16.0)
    host.run(1.2, 860.0)
    host.stop()
    host.date += step
    host.start()
    assert host.run(57.0, GOOD).policy_state == CRITICAL and host.run(3.0).policy_state == SHUTDOWN


@pytest.mark.parametrize("change", ["another start of the host", "a point ahead", "no point"])
def test_a_hold_time_that_is_not_known_has_passed(host, change):
    host.start()
    host.run(16.0)
    host.run(1.2, 860.0)
    host.stop()
    if change == "another start of the host":
        host.boot = "start-2"
    else:
        body = {k: v for k, v in json.loads((host.dir / ph.FILE).read_text()).items() if k != "sha256"}
        host.store().write({**body, "critical_since": None if change == "no point" else 1e9})
    host.start()
    assert host.m.last.policy_state == SHUTDOWN


def test_orderly_restarts_keep_a_healthy_history(host):
    for _ in range(3):
        host.start()
        assert eligible(host.run(16.0))
        host.stop()


@pytest.mark.parametrize("count, state", [(LOW, WARNING), (VERY_LOW, CRITICAL)])
def test_latches_survive_rebound_loss_of_validity_and_orderly_restarts(host, count, state):
    host.start()
    host.run(16.0)
    host.run(16.0, count)
    for _ in range(2):
        assert host.run(6.0, GOOD).policy_state == state
        host.t += 1.6
        host.m._tick()
        assert host.m.last.validity == STALE and host.m.last.policy_state == state
        host.stop()
        host.start()
        assert host.m.last.policy_state == state and host.m.last.history_established


def test_a_healthy_history_does_not_outlive_a_crash(host):
    """The price of it: nothing tells a crash without a loss from one with a lost warning."""
    host.start()
    assert eligible(host.run(16.0))
    host.crash()
    host.start()
    m = host.run(30.0)
    assert not eligible(m) and any(ph.NOT_CLOSED in r for r in m.reasons)


def test_nothing_is_eligible_before_the_file_is_marked(host):
    host.disk = "failing"
    host.start()
    m = host.run(20.0)
    assert not m.history_established and not eligible(m)
    host.disk = "good"
    end = real_time.monotonic() + ph.RETRY + 10.0           # the writer tries again by itself; how soon it gets the processor is not the subject
    while host.m.recorder.problem and real_time.monotonic() < end:
        real_time.sleep(0.01)
    assert eligible(host.run(0.4))


@pytest.mark.parametrize("disk", ["failing", "hanging"])
def test_no_publication_waits_for_the_disk(host, disk):
    host.start()
    host.run(16.0)
    host.disk = disk
    host.run(16.0, LOW)
    t0, began = host.t, real_time.monotonic()
    while host.m.last.policy_state not in (CRITICAL, SHUTDOWN):
        host.run(0.2, 860.0)
    assert host.t - t0 <= 1.2 + 1e-6 and real_time.monotonic() - began < 1.0


def test_a_write_that_hangs_is_reported(host):
    host.start()
    host.run(16.0)
    host.disk = "hanging"
    host.run(15.2, LOW)
    assert host.m.last.policy_state == WARNING
    real_time.sleep(ph.LATE + 0.1)
    assert not host.run(0.2).history_established


def test_an_end_that_cannot_write_leaves_the_file_open(host, monkeypatch):
    host.start()
    host.run(16.0)
    monkeypatch.setattr(ph, "CLOSE", 0.3)
    monkeypatch.setattr(ph.Recorder.close, "__defaults__", (0.3,))
    host.disk = "failing"
    host.stop()
    host.disk = "good"
    host.start()
    assert not host.run(20.0).history_established


def test_an_unfinished_start_changes_nothing(host):
    """Ended before the mark was made: this monitor has not relied on anything."""
    before = (host.dir / ph.FILE).read_bytes()
    host.disk = "failing"
    host.start()
    host.crash()
    assert (host.dir / ph.FILE).read_bytes() == before
    host.disk = "good"
    host.start()
    assert eligible(host.run(16.0))


def test_the_file_of_the_former_format_is_not_known(tmp_path):
    import hashlib
    body = {"boundary": "b", "critical": False, "format": "billiebot.power_history/1", "warning": False}
    (tmp_path / ph.FILE).write_text(json.dumps({**body, "sha256": hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}))
    assert not ph.HistoryStore(tmp_path).load().established
