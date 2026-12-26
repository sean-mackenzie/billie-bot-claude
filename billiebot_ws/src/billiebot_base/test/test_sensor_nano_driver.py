"""E1: the Sensor Nano node from the bytes of a read to what it publishes (INC3-F03, -F04; SVO-PWR-010, MOB-007; #43).

The node, its reader loop, line assembly, queue and executor callbacks are the production ones; the port, the
clock and the order of the callbacks are scripted, so that each order can be chosen. That a delay of the real
executor produces such an order is not shown here. No device and no simulator is used.
"""

import binascii
from types import SimpleNamespace

import pytest
import rclpy

from billiebot_base import sensor_nano_driver as snd
from billiebot_base import sensor_stream as st
from billiebot_base.serial_port import PortLost
from test_driver_config import Snapshot
from test_line_reader import FakeEndpoint

T0 = 100.0
FAULT = [b"E,crc16_self_check_failed\r\n", b"E,crc16_self_check_failed\n"]
PERIOD_MS = {"S": 1000, "I": 20, "M": 100, "B": 200, "P": 500}
BODY = {"I": "1.00000,0.00000,0.00000,0.00000,0.0000,0.0000,0.0000,0.000,0.000,9.810,3,3,3,3",
        "M": "20.000,-5.000,40.000", "B": "712.00", "P": "101325.0,21.50", "S": "1,1,12,0,0,0,0,0"}


def records(start, end, boot=0.0, kinds="SIMBP"):
    """[(receipt time, line)] of the nominal schedule in start <= t < end, in seconds after T0."""
    out, seq = [], 0
    for ms in range(0, round((end - boot) * 1000), 20):
        for k in kinds:
            if ms % PERIOD_MS[k] == 0:
                seq += 1
                if ms >= round((start - boot) * 1000):
                    p = f"{k},{seq},{900_000 + ms * 1000},{BODY[k]}"
                    out.append((T0 + boot + ms / 1000, f"{p}*{binascii.crc_hqx(p.encode(), 0xFFFF):04X}\n".encode()))
    return out


class ScriptedPort:
    """Each read takes the next step: (time, bytes), a callable, or an exception to raise."""

    def __init__(self, rig, steps):
        self.rig, self.steps = rig, list(steps)

    def read(self, timeout):
        while self.steps:
            step = self.steps.pop(0)
            if isinstance(step, Exception):
                raise step
            if callable(step):
                step()
                continue
            self.rig.t = step[0]
            return step[1]
        self.rig.node.reader._stop.set()
        return b""

    def close(self):
        pass


class Rig:
    def __init__(self, node):
        self.node, self.t, self.published = node, T0, []
        node.reader.clock = lambda: self.t
        publish = node._publish_measurement

        def record(m):
            self.published.append((m.type, m.receipt - T0))
            publish(m)
        node._publish_measurement = record
        self.messages = {n: self._spy(n) for n in ("battery", "mag", "pressure", "temperature", "status")}

    def _spy(self, name):
        sent, publisher = [], getattr(self.node, name)
        setattr(self.node, name, SimpleNamespace(publish=lambda m: (sent.append(m), publisher.publish(m))))
        return sent

    def at(self, t, *callbacks):
        """A step: at time t the executor runs these callbacks ('tick' is the 0.1 s timer, 'drain' the reader's event)."""
        def step():
            self.t = T0 + t
            for c in callbacks:
                {"tick": self.node._tick, "drain": self.node._drain}[c]()
        return step

    def run(self, *ports):
        self.node.reader.endpoint = FakeEndpoint([ScriptedPort(self, p) for p in ports])
        self.node.reader._stop.wait = lambda timeout: self.node.reader._stop.is_set()
        self.node.reader._run()
        return self

    @property
    def link(self):
        return self.messages["status"][-1]


@pytest.fixture(scope="module")
def snap(tmp_path_factory):
    return Snapshot(tmp_path_factory.mktemp("snapshot"))


@pytest.fixture
def rig(snap, tmp_path, monkeypatch, record_property):
    record_property("configuration_identity", snap.configuration)
    monkeypatch.setenv("BILLIEBOT_NON_PHYSICAL", "1")
    holder = SimpleNamespace(t=T0)
    monkeypatch.setattr(snd, "time", SimpleNamespace(monotonic=lambda: holder.rig.t if hasattr(holder, "rig") else T0))
    monkeypatch.setattr(snd.LineReader, "start", lambda self: None)
    args = {"effective_dir": snap.dir, "configuration_identity": snap.configuration, "snapshot_identity": snap.snapshot,
            "data_source": "MOCK", "port": "unused", "endpoint_dir": tmp_path}
    rclpy.init(args=["--ros-args"] + [x for k, v in args.items() for x in ("-p", f"{k}:='{v}'")])
    node = snd.SensorNanoDriver()
    assert node.invalid == "" and node.reader is not None
    holder.rig = Rig(node)
    yield holder.rig
    node.destroy_node()
    rclpy.shutdown()


