"""Boundary for synthetic observation sources (SW §31.4, third row).

Later increments (perception back-ends, INC-8; fusion, INC-9; mission scenarios, INC-13) script
detection, thermal-candidate and acoustic-event streams through this interface. Only a minimal
scripted source exists here, to demonstrate the boundary and its fault modes deterministically; it
publishes nothing and is not a perception, Gazebo or mission scenario framework.

Every observation carries data source MOCK. `stamp_us` is the time stamp the observation CLAIMS
(subject to the stale-stamp and clock-offset faults); `t_us` is when it is delivered.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Observation:
    t_us: int
    stamp_us: int
    kind: str
    payload: dict[str, Any] = field(default_factory=dict)
    data_source: str = "MOCK"


class ObservationSource(ABC):
    data_source = "MOCK"

    @abstractmethod
    def observations_until(self, t_us: int) -> list[Observation]:
        """Observations delivered in (previous call, t_us], in delivery order."""


class ScriptedObservationSource(ObservationSource):
    """items: [{t_us, kind, payload}]; faults: dropout (item indices not delivered), stale_us (claimed
    stamp this much older), clock_offset_us (added to every claimed stamp), out_of_order (pairs of
    item indices whose delivery times are swapped)."""

    FAULTS = {"dropout", "stale_us", "clock_offset_us", "out_of_order"}

    def __init__(self, items: list[dict[str, Any]], faults: dict[str, Any] | None = None):
        faults = dict(faults or {})
        bad = set(faults) - self.FAULTS
        if bad:
            raise ValueError(f"unknown observation faults {sorted(bad)}")
        times = [int(i["t_us"]) for i in items]
        for a, b in faults.get("out_of_order", []):
            times[a], times[b] = times[b], times[a]
        drop = set(faults.get("dropout", []))
        stale, offset = int(faults.get("stale_us", 0)), int(faults.get("clock_offset_us", 0))
        self._queue = sorted(
            (Observation(times[n], int(it["t_us"]) - stale + offset, it["kind"], dict(it.get("payload", {})))
             for n, it in enumerate(items) if n not in drop),
            key=lambda o: o.t_us)
        self._delivered = 0

    def observations_until(self, t_us: int) -> list[Observation]:
        out = []
        while self._delivered < len(self._queue) and self._queue[self._delivered].t_us <= t_us:
            out.append(self._queue[self._delivered])
            self._delivered += 1
        return out
