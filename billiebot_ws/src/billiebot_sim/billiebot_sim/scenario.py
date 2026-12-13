"""Scenario definition and identity (assignment §5.4).

A scenario names one device, its configuration, a seed and a fault schedule:

    scenario_id: mn-late-reply
    device: motor_nano            # or sensor_nano
    seed: 7                       # used only where a fault picks a byte or a position
    synthetic: true               # required: every scenario is synthetic test equipment
    config: {boot_silent_ms: 1000}
    faults:
      - {fault: late_reply, trigger: {at_command: 3}, clear: {count: 1}, params: {delay_ms: 300}}

`scenario_sha256` is the SHA-256 of the canonical JSON of the whole definition: two runs with the same
identity are the same scenario. Unknown keys, devices, faults or parameters are errors.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .device import SimDevice
from .motor_nano.device import MotorNanoDevice
from .sensor_nano.device import SensorNanoDevice

DEVICES: dict[str, type[SimDevice]] = {"motor_nano": MotorNanoDevice, "sensor_nano": SensorNanoDevice}
KEYS = {"scenario_id", "device", "seed", "synthetic", "config", "faults", "description"}


class ScenarioError(ValueError):
    pass


@dataclass
class Scenario:
    scenario_id: str
    device: str
    seed: int = 0
    config: dict[str, Any] = field(default_factory=dict)
    faults: list[dict[str, Any]] = field(default_factory=list)
    description: str = ""

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Scenario":
        if not isinstance(d, dict):
            raise ScenarioError("a scenario must be a mapping")
        unknown = set(d) - KEYS
        if unknown:
            raise ScenarioError(f"unknown scenario keys {sorted(unknown)}")
        if d.get("synthetic") is not True:
            raise ScenarioError("a scenario must state `synthetic: true` (simulator scenarios are test equipment)")
        sid, dev = d.get("scenario_id"), d.get("device")
        if not isinstance(sid, str) or not sid or any(c.isspace() for c in sid):
            raise ScenarioError("scenario_id must be a non-empty string without white space")
        if dev not in DEVICES:
            raise ScenarioError(f"device must be one of {sorted(DEVICES)}")
        seed = d.get("seed", 0)
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise ScenarioError("seed must be an integer")
        sc = cls(sid, dev, seed, dict(d.get("config") or {}), list(d.get("faults") or []), d.get("description", ""))
        sc.build()  # validates configuration and faults
        return sc

    @classmethod
    def load(cls, path: Path) -> "Scenario":
        return cls.from_dict(yaml.safe_load(Path(path).read_text(encoding="utf-8")))

    def as_dict(self) -> dict[str, Any]:
        return {"scenario_id": self.scenario_id, "device": self.device, "seed": self.seed, "synthetic": True,
                "config": self.config, "faults": self.faults, "description": self.description}

    @property
    def sha256(self) -> str:
        canon = json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(canon.encode("utf-8")).hexdigest()

    def build(self) -> SimDevice:
        try:
            dev = DEVICES[self.device](self.config, self.faults, self.seed)
        except (TypeError, ValueError) as exc:
            raise ScenarioError(f"scenario {self.scenario_id}: {exc}") from None
        dev.log.add("SCENARIO", scenario_id=self.scenario_id, scenario_sha256=self.sha256, seed=self.seed)
        return dev

    def identity(self) -> dict[str, Any]:
        return {"scenario_id": self.scenario_id, "scenario_sha256": self.sha256, "device": self.device,
                "seed": self.seed, "data_source": "MOCK", "synthetic": True}


def nominal(device: str, scenario_id: str | None = None) -> Scenario:
    """The fault-free scenario of a device."""
    return Scenario.from_dict({"scenario_id": scenario_id or f"{device}-nominal", "device": device, "synthetic": True})
