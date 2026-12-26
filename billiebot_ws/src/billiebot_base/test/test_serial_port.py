"""E1: device ownership, line settings and refusals, on a pseudoterminal of this process (SW §12.2; SVO-MOB-006,
-007, SIM-003; #71, #43). The acceptance of a live simulator's endpoint is E2."""

import json
import os
import pty
import termios

import pytest

from billiebot_base import serial_port as sp


@pytest.fixture
def pair():
    master, slave = pty.openpty()
    path = os.ttyname(slave)
    os.close(slave)
    yield master, path
    try:
        os.close(master)
    except OSError:
        pass


def fd(path, flags=os.O_RDWR):
    return os.open(path, flags | os.O_NOCTTY | os.O_NONBLOCK)


@pytest.mark.parametrize("baud, constant", [(57600, termios.B57600), (115200, termios.B115200)])
def test_line_settings(pair, baud, constant):
    port = sp.SerialPort(fd(pair[1]), baud)
    iflag, oflag, cflag, lflag, ispeed, ospeed, _ = termios.tcgetattr(port.fd)
    assert ispeed == ospeed == constant and iflag == oflag == lflag == 0
    assert not cflag & termios.HUPCL and cflag & termios.CSIZE == termios.CS8
    assert not cflag & (termios.PARENB | termios.CSTOPB) and cflag & termios.CLOCAL
    port.close()


def test_a_second_owner_is_refused_before_it_changes_anything(pair):
    first = sp.SerialPort(fd(pair[1]), 57600)
    before = termios.tcgetattr(first.fd)
    second = fd(pair[1])
    with pytest.raises(sp.PortError, match="another owner"):
        sp.SerialPort(second, 115200)
    assert termios.tcgetattr(first.fd) == before
    with pytest.raises(OSError):
        os.fstat(second)                                                    # closed by the refusal
    first.close()
    sp.SerialPort(fd(pair[1]), 57600).close()                               # the lock ends with its owner


def test_bytes_pass_unchanged_and_reads_have_deadlines(pair):
    port = sp.SerialPort(fd(pair[1]), 57600)
    assert port.read(0.01) == b""
    os.write(pair[0], b"\r\n\x00\x11\x13\xff")
    assert port.read(0.5) == b"\r\n\x00\x11\x13\xff"
    assert port.write(b"e\r", 0.1) == 2 and os.read(pair[0], 10) == b"e\r"
    port.close()
    with pytest.raises(sp.PortLost):
        port.read(0.0)


def test_a_blocked_write_ends_at_its_deadline(pair):
    port = sp.SerialPort(fd(pair[1]), 57600)
    sent = port.write(b"x" * 200_000, 0.05)
    assert 0 < sent < 200_000
    port.close()


def test_the_device_disappearing_is_port_lost(pair):
    port = sp.SerialPort(fd(pair[1]), 57600)
    os.close(pair[0])
    with pytest.raises(sp.PortLost):
        port.read(0.1)
        port.read(0.1)


def test_a_receive_only_port_cannot_write(pair):
    port = sp.SerialPort(fd(pair[1], os.O_RDONLY), 115200, read_only=True)
    with pytest.raises(sp.PortError, match="receive-only"):
        port.write(b"x", 0.1)
    with pytest.raises(OSError):
        os.write(port.fd, b"x")                                             # the descriptor itself refuses
    port.close()


# ------------------------------------------------------------------------------------ authority
NON_PHYSICAL = {"BILLIEBOT_NON_PHYSICAL": "1"}


@pytest.mark.parametrize("source, env, why", [
    ("PHYSICAL", {}, "no physical deployment profile"), ("PHYSICAL", NON_PHYSICAL, "non-physical"), ("MOCK", {}, "non-physical"),
    ("SIMULATED", NON_PHYSICAL, "no serial device"), ("REPLAY", NON_PHYSICAL, "no serial device"), ("", NON_PHYSICAL, "not given"),
    ("mock", NON_PHYSICAL, "no serial device")])
def test_no_authority_opens_nothing(monkeypatch, tmp_path, source, env, why):
    monkeypatch.setattr(sp, "open_validated", lambda *a, **k: pytest.fail("a device was opened"))
    monkeypatch.setattr(sp, "read_endpoint_record", lambda *a: pytest.fail("the record was read"))
    e = sp.Endpoint("motor_nano", source, "/dev/ttyUSB0", str(tmp_path), env)
    assert why in e.refusal and not e.available()
    with pytest.raises(sp.PortError, match=why):
        e.open(57600)


@pytest.mark.parametrize("port, directory", [("", "/x"), ("/dev/pts/0", ""), ("/dev/pts/0", "relative/dir")])
def test_an_endpoint_must_be_named_completely(port, directory):
    assert "must name" in sp.Endpoint("motor_nano", "MOCK", port, directory, NON_PHYSICAL).refusal


def test_a_pty_without_its_simulator_is_refused(pair, tmp_path):
    """The right path, role and device number, but the owner is not a device simulator."""
    st = os.stat(pair[1])
    (tmp_path / "endpoint.json").write_text(json.dumps({
        "format": "billiebot.sim_endpoint/1", "role": "motor_nano", "path": pair[1], "pid": os.getpid(), "data_source": "MOCK",
        "rdev": [os.major(st.st_rdev), os.minor(st.st_rdev)]}))
    e = sp.Endpoint("motor_nano", "MOCK", pair[1], str(tmp_path), NON_PHYSICAL)
    with pytest.raises(sp.PortError, match="endpoint refused"):
        e.open(57600)
    other = sp.Endpoint("sensor_nano", "MOCK", pair[1], str(tmp_path), NON_PHYSICAL)
    with pytest.raises(sp.PortError, match="role"):
        other.open(115200)


def test_an_endpoint_labelled_otherwise_is_refused(pair, tmp_path):
    (tmp_path / "endpoint.json").write_text(json.dumps({
        "format": "billiebot.sim_endpoint/1", "role": "motor_nano", "path": pair[1], "pid": 1, "rdev": [136, 0], "data_source": "PHYSICAL"}))
    with pytest.raises(sp.PortError, match="data source"):
        sp.Endpoint("motor_nano", "MOCK", pair[1], str(tmp_path), NON_PHYSICAL).open(57600)
