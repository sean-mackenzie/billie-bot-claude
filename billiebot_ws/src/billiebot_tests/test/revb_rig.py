"""The production motor driver core on the RevB firmware model, on one controlled clock (E1; no ROS, no PTY).

`Rig`, `Clock` and the publishers of leases and commands are those of the billiebot_base tests. In place of their scripted port
stands `ModelPort`: the bytes go to billiebot_sim's MotorNanoDevice, whose PID frames and synthetic wheels answer. Time passes
only while the driver waits or the test lets it pass, to 0.1 ms. What the wheels do is a model, not a motor."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from billiebot_sim.motor_nano.device import MotorNanoDevice

STEP = 1e-4


def fakes():
    path = Path(__file__).resolve().parents[2] / "billiebot_base" / "test" / "fakes.py"
    if "billiebot_base_fakes" not in sys.modules:
        spec = importlib.util.spec_from_file_location("billiebot_base_fakes", path)
        sys.modules["billiebot_base_fakes"] = module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return sys.modules["billiebot_base_fakes"]


class ModelPort:
    def __init__(self, clock, faults=(), **config):
        self.clock, self.t0 = clock, clock.t
        self.device = MotorNanoDevice({"boot_silent_ms": 1000, "trace_frames": True, **config}, list(faults))
        self.before_write = None                     # called with each request before it reaches the device

    def us(self, t=None) -> int:
        return round(((self.clock.t if t is None else t) - self.t0) * 1e6)

    def follow(self) -> None:
        self.device.advance_to(max(self.us(), self.device.clock.now_us()))

    def write(self, data: bytes, timeout: float) -> int:
        if self.before_write is not None:
            self.before_write(data)
        self.follow()
        self.device.write(data)
        return len(data)

    def read(self, timeout: float) -> bytes:
        end = self.clock.t + max(0.0, timeout)
        while True:
            self.follow()
            data = self.device.read()
            if data or self.clock.t >= end:
                return data
            self.clock.t = min(self.clock.t + STEP, end) if end - self.clock.t > 1.5 * STEP else end     # never a rounding error short of it

    def close(self) -> None:
        pass

    # -- what the device recorded
    def commands(self, since: float = -1.0, letter: str = "m") -> list[tuple[float, tuple[int, int]]]:
        """(time, arguments) of each command as executed."""
        out = []
        for e in self.device.log.of_kind("COMMAND"):
            if e.detail["cmd"] == letter and e.t_us > self.us(since) - 1:
                out.append((self.t0 + e.t_us * 1e-6, (int(e.detail["argv1"] or 0), int(e.detail["argv2"] or 0))))
        return out


class ModelRig(fakes().Rig):
    def __init__(self, faults=(), config=None, **device):
        super().__init__(config)
        self.port = ModelPort(self.clock, faults, **device)

    def rest(self, seconds: float) -> None:
        """Inhibited: the driver goes on with its cycles, nothing is authorized."""
        for _ in range(round(seconds * 30)):
            self.cycle()