def warm(rig, until, boot=0.0, start=None):
    """Records with prompt callbacks."""
    steps = [rig.at(boot, "drain")]
    for t, line in records(boot if start is None else start, until, boot):
        steps += [(t, line), rig.at(t - T0, "drain")]
    return steps


ORDERS = [("tick", "drain"), ("drain", "tick"), ("tick", "tick", "drain")]


# ------------------------------------------------------------------------------------ F03: settling time
@pytest.mark.parametrize("order", ORDERS)
def test_a_settling_batch_processed_after_3_s_proves_and_publishes_nothing(rig, order):
    rig.run([rig.at(0.0, "drain"), *records(0.9, 3.0), rig.at(3.05, *order)])
    s = rig.node.stream
    assert s.state == st.VERIFYING and s.role == st.ROLE_IN_PROGRESS and rig.published == []
    assert [x.records_accepted for x in rig.link.streams] == [0] * 5 and not any(x.fresh for x in rig.link.streams)
    assert not rig.link.self_check_valid and rig.link.link_state == st.VERIFYING
    assert not any(rig.messages[n] for n in ("battery", "mag", "pressure", "temperature"))


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("late", [3.0, 3.02, 3.14, 3.5])
def test_a_batch_across_the_boundary_counts_from_3_s_exactly(rig, order, late):
    batch = records(0.9, late + 0.001)
    rig.run([rig.at(0.0, "drain"), *batch, rig.at(late, *order)])
    eligible = [t - T0 for t, _ in batch if t - T0 >= 3.0 - 1e-9]
    assert sum(x.records_accepted for x in rig.link.streams) == len(eligible) > 0
    # At 3.0 s all five types are due: S and the first three others are the proof, the next record is a measurement.
    assert rig.node.stream.state == st.STREAMING and rig.published and min(t for _, t in rig.published) >= 3.0 - 1e-9


def test_settling_errors_do_not_count_against_the_stream(rig):
    bad = [(T0 + 2.0 + i / 100, b"x" * 700 + b"\n" if i % 2 else b"B,1,1,1*0000\n") for i in range(60)]
    rig.run([rig.at(0.0, "drain"), *bad, rig.at(3.05, "tick", "drain"), *warm(rig, 5.0, start=3.06)[1:]])
    assert rig.link.link_state == st.STREAMING and rig.link.crc_errors == 30 and rig.link.overlong_lines == 30
    assert not any("rejected" in r for r in rig.link.reasons)


@pytest.mark.parametrize("order", ORDERS)
def test_a_long_executor_delay_is_neither_a_wrong_role_nor_a_loss(rig, order):
    """No callback from 2.5 s to 5.8 s: the eligible records are in the queue and decide."""
    rig.run([*warm(rig, 2.5), *records(2.5, 5.8), rig.at(5.8, *order)])
    assert rig.link.link_state == st.STREAMING and rig.link.role_verification.value == st.ROLE_VERIFIED
    limits = rig.node.stream.settings.freshness_s                           # what waited too long is not published
    assert rig.published and all(t >= 3.0 - 1e-9 and 5.8 - t < limits[k] for k, t in rig.published)


@pytest.mark.parametrize("order", ORDERS)
def test_a_reset_inside_the_queue_settles_from_its_own_time(rig, order):
    rig.run([*warm(rig, 6.0), *records(6.0, 9.0, boot=6.0), rig.at(9.05, *order)])
    assert rig.link.reset_count == 1 and rig.link.link_state == st.VERIFYING and max(t for _, t in rig.published) < 6.0
    assert not any(x.fresh for x in rig.link.streams)


@pytest.mark.parametrize("order", ORDERS)
def test_a_return_after_silence_settles_from_its_first_record(rig, order):
    rig.run([*warm(rig, 5.0), rig.at(7.0, "tick"), rig.at(8.0, "tick"), *records(8.0, 11.0), rig.at(11.05, *order)])
    assert rig.link.reset_count == 0 and rig.link.link_state == st.VERIFYING and max(t for _, t in rig.published) < 5.0


@pytest.mark.parametrize("order", ORDERS)
def test_a_reconnection_settles_again(rig, order):
    """The device restarts with the open: its first record, at 5.9 s, begins the settling time."""
    first = [*warm(rig, 5.0), PortLost("gone")]
    second = [*records(5.9, 8.9, boot=5.0), rig.at(8.95, *order)]
    endpoint = FakeEndpoint([ScriptedPort(rig, first), ScriptedPort(rig, second)], ["", "does not exist"])
    rig.node.reader.endpoint = endpoint
    rig.node.reader._stop.wait = lambda timeout: None
    rig.node.reader._run()
    assert endpoint.opens == 2 and rig.link.link_state == st.VERIFYING and max(t for _, t in rig.published) < 5.0


