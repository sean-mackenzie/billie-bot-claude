"""E1: fail-closed endpoint validation (SW §31.3, V2-SIM-003). Linux (development container) only.

Each case is refused before anything is opened. The accepted path (a live simulator's PTY) is
exercised end to end in the E2 tier (billiebot_tests/e2/test_e2_isolation.py).
"""

import json
import os
import subprocess

import pytest

from billiebot_common import serial_endpoint as isolation  # the implementation (moved in INC-3)
from billiebot_sim.isolation import (ENDPOINT_FILE, FORMAT, EndpointError, open_validated, read_endpoint_record,
                                     validate_endpoint)


def _record(tmp_path, **kw):
    rec = {"format": FORMAT, "role": "motor_nano", "path": "/dev/pts/999", "rdev": [136, 999], "pid": os.getpid()}
    rec.update(kw)
    (tmp_path / ENDPOINT_FILE).write_text(json.dumps(rec))
    return rec


@pytest.fixture
def pty():
    m, s = os.openpty()
    path = os.ttyname(s)
    st = os.fstat(s)
    yield path, [os.major(st.st_rdev), os.minor(st.st_rdev)]
    os.close(s)
    os.close(m)


def test_missing_record_means_missing_simulator(tmp_path):
    with pytest.raises(EndpointError, match="missing simulator"):
        read_endpoint_record(tmp_path, "motor_nano")


def test_record_must_be_a_regular_file_of_the_right_format_and_role(tmp_path):
    _record(tmp_path)
    assert read_endpoint_record(tmp_path, "motor_nano")["role"] == "motor_nano"
    with pytest.raises(EndpointError, match="role"):
        read_endpoint_record(tmp_path, "sensor_nano")
    _record(tmp_path, format="other")
    with pytest.raises(EndpointError, match="format"):
        read_endpoint_record(tmp_path, "motor_nano")
    (tmp_path / ENDPOINT_FILE).unlink()
    elsewhere = tmp_path / "elsewhere.json"
    elsewhere.write_text("{}")
    (tmp_path / ENDPOINT_FILE).symlink_to(elsewhere)
    with pytest.raises(EndpointError, match="regular file"):
        read_endpoint_record(tmp_path, "motor_nano")


@pytest.mark.parametrize("path", ["", "relative/pts/1", "/dev/ttyUSB0", "/dev/ttyACM0", "/dev/billiebot/motor_nano"])
def test_paths_other_than_the_recorded_endpoint_are_refused(tmp_path, path):
    rec = _record(tmp_path)
    with pytest.raises(EndpointError):
        validate_endpoint(path, rec)


def test_non_string_path_refused(tmp_path):
    with pytest.raises(EndpointError):
        validate_endpoint(None, _record(tmp_path))


def test_symlink_alias_of_a_pty_is_refused(tmp_path, pty):
    path, rdev = pty
    alias = tmp_path / "ttyBillie"
    alias.symlink_to(path)
    rec = _record(tmp_path, path=str(alias), rdev=rdev)
    with pytest.raises(EndpointError, match="alias"):
        validate_endpoint(str(alias), rec)


def test_regular_file_and_non_pty_character_devices_are_refused(tmp_path):
    f = tmp_path / "fake_tty"
    f.write_text("")
    with pytest.raises(EndpointError, match="not a character device"):
        validate_endpoint(str(f), _record(tmp_path, path=str(f)))
    st = os.stat("/dev/null")
    rec = _record(tmp_path, path="/dev/null", rdev=[os.major(st.st_rdev), os.minor(st.st_rdev)])
    with pytest.raises(EndpointError, match="not a pseudoterminal"):
        validate_endpoint("/dev/null", rec)


def test_stale_device_number_is_refused(tmp_path, pty):
    path, rdev = pty
    with pytest.raises(EndpointError, match="device number"):
        validate_endpoint(path, _record(tmp_path, path=path, rdev=[rdev[0], rdev[1] + 1]))


def test_endpoint_whose_simulator_exited_is_refused(tmp_path, pty):
    path, rdev = pty
    p = subprocess.Popen(["true"])
    p.wait()
    with pytest.raises(EndpointError, match="not running"):
        validate_endpoint(path, _record(tmp_path, path=path, rdev=rdev, pid=p.pid))


def test_endpoint_held_by_a_process_that_is_not_a_simulator_is_refused(tmp_path, pty):
    path, rdev = pty
    with pytest.raises(EndpointError, match="not a billiebot_sim"):
        validate_endpoint(path, _record(tmp_path, path=path, rdev=rdev, pid=os.getpid()))


def test_deleted_endpoint_is_refused(tmp_path):
    with pytest.raises(EndpointError, match="does not exist"):
        validate_endpoint("/dev/pts/987654", _record(tmp_path, path="/dev/pts/987654"))


# ------------------------------------------------------------ ownership (INC2-F03, regression)
_HOLDER = """
import os, sys, time
m, s = os.openpty()
print(os.ttyname(s), os.major(os.fstat(s).st_rdev), os.minor(os.fstat(s).st_rdev), flush=True)
os.close(s)
time.sleep(60)
"""


def _named_process(code: str) -> subprocess.Popen:
    """A live process whose command line names billiebot_sim (as a simulator's does)."""
    return subprocess.Popen(["python3", "-c", code, "billiebot_sim"], stdout=subprocess.PIPE, text=True)


def test_live_named_process_holding_no_pty_master_is_refused(tmp_path, pty):
    """Ownership that cannot be established (no tty-index anywhere in fdinfo) is a refusal, not a pass."""
    path, rdev = pty
    p = _named_process("import time; time.sleep(60)")
    try:
        with pytest.raises(EndpointError, match="cannot be established"):
            validate_endpoint(path, _record(tmp_path, path=path, rdev=rdev, pid=p.pid))
    finally:
        p.kill()
        p.wait()


def test_named_process_holding_another_pty_master_is_refused(tmp_path, pty):
    path, rdev = pty
    p = _named_process(_HOLDER)
    try:
        p.stdout.readline()
        with pytest.raises(EndpointError, match="no longer holds"):
            validate_endpoint(path, _record(tmp_path, path=path, rdev=rdev, pid=p.pid))
    finally:
        p.kill()
        p.wait()


def test_unobservable_ownership_is_refused(tmp_path, pty, monkeypatch):
    path, rdev = pty
    p = _named_process("import time; time.sleep(60)")
    monkeypatch.setattr(isolation, "_master_held", lambda pid, minor: None)
    try:
        with pytest.raises(EndpointError, match="cannot be established"):
            validate_endpoint(path, _record(tmp_path, path=path, rdev=rdev, pid=p.pid))
    finally:
        p.kill()
        p.wait()


def test_endpoint_of_a_live_holder_is_accepted_and_rechecked_after_the_open(tmp_path, monkeypatch):
    p = _named_process(_HOLDER)
    try:
        path, major, minor = p.stdout.readline().split()
        rec = _record(tmp_path, path=path, rdev=[int(major), int(minor)], pid=p.pid)
        assert validate_endpoint(path, rec) == path
        fd = open_validated(path, rec)
        os.close(fd)
        # Ownership lost between the check and the open: the descriptor is refused (and closed).
        answers = iter([True, None])
        monkeypatch.setattr(isolation, "_master_held", lambda pid, m: next(answers))
        before = set(os.listdir("/proc/self/fd"))
        with pytest.raises(EndpointError, match="cannot be established"):
            open_validated(path, rec)
        assert set(os.listdir("/proc/self/fd")) <= before
    finally:
        p.kill()
        p.wait()
