"""E1: the Sensor Nano reader thread's queue and port lifetime (SW §14.2, §14.3; #43), without a device."""

import threading
import time

from billiebot_base.sensor_nano_driver import LineReader
from billiebot_base.serial_port import PortError, PortLost


class FakePort:
    def __init__(self, chunks):
        self.chunks, self.closed = list(chunks), False

    def read(self, timeout):
        if not self.chunks:
            time.sleep(min(timeout, 0.005))
            return b""
        c = self.chunks.pop(0)
        if isinstance(c, Exception):
            raise c
        return c

    def close(self):
        self.closed = True


class FakeEndpoint:
    refusal = ""

    def __init__(self, ports, problems=()):
        self.ports, self.problems, self.opens, self.read_only = list(ports), list(problems), 0, []

    def problem(self):
        return self.problems.pop(0) if self.problems else ""

    def open(self, baud, read_only=False):
        self.opens += 1
        self.read_only.append((baud, read_only))
        p = self.ports.pop(0)
        if isinstance(p, Exception):
            raise p
        return p


def run(endpoint, until, capacity=256, timeout=3.0):
    got, ready = [], threading.Event()
    r = LineReader(endpoint, ready.set, capacity)
    r.start()
    end = time.monotonic() + timeout
    while time.monotonic() < end and not until(got):
        ready.wait(0.01)
        ready.clear()
        got += r.take()
    r.stop()
    return got


def kinds(got):
    return [k for k, *_ in got]


def test_overflow_drops_the_oldest_lines_and_counts_them():
    r = LineReader(FakeEndpoint([]), lambda: None, capacity=5)
    r.put("opened", None, 0.0)
    for i in range(12):
        r.put("line", f"L{i}", float(i))
    items = r.take()
    assert items[0][:2] == ("overflow", 7) and items[1][0] == "opened"
    assert [d for k, d, _ in items if k == "line"] == ["L7", "L8", "L9", "L10", "L11"]
    assert r.take() == []


def test_lines_carry_the_receipt_time_of_their_read():
    got = run(FakeEndpoint([FakePort([b"A\r\nB", b"C\nD\n"])]), lambda g: kinds(g).count("line") == 3)
    lines = [(d, t) for k, d, t in got if k == "line"]
    assert [d.rstrip("\r") for d, _ in lines] == ["A", "BC", "D"] and lines[1][1] == lines[2][1] >= lines[0][1]


def test_overlong_lines_are_reported():
    got = run(FakeEndpoint([FakePort([b"x" * 600, b"tail\n", b"ok\n"])]), lambda g: "line" in kinds(g))
    assert [d for k, d, _ in got if k == "overlong"] == [1] and [d for k, d, _ in got if k == "line"] == ["ok"]


def test_receive_only_and_one_reopen_after_the_endpoint_returned():
    e = FakeEndpoint([FakePort([PortLost("gone")]), FakePort([b"back\n"])], [""] + ["does not exist"] * 3)
    got = run(e, lambda g: "line" in kinds(g))
    assert kinds(got) == ["opened", "lost", "absent", "opened", "line"] and e.opens == 2
    assert set(e.read_only) == {(115200, True)}


def test_a_refused_open_is_not_retried_while_the_endpoint_stays():
    e = FakeEndpoint([PortError("locked by another owner")] * 5)
    got = run(e, lambda g: False, timeout=0.7)
    assert kinds(got) == ["refused"] and e.opens == 1


def test_no_authority_ends_the_reader():
    e = FakeEndpoint([])
    e.refusal = "not authorized"
    e.problem = lambda: e.refusal
    assert kinds(run(e, lambda g: False, timeout=0.4)) == ["refused"] and e.opens == 0


def test_a_missing_endpoint_is_named_once():
    e = FakeEndpoint([FakePort([])], ["no simulator endpoint record"] * 2)
    got = run(e, lambda g: "opened" in kinds(g))
    assert [(k, d) for k, d, _ in got] == [("absent", "no simulator endpoint record"), ("opened", None)]


def test_only_the_first_self_check_failure_is_kept_and_nothing_drops_it():
    r = LineReader(FakeEndpoint([]), lambda: None, capacity=5)
    r.put("line", "old", 0.0)
    for i in range(50):
        r.put("line", "E,crc16_self_check_failed\r", 1.0 + i)
        r.put("line", f"L{i}", 1.0 + i)
        assert len(r._items) <= 6
    items = r.take()
    assert [(k, t) for k, _, t in items[1:]][0] == ("self_check_failed", 1.0) and kinds(items).count("self_check_failed") == 1
    r.put("line", "E,crc16_self_check_failed", 99.0)
    assert r.take() == []


def test_overlong_reports_keep_their_receipt_time_and_are_bounded():
    r = LineReader(FakeEndpoint([]), lambda: None, capacity=5)
    for i in range(3):
        r.put("overlong", 1, float(i))
    assert r.take() == [("overlong", 1, 0.0), ("overlong", 1, 1.0), ("overlong", 1, 2.0)]
    for i in range(100):
        r.put("overlong", 1, float(i))
    assert len(r._items) == 5 and r.take()[0][:2] == ("overflow", 95)
