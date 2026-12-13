"""Shared helpers of the billiebot_sim E1 tests (no ROS, no PTY, no device).

Expected results in these tests are derived from the committed firmware source and the SW §12.3 /
§12.4 / §13.6 contracts, with the derivation written next to the assertion. They are never read back
from the simulator. Every scenario here is synthetic.
"""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest

from billiebot_sim.events import EventLog
from billiebot_sim.motor_nano.device import MotorNanoDevice
from billiebot_sim.motor_nano.firmware import MotorNanoFirmware

BOOT_MS = 100  # short synthetic boot interval for the tests


def booted_motor(config=None, faults=None, seed=0) -> MotorNanoDevice:
    """A Motor Nano device whose application has started (millis() == 0 at simulation 100 ms)."""
    d = MotorNanoDevice({"boot_silent_ms": BOOT_MS, **(config or {})}, faults, seed)
    d.advance_to(BOOT_MS * 1000)
    assert d.state == "RUNNING" and d.fw.millis == 0
    d.read()
    return d


def cmd(d, text: str, wait_ms: int = 20) -> bytes:
    d.write(text.encode("latin-1"))
    d.advance(wait_ms * 1000)
    return d.read()


class FwHarness:
    """The firmware model alone, stepped one loop() pass per millisecond with no wheel model, so that
    encoder counts are set by the test exactly."""

    def __init__(self):
        self.fw = MotorNanoFirmware(EventLog("motor_nano", lambda: 0))
        self.out = b""
        self.pass_at(0)

    def pass_at(self, millis: int) -> bytes:
        self.fw.millis = millis
        out = self.fw.loop_pass()
        self.out += out
        return out

    def run(self, start: int, end: int) -> None:
        for m in range(start, end + 1):
            self.pass_at(m)

    def send(self, text: str, millis: int) -> bytes:
        self.fw.receive(text.encode("latin-1"))
        return self.pass_at(millis)


@pytest.fixture
def fwh() -> FwHarness:
    return FwHarness()


def repo_root() -> Path:
    env = os.environ.get("BILLIEBOT_CONFIG_ROOT")
    if env and (Path(env) / "firmware").is_dir():
        return Path(env)
    for p in Path(__file__).resolve().parents:
        if (p / "firmware" / "sensor_nano" / "sensor_nano.ino").is_file():
            return p
    pytest.fail("repository root not found (set BILLIEBOT_CONFIG_ROOT); these tests are never skipped")


def historical_parser():
    """The existing pure-Python Sensor Nano parser, loaded from its source file as an independent
    consumer for cross-checks. Test-only: billiebot_sim does not depend on billiebot_sensor_tests."""
    path = (repo_root() / "billiebot_ws/src/billiebot_sensor_tests/billiebot_sensor_tests/sensor_nano/protocol.py")
    spec = importlib.util.spec_from_file_location("historical_sensor_nano_protocol", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