def test_control_prompt_callbacks_stream_after_settling(rig):
    rig.run(warm(rig, 6.0))
    assert rig.link.link_state == st.STREAMING and min(t for _, t in rig.published) >= 3.0
    assert {k for k, _ in rig.published} == set("SIMBP") and len(rig.messages["battery"]) == 14
    assert all(rig.messages[n] for n in ("mag", "pressure", "temperature"))


# ------------------------------------------------------------------------------------ F04: self-check failure
PHASES = {"startup": 0.1, "settling": 2.0, "streaming": 5.0, "recovery": 7.0}


def before_fault(rig, phase):
    if phase == "recovery":                                                 # settling again after a reset at 6 s
        return [*warm(rig, 6.0), *warm(rig, 7.0, boot=6.0)]
    return warm(rig, PHASES[phase])


@pytest.mark.parametrize("phase", PHASES)
@pytest.mark.parametrize("line", FAULT, ids=["CRLF", "LF"])
@pytest.mark.parametrize("place", ["before the overflow", "in a full queue", "alone"])
def test_the_self_check_failure_survives_an_overflow_in_every_phase(rig, phase, line, place):
    t = PHASES[phase]
    burst = [(T0 + t, x) for _, x in records(t, t + 6.0, boot=6.0 if phase == "recovery" else 0.0)]
    n = snd.QUEUE_LINES
    before, after = {"before the overflow": ([], burst[:n + 1]), "in a full queue": (burst[:n], burst[n:n + 40]), "alone": ([], [])}[place]
    steps = [*before_fault(rig, phase), *before, (T0 + t, line[:9]), (T0 + t, line[9:])]
    mark = []
    rig.run([*steps, lambda: mark.append(len(rig.published)), *after, rig.at(t + 0.01, "tick", "drain"),
             *[(a + 1.0, b) for a, b in burst[-60:]], rig.at(t + 1.1, "drain", "tick")])
    assert rig.link.link_state == st.FAULT and any("self-check failed" in r for r in rig.link.reasons)
    assert all(when <= t for _, when in rig.published)
    assert rig.link.queue_overflows == {"before the overflow": 1, "in a full queue": 40, "alone": 0}[place]
    if place != "in a full queue":                                          # nothing was received before the fault
        assert len(rig.published) == mark[0]


def test_a_report_merged_with_a_cut_record_is_not_recognized(rig):
    """LIMIT, not a wanted behaviour. A device that restarts while it sends a record leaves the beginning of that
    record in front of its report, on one line. SW §14.6 asks for an exact match of the unframed line, so the line is
    a format error; the restart itself is seen, and the device settles and is verified again."""
    record = records(5.0, 5.02)[0][1]
    rig.run([*warm(rig, 5.0), (T0 + 5.0, record[:9]), (T0 + 5.5, FAULT[0]), *records(5.5, 8.4, boot=5.5), rig.at(8.4, "tick")])
    assert rig.link.link_state == st.SETTLING and rig.link.format_errors == 1 and rig.link.reset_count == 1
    assert max(t for _, t in rig.published) < 5.0


def test_repeated_faults_do_not_grow_the_queue_and_keep_the_order(rig):
    sizes = []
    rig.run([*warm(rig, 5.0), *[(T0 + 5.0, FAULT[0])] * 5000, lambda: sizes.append(len(rig.node.reader._items)), rig.at(5.1, "drain")])
    assert sizes == [1] and rig.link.link_state == st.FAULT and rig.link.queue_overflows == 0


def test_no_reset_or_reconnection_clears_the_fault(rig):
    first = [*warm(rig, 5.0), (T0 + 5.0, FAULT[0]), *records(5.0, 9.9)[:snd.QUEUE_LINES + 5], rig.at(9.9, "tick"),
             *warm(rig, 14.0, boot=10.0), PortLost("gone")]
    second = warm(rig, 20.0, boot=15.0)
    rig.node.reader.endpoint = FakeEndpoint([ScriptedPort(rig, first), ScriptedPort(rig, second)], ["", "does not exist"])
    rig.node.reader._stop.wait = lambda timeout: None
    rig.node.reader._run()
    assert rig.node.reader.endpoint.opens == 2
    assert rig.link.link_state == st.FAULT and max(t for _, t in rig.published) < 5.0


def test_control_an_overflow_without_a_fault_is_only_an_overflow(rig):
    batch = records(5.0, 9.6)
    rig.run([*warm(rig, 5.0), *batch, rig.at(9.6, "tick", "drain")])
    assert rig.link.link_state == st.STREAMING and rig.link.queue_overflows == len(batch) - snd.QUEUE_LINES > 0
    assert any("overflowed" in r for r in rig.link.reasons) and max(t for _, t in rig.published) > 9.5
